"""Agent context-usage telemetry: query.log rows on every route, recall events, used events, the
recall skip row, the MCP route, the agent-usage report and the pointer-error log lifecycle (task
21.1).

Folded 2026-11-30 (build-1j4, POP row 1j part 4) from 7 round, bug and task files; each
section below the first is headed by the file it came from.

Task 21.1 RED: query.log rows on every context route, invocation precedence, grep-stdin
cardinality, one recall log format, and the ONE outcome vocabulary.

ACs covered here (workflow/plans/plan-21-agent-context-usage-tasks/
task-21.1-context-usage-telemetry.md, through revision round 12):
  AC-2   CLI routes: one `query.log` row per `rmx context` on the replica, daemon and direct
         routes, `source` naming the route (R3), each carrying R4's `query_id`, `cwd`, `root`.
  AC-3   `invocation_source()` precedence (R2): explicit > CLAUDECODE (`agent`) > tty > unknown.
  AC-5   `grep-stdin` rows carry `cardinality` = lines emitted (R6).
  AC-9   one recall log format: the only recall-carrying `*.jsonl` written under
         `src/refmatrix/` is `recall-events.jsonl` (R8).
  AC-2b  validation leg: `CALL_OUTCOMES`, `OUTCOMES_BY_KIND`, `classify_outcome(...,
         budgeted=)` by exception type, and `log_query` rewriting an outcome outside the
         vocabulary to `error` / `outcome-invalid: <v>` (R4, round-9 #m9-5, round-12 #m12-2).
         (`--agent-usage`'s `outcome-invalid=1` print is in test_task21_1_recall_skip.py.)

Every test runs inside task 23.0's sandbox and ends by asserting the live logs did not move
(AC preamble; `(inode, size)` by `os.stat`, see tests/task21_1_support.py).
"""
from __future__ import annotations

import ast
import io
import json
import os
import re
import socket
import sys
import textwrap
from pathlib import Path

import pytest

from refmatrix import telemetry
from tests import task21_1_support as h
import hashlib
import shutil
import time
from refmatrix.hooks import HOOK_ENV, PROMPT_RECALL_TIMEOUT_S
import uuid
import threading
from click.testing import CliRunner
from refmatrix.cli import main
import subprocess

SRC_PKG = h.SRC / "refmatrix"
_HEX32 = re.compile(r"^[0-9a-f]{32}$")


@pytest.fixture(autouse=True)
def _live_logs_guard(monkeypatch):
    for k in h.CLAUDE_ENV:
        monkeypatch.delenv(k, raising=False)
    snap = h.live_snapshot()
    yield
    h.assert_live_logs_unchanged(snap)


@pytest.fixture
def root() -> Path:
    return Path(os.environ["REFMATRIX_ROOT"])


def _context_rows(root: Path) -> list[dict]:
    return [r for r in h.query_rows(root) if r.get("kind") == "context"]


def _strip_replica(root: Path) -> None:
    """Remove every file `cli._replica_reader_path()` could resolve to, so
    `_should_via_replica(False)` is False: the snapshot, the legacy symlink, the legacy
    `catalog.duckdb`, and the INACTIVE slot the `active` marker names. The active (writer)
    slot is left, so a running daemon keeps serving and an absent daemon leaves the direct
    route `_store()` its catalog. Probed at HEAD: with these gone the CLI takes the daemon
    route (daemon up) or the direct route (daemon down)."""
    for n in ("catalog.read.duckdb", "read_only.duckdb", "catalog.duckdb"):
        p = root / n
        if p.exists() or p.is_symlink():
            p.unlink()
    marker = root / "active"
    if marker.exists():
        active = marker.read_text().strip()
        inactive = "B" if active == "A" else "A"
        for suf in (".duckdb", ".offset", ".duckdb.wal"):
            p = root / f"catalog.{inactive}{suf}"
            if p.exists():
                p.unlink()


def _assert_r4_fields(row: dict, *, cwd: Path, root: Path) -> None:
    for k in ("session", "query_id", "cwd", "root"):
        assert k in row, f"R4: query.log row lacks `{k}`: {row}"
    assert isinstance(row["query_id"], str) and _HEX32.match(row["query_id"]), (
        f"R4: query_id is not a uuid4 hex: {row}")
    assert Path(row["cwd"]).resolve() == cwd.resolve(), f"R4: cwd is the CALLER's: {row}"
    assert Path(row["root"]).resolve() == root.resolve(), f"R4: root is the store: {row}"


# ---- AC-2: one row per CLI route -----------------------------------------------------------

def test_ac2_replica_route_writes_one_context_replica_row_with_r4_fields(root):
    """AC-2 replica route (exists at HEAD) + R4: the row gains query_id / cwd / root."""
    caller = root.parent / "caller-cwd"
    caller.mkdir()
    r = h.run_rmx(["context", "alpha_symbol"], root=root, cwd=caller)
    rows = _context_rows(root)
    assert [x["source"] for x in rows] == ["context-replica"], (rows, r.stderr[-500:])
    _assert_r4_fields(rows[0], cwd=caller, root=root)
    assert r.returncode == 0, r.stderr


def test_ac2_daemon_route_writes_one_context_daemon_row_on_the_caller_side(root):
    """AC-2 daemon route (`cli.py` `daemon_mod.call(root, "context", ...)`): exactly one row,
    `source=context-daemon`. RED at HEAD: no row at all. Written by the CALLER (R3): the row's
    `cwd` is the CLI's cwd, not the daemon's (the daemon runs with cwd = the project dir)."""
    caller = root.parent / "caller-cwd"
    caller.mkdir()
    with h.SandboxDaemon(root):
        _strip_replica(root)
        r = h.run_rmx(["context", "alpha_symbol"], root=root, cwd=caller)
        rows = _context_rows(root)
    assert [x["source"] for x in rows] == ["context-daemon"], (
        f"AC-2: the daemon route wrote {len(rows)} context rows: {rows}; stderr={r.stderr[-400:]}")
    _assert_r4_fields(rows[0], cwd=caller, root=root)
    assert r.returncode == 0, r.stderr


def test_ac2_direct_route_writes_one_context_row_with_r4_fields(root):
    """AC-2 direct route (`source=context`, exists at HEAD) + R4 fields (RED: none today)."""
    with h.SandboxDaemon(root):     # boots the A/B slots, then stops: a daemon-shaped store
        pass
    _strip_replica(root)
    caller = root.parent / "caller-cwd"
    caller.mkdir()
    r = h.run_rmx(["context", "alpha_symbol"], root=root, cwd=caller)
    rows = _context_rows(root)
    assert [x["source"] for x in rows] == ["context"], (rows, r.stderr[-500:])
    _assert_r4_fields(rows[0], cwd=caller, root=root)
    assert r.returncode == 0, r.stderr


# ---- AC-3: precedence ----------------------------------------------------------------------

class _Tty(io.StringIO):
    def isatty(self) -> bool:
        return True


class _NoTty(io.StringIO):
    def isatty(self) -> bool:
        return False


@pytest.mark.parametrize("env, tty, want", [
    ({"RMX_INVOCATION_SOURCE": "hook", "CLAUDECODE": "1"}, False, "hook"),
    ({"CLAUDECODE": "1"}, False, "agent"),
    ({}, True, "interactive"),
    ({}, False, "unknown"),
], ids=["explicit-hook+CLAUDECODE", "CLAUDECODE-alone", "tty-alone", "none"])
def test_ac3_invocation_source_precedence(monkeypatch, env, tty, want):
    """AC-3 (R2): explicit RMX_INVOCATION_SOURCE > CLAUDECODE -> `agent` > tty ->
    `interactive` > `unknown`. RED at HEAD on CLAUDECODE alone (returns `unknown`).
    `sys.stdin` is replaced by a StringIO answering `isatty()` (a dependency, registered)."""
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(sys, "stdin", _Tty() if tty else _NoTty())
    assert telemetry.invocation_source() == want


def test_ac3_tty_does_not_beat_claudecode(monkeypatch):
    """AC-3 / R2 order: CLAUDECODE is step 2, the tty step 3 (a `!`-typed human command inside
    Claude Code logs `agent`, stated in R2)."""
    monkeypatch.setenv("CLAUDECODE", "1")
    monkeypatch.setattr(sys, "stdin", _Tty())
    assert telemetry.invocation_source() == "agent"


def test_ac3_agent_is_a_member_of_invocation_sources():
    """AC-3 / R2: `agent` joins INVOCATION_SOURCES (an explicit RMX_INVOCATION_SOURCE=agent is
    then kept rather than mapped to unknown)."""
    assert "agent" in telemetry.INVOCATION_SOURCES


# ---- AC-5: grep-stdin cardinality ----------------------------------------------------------

def test_ac5_grep_stdin_row_carries_cardinality(root):
    """AC-5 (R6): `printf 'a\\nb\\nc\\nd\\n' | rmx grep -E 'a|b|c'` logs a `grep-stdin` row with
    `cardinality=3`. RED at HEAD (`null`)."""
    r = h.run_rmx(["grep", "-E", "a|b|c"], root=root, input="a\nb\nc\nd\n")
    rows = [x for x in h.query_rows(root) if x.get("source") == "grep-stdin"]
    assert len(rows) == 1, (rows, r.stderr[-400:])
    assert rows[0]["cardinality"] == 3, rows[0]
    assert r.stdout.splitlines() == ["a", "b", "c"], r.stdout


# ---- AC-9: one recall log format -----------------------------------------------------------

_RECALLISH = re.compile(r"recall|event|deliver|retriev|used", re.I)
SINK = "recall-events.jsonl"


def _jsonl_names(tree: ast.AST) -> list[tuple[int, str]]:
    """Every `*.jsonl` FILE NAME the module spells: plain constants (`"queue.jsonl"`) and
    f-string templates rendered with `{}` for each field (`f"{key}.jsonl"` -> `{}.jsonl`).
    Globs (`*.jsonl`) and a bare suffix (`.jsonl`) are readers / suffix tests, not names."""
    out = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Constant) and isinstance(n.value, str):
            v = n.value
            if v.endswith(".jsonl") and not v.startswith(("*", ".")) and re.fullmatch(
                    r"[\w.\-/]+", v):
                out.append((n.lineno, v.rsplit("/", 1)[-1]))
        elif isinstance(n, ast.JoinedStr):
            parts = []
            for v in n.values:
                parts.append(v.value if isinstance(v, ast.Constant) else "{}")
            s = "".join(parts)
            if s.endswith(".jsonl") and re.fullmatch(r"[\w.\-/{}]+", s):
                out.append((n.lineno, s.rsplit("/", 1)[-1]))
    return out


def _recall_jsonl_violations(files) -> list[str]:
    bad = []
    for p in files:
        for line, name in _jsonl_names(ast.parse(Path(p).read_text())):
            if _RECALLISH.search(name) and name != SINK:
                bad.append(f"{p}:{line}: {name}")
    return bad


def _src_files() -> list[Path]:
    return sorted(SRC_PKG.rglob("*.py"))


@pytest.mark.repo_guard("code")
def test_ac9_no_recall_log_format_other_than_recall_events_jsonl():
    """AC-9 (R8): every `*.jsonl` name written under src/refmatrix/ that carries recall items
    (named for recall / events / delivery / retrieval / use) is `recall-events.jsonl`; and the
    sink EXISTS (named in telemetry.py, the ONE writer `emit_recall_events`, R11). RED at HEAD:
    no module names the sink."""
    assert _recall_jsonl_violations(_src_files()) == []
    holders = [p for p in _src_files()
               if any(n == SINK for _l, n in _jsonl_names(ast.parse(p.read_text())))]
    assert holders == [SRC_PKG / "telemetry.py"], (
        f"R8/R11: `{SINK}` must be named exactly once, in telemetry.py (the one writer); "
        f"named in: {holders}")


def test_ac9_the_scan_reports_a_planted_second_recall_log(tmp_path):
    """AC-9 control: the scan is not vacuous -- a module writing `recall-hits.jsonl` (or an
    f-string `{session}.events.jsonl`) is reported."""
    planted = tmp_path / "planted.py"
    planted.write_text(textwrap.dedent("""
        def bad(root, s):
            open(root / "recall-hits.jsonl", "a").write("x")
            open(root / f"{s}.events.jsonl", "a").write("x")
            open(root / "recall-events.jsonl", "a").write("ok")
    """))
    bad = _recall_jsonl_violations([planted])
    assert len(bad) == 2 and "recall-hits.jsonl" in bad[0] and "{}.events.jsonl" in bad[1], bad


# ---- AC-2b validation leg: the one outcome vocabulary ----------------------------------------

def test_ac2b_call_outcomes_is_the_one_vocabulary():
    """AC-2b / R4 (round-9 #m9-5): the existing four outcomes plus `skipped_budget`."""
    assert hasattr(telemetry, "CALL_OUTCOMES"), "R4: telemetry.CALL_OUTCOMES not built"
    assert telemetry.CALL_OUTCOMES == (
        "ok", "empty", "consumer-closed", "error", "skipped_budget")


def test_ac2b_outcomes_by_kind_is_defined_empty():
    """AC-2b / R4 (round-10 #m10-4): `OUTCOMES_BY_KIND` exists with no entries (21.3 adds
    `nudge`), so every kind validates against CALL_OUTCOMES."""
    assert hasattr(telemetry, "OUTCOMES_BY_KIND"), "R4: telemetry.OUTCOMES_BY_KIND not built"
    assert telemetry.OUTCOMES_BY_KIND == {}


def _budgeted(exc_type, exc):
    try:
        return telemetry.classify_outcome(exc_type, exc, budgeted=True)
    except TypeError as e:
        pytest.fail(f"R4: classify_outcome has no `budgeted` keyword ({e})")


def test_ac2b_broken_pipe_is_error_under_a_budget_and_consumer_closed_without():
    """AC-2b validation leg (round-12 #m12-2; kills the round-11 mutation mapping a
    daemon-socket broken pipe to `consumer-closed` under budgeted=True): the OSError test runs
    before the BrokenPipeError mapping only when budgeted."""
    e = BrokenPipeError(32, "Broken pipe")
    assert _budgeted(BrokenPipeError, e) == ("error", "BrokenPipeError: [Errno 32] Broken pipe")
    assert telemetry.classify_outcome(BrokenPipeError, e, budgeted=False) == (
        "consumer-closed", None)


@pytest.mark.parametrize("exc", [TimeoutError(), socket.timeout()],
                         ids=["TimeoutError", "socket.timeout"])
def test_ac2b_timeouts_are_skipped_budget_when_budgeted(exc):
    """AC-2b (round-12 #m12-2): TimeoutError / socket.timeout -> `skipped_budget` (kills the
    mutation placing the generic OSError test before the timeout test: both are OSErrors)."""
    assert _budgeted(type(exc), exc)[0] == "skipped_budget"


def test_ac2b_verb_busy_is_skipped_budget_when_budgeted():
    """AC-2b / R4: every VerbBusyError reaching the degrade path is `skipped_budget`."""
    from refmatrix.verbs import VerbBusyError
    e = VerbBusyError("daemon busy pid=1")
    assert _budgeted(VerbBusyError, e)[0] == "skipped_budget"


@pytest.mark.parametrize("exc, head", [
    (ConnectionRefusedError(61, "Connection refused"), "ConnectionRefusedError"),
    (json.JSONDecodeError("Expecting value", "", 0), "JSONDecodeError"),
], ids=["ConnectionRefusedError", "JSONDecodeError"])
def test_ac2b_other_transport_failures_are_error_when_budgeted(exc, head):
    """AC-2b / R4 (round-9 #m9-5, round-10 #s10-2): a refused connect and a mid-answer close
    are `error`, never `skipped_budget`, and the error text names the type."""
    outcome, err = _budgeted(type(exc), exc)
    assert outcome == "error" and err.startswith(head), (outcome, err)


def test_ac2b_unbudgeted_classification_is_unchanged():
    """AC-2b: `budgeted` defaults to False and the bug-052 mapping stands (the verb/MCP route
    is classified unbudgeted by design, round-11 #m11-6)."""
    from refmatrix.verbs import VerbBusyError
    e = VerbBusyError("busy")
    try:
        out = telemetry.classify_outcome(VerbBusyError, e, budgeted=False)
    except TypeError as te:
        pytest.fail(f"R4: classify_outcome has no `budgeted` keyword ({te})")
    assert out == ("error", "VerbBusyError: busy")


def _write_with_outcome(root: Path, kind: str, outcome: str) -> dict:
    with telemetry.log_query(None, kind=kind, body="q", source="test", root=root) as t:
        t.outcome = outcome
    return h.query_rows(root)[-1]


def test_ac2b_log_query_rewrites_an_outcome_outside_the_vocabulary(root):
    """AC-2b validation leg: a handle given `t.outcome = "timeout"` writes `outcome=error`,
    `error="outcome-invalid: timeout"` (never silently kept or dropped). RED at HEAD: the set
    outcome is ignored and the row reads `ok`."""
    row = _write_with_outcome(root, "recall", "timeout")
    assert (row["outcome"], row["error"]) == ("error", "outcome-invalid: timeout"), row


def test_ac2b_log_query_honours_a_set_valid_outcome(root):
    """AC-2b / R4: `__exit__` uses a set `t.outcome` in place of its own classification (the
    degrade path sets `skipped_budget` on a call that returned normally)."""
    row = _write_with_outcome(root, "recall", "skipped_budget")
    assert row["outcome"] == "skipped_budget", row


# ---- folded from test_task21_1_emitters.py: Task 21.1 RED: the recall-event emitters (AC-8, AC-8b, AC-8c, AC-8d, AC-10, AC-12). 

SESSION = "sess-emit"
SCAN_PROMPT = "how does zorbulate work naïve alpha_topic_a"
RECALL_PROMPT = "quasar ledger reconcile alpha_topic_a"
EVENT_TS = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z$")
SEED_INPUTS = (
    "work on alpha_topic_a with beta_topic_a",
    "alpha_topic_a beta_topic_a gamma_topic_a",
    "beta_topic_a gamma_topic_a again",
    "delta_topic_b epsilon_topic_b",
    "delta_topic_b epsilon_topic_b zeta_topic_b",
)
N_MEMORIES = 10
N_DELIVERABLE = 3
# The 8b parked call: its refs join topic A (gamma_topic_a) and add a node.
PARKED_REFS = ["gamma_topic_a", "omega_parked_ref"]
# `zorbulate` is a real AC-8 corpus term (_corpus writes it into every doc and module): without
# it scan-prompt matched nothing and emitted no event, so the scan_prompt legs asserted on
# nothing (bug-131).
B8_PROMPT = "please extend alpha_topic_a with omicron_prompt_ref zorbulate"
h.mark_token(SESSION, SCAN_PROMPT, RECALL_PROMPT, B8_PROMPT)   # live-log guard (bug-134)


# ---- the fixture store ------------------------------------------------------------------------


def _corpus(proj: Path) -> Path:
    c = proj / "corpus"
    c.mkdir()
    for i in range(3):
        (c / f"zorb_doc_{i}.md").write_text(
            f"# Zorbulate — notes {i}\n\nzorbulate — the widget pipeline step {i} — flux.\n"
            f"More zorbulate — prose here {i}.\n", encoding="utf-8")
        (c / f"zorb_mod_{i}.py").write_text(
            f'"""zorbulate — module {i} — handles the flux capacitor."""\n\n'
            f"def zorbulate_step_{i}(x):\n    # zorbulate — step {i}\n    return x\n",
            encoding="utf-8")
    return c


def _seed_ring(root: Path) -> None:
    from refmatrix import stm
    s = stm.Stm(root, SESSION)
    for text in SEED_INPUTS:
        s.record("input", text)
    topics = stm.topic_composites(s.focus_graph())
    # Fixture pre-check (not an AC): the seeded ring really has 5 inputs and 2 topics.
    assert s.event_count() == 5, s.event_count()
    assert len(topics) == 2, [t["members"] for t in topics]


@pytest.fixture(scope="module")
def store():
    """The AC-8 store, served by a real daemon for the whole module."""
    import rmx_sandbox
    from refmatrix import daemon as dm
    from refmatrix.store import Store

    root = rmx_sandbox.new_store_root(Path(os.environ["RMX_SANDBOX_ROOT"]))
    s = Store(root)
    s.init()
    s.close()
    proj = root.parent
    r = h.run_rmx(["ingest", str(_corpus(proj))], root=root, timeout=300)
    assert r.returncode == 0, r.stderr
    s = Store(root)
    try:
        with s.with_partition("intuition"):
            for i in range(N_MEMORIES):
                mtype = "feedback" if i < N_DELIVERABLE else "session/digest"
                s.add_memory(name=f"mem_quasar_{i}",
                             content=f"quasar ledger rule {i}: always reconcile — the books",
                             mtype=mtype)
    finally:
        s.close()
    _seed_ring(root)
    d = h.SandboxDaemon(root)
    try:
        res = dm.call(root, "embed", {"kinds": ["memory"], "partition": "intuition"},
                      timeout=600)
        assert res.get("ok"), res
        yield root
    finally:
        d.stop()
        rmx_sandbox.remove_tree(root.parent)


# ---- helpers ----------------------------------------------------------------------------------


def _envelope(prompt: str, session: str = SESSION, event: str = "UserPromptSubmit") -> dict:
    return {"session_id": session, "prompt": prompt, "hook_event_name": event,
            "cwd": "", "transcript_path": ""}


def _new_events(path: Path, before: int) -> list[dict]:
    return h.jsonl(path)[before:]


def _ev_path(root: Path) -> Path:
    return root / "recall-events.jsonl"


def _of_channel(evs: list[dict], channel: str) -> list[dict]:
    return [e for e in evs if e.get("channel") == channel]


def _require_events(evs: list[dict], channel: str, what: str) -> list[dict]:
    got = _of_channel(evs, channel)
    assert got, (f"{what}: no `{channel}` recall event was appended to recall-events.jsonl "
                 f"(R8/R11 emitter missing); new lines: {evs[:3]}")
    return got


def _one_call(evs: list[dict]) -> list[dict]:
    qids = {e.get("query_id") for e in evs}
    seen = [tuple(e.get(k) for k in ("query_id", "stage", "channel", "invocation", "session",
                                     "name")) for e in evs]
    assert len(qids) == 1 and None not in qids, (
        f"events of one call share ONE query_id: {qids}; events (query_id, stage, channel, "
        f"invocation, session, name): {seen}")
    return evs


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _run_scan(root: Path, prompt: str = SCAN_PROMPT, **extra):
    cmd = h.generated_cmd(root, "UserPromptSubmit", "scan-prompt")
    return h.run_hook_bytes(cmd, root=root, envelope=_envelope(prompt), **extra)


def _run_prompt_recall(root: Path, prompt: str = RECALL_PROMPT, **extra):
    cmd = h.generated_cmd(root, "UserPromptSubmit", "memory recall --stdin-json")
    extra.setdefault("RMX_PARTITION", "intuition")
    return h.run_hook_bytes(cmd, root=root, envelope=_envelope(prompt), **extra)


def _store_partition(root: Path) -> str:
    from refmatrix import discovery
    return discovery.store_name(root)


# ---- AC-8 ------------------------------------------------------------------------------------


def _check_common(evs: list[dict], *, root: Path, stdout: bytes, channel: str,
                  block_id: str) -> tuple[list[dict], list[dict]]:
    from refmatrix import telemetry
    _one_call(evs)
    retrieved = [e for e in evs if e.get("stage") == "retrieved"]
    delivered = [e for e in evs if e.get("stage") == "delivered"]
    assert retrieved and delivered, (len(retrieved), len(delivered))
    assert hasattr(telemetry, "RECALL_EVENT_FIELDS_V1"), "R10: RECALL_EVENT_FIELDS_V1 not built"
    for e in evs:
        missing = [f for f in telemetry.RECALL_EVENT_FIELDS_V1 if f not in e]
        assert not missing, f"R10: every field is written (null allowed): missing {missing}"
        assert e["v"] == 1 and e["channel"] == channel
        assert e["session"] == SESSION, e
        assert e["cwd"] == str(root.parent) and e["root"] == str(root), (e["cwd"], e["root"])
        assert EVENT_TS.match(e["ts"]), e["ts"]
        assert e["invocation"] == "hook"
        # phase + versioned-injection fields (re-review #s-3)
        assert e["stm_session"] == SESSION
        assert e["stm_events_n"] == len(SEED_INPUTS)
        assert e["focus_topics_n"] == 2
        assert isinstance(e["overlap"], (int, float)) and not isinstance(e["overlap"], bool)
        # Task U1 D3 (2026-11-26 contract update): the delivered rows of a hook-invoked
        # scan_prompt / prompt_recall call carry the hold-out arm and policy (rate 0 here: no
        # `use-holdout.rate` file); its retrieved rows keep `fixed`.
        if e["stage"] == "delivered":
            assert (e["arm"], e["policy"]) == ("delivered", "holdout-v1@0"), (
                e["arm"], e["policy"])
        else:
            assert e["arm"] == "fixed" and e["policy"] == "fixed-v0", (e["arm"], e["policy"])
        assert e["block_id"] == block_id
        assert e["block_sha"] in (_sha(stdout), _sha(stdout.rstrip(b"\n"))), \
            "block_sha is the sha256 of the block's exact stdout bytes"
    for e in delivered:
        assert e["payload_bytes"] == len(stdout), (e["payload_bytes"], len(stdout))
        off, n = e["offset_bytes"], e["bytes"]
        assert isinstance(off, int) and isinstance(n, int) and off >= 0 and n > 0
        assert off + n <= e["payload_bytes"]
        assert e["name"].encode() in stdout[off:off + n], (
            f"delivered span [{off},{off + n}) does not contain {e['name']!r}: "
            f"{stdout[off:off + n]!r}")
    assert {e["name"] for e in delivered} <= {e["name"] for e in retrieved}
    return retrieved, delivered


def test_ac8_scan_prompt_emits_retrieved_and_delivered_through_the_generated_hook(store):
    """AC-8 (scan_prompt leg): the generated UserPromptSubmit scan-prompt command appends one
    `retrieved` per retrieved item and one `delivered` per emitted item, one query_id shared with
    its query.log row, the envelope's session, byte spans that name each item in the stdout
    BYTES, the project partition and R10a kinds, cwd/root, and the phase fields."""
    root = store
    before_ev = h.line_count(_ev_path(root))
    before_rows = h.line_count(root / "query.log")
    r = _run_scan(root)
    evs = _require_events(_new_events(_ev_path(root), before_ev), "scan_prompt",
                          "AC-8 scan-prompt")
    retrieved, delivered = _check_common(evs, root=root, stdout=r.stdout,
                                         channel="scan_prompt", block_id="scan-prompt")
    part = _store_partition(root)
    for e in evs:
        assert e["kind"] in ("code", "doc", "concept"), e["kind"]
        assert e["partition"] == part, (e["partition"], part)
        assert e["scope"] == "project"
    # Every item line the payload names is a delivered event (one per emitted item).
    text = r.stdout.decode("utf-8")
    # task 24.6 R10 (C7): an item line is an S row, `#<rank> <id> [<kind>] …` (the anchor's
    # row included); its id decodes to the item's name
    from refmatrix.context import row_id_decode
    named = {row_id_decode(m.group(1)) for m in
             re.finditer(r"^#\d+ (\S+) \[(?:code|doc|concept)\]", text, re.M)}
    assert named, f"fixture: the payload names no item row:\n{text[:600]}"
    assert named <= {e["name"] for e in delivered}, named - {e["name"] for e in delivered}
    rows = h.jsonl(root / "query.log")[before_rows:]
    scan_rows = [x for x in rows if x.get("source") == "scan-prompt"]
    assert len(scan_rows) == 1 and scan_rows[0].get("query_id") == evs[0]["query_id"], scan_rows


def test_ac8_prompt_recall_retrieves_10_delivers_3_in_intuition(store):
    """AC-8 (prompt_recall leg): `rmx memory recall --stdin-json` through the generated
    UserPromptSubmit command: exactly 10 `retrieved` and 3 `delivered` (the payload carries 3 of
    10; the 7 `session/digest` rows are retrieved but hook mode keeps them out of the payload),
    every event in partition `intuition`, kind `memory`, the envelope's session, one query_id
    equal to the kind=recall query.log row's."""
    root = store
    before_ev = h.line_count(_ev_path(root))
    before_rows = h.line_count(root / "query.log")
    r = _run_prompt_recall(root)
    evs = _require_events(_new_events(_ev_path(root), before_ev), "prompt_recall",
                          "AC-8 prompt recall")
    retrieved, delivered = _check_common(evs, root=root, stdout=r.stdout,
                                         channel="prompt_recall", block_id="prompt-recall")
    # Task 25.1 R7 (2026-11-13 contract update): the generated hook prints a `--pack` text
    # payload, not a `--json` list; the hits it carries are the ones its hook lines NAME.
    payload = h.pack_rows(r.stdout)
    assert len(payload) == N_DELIVERABLE, payload               # fixture: 3 of 10 carried
    assert len(retrieved) == N_MEMORIES, len(retrieved)
    assert len(delivered) == N_DELIVERABLE, len(delivered)
    assert {e["name"] for e in delivered} == {p["name"] for p in payload}
    for e in evs:
        assert e["partition"] == "intuition", e["partition"]
        assert e["kind"] == "memory" and e["scope"] == "project"
    rows = [x for x in h.jsonl(root / "query.log")[before_rows:] if x.get("kind") == "recall"]
    assert len(rows) == 1 and rows[0].get("query_id") == evs[0]["query_id"], rows


# ---- AC-8d -----------------------------------------------------------------------------------


def test_ac8d_precheck_the_scan_payload_is_multibyte(store):
    """AC-8d pre-check (fixture validity, recorded before GREEN; passes at HEAD by design, not
    counted as RED): the prompt puts a non-ASCII byte into the payload's first line, ahead of
    every item, and the corpus puts >= 3 `—` into the rendered text."""
    out = _run_scan(store).stdout
    # task 24.6 R10 (C7): the S payload opens with its `# legend`; the first line after it
    # (the first section's header) carries the prompt's bytes, ahead of every item
    body = out.split(b"\n\n", 1)[1] if out.startswith(b"# legend\n") else out
    first_line = body.split(b"\n", 1)[0]
    assert any(b >= 0x80 for b in first_line), first_line
    assert out.count("—".encode()) >= 3, out[:400]


def test_ac8d_byte_offsets_survive_multibyte_text_before_the_spans(store):
    """AC-8d (scan-prompt leg): a byte >= 0x80 precedes the FIRST delivered span, the multibyte
    excess (bytes minus characters) before the LAST delivered span is >= 6 (three `—`), and
    every span's bytes contain its name -- a character-counted offset misses by >= 6 bytes."""
    root = store
    before_ev = h.line_count(_ev_path(root))
    r = _run_scan(root)
    delivered = [e for e in _require_events(_new_events(_ev_path(root), before_ev),
                                            "scan_prompt", "AC-8d")
                 if e.get("stage") == "delivered"]
    assert delivered, "AC-8d: no delivered scan_prompt events"
    out = r.stdout
    first = min(e["offset_bytes"] for e in delivered)
    last = max(e["offset_bytes"] for e in delivered)
    assert any(b >= 0x80 for b in out[:first]), "guard: no multibyte byte before the first span"
    excess = last - len(out[:last].decode("utf-8", errors="replace"))
    assert excess >= 6, f"multibyte excess before the last span is {excess} (< 6)"
    for e in delivered:
        span = out[e["offset_bytes"]:e["offset_bytes"] + e["bytes"]]
        assert e["name"].encode() in span, (e["name"], span)


# ---- AC-8b -----------------------------------------------------------------------------------


def _stm_dir(root: Path) -> Path:
    return root / "stm"


def _park_call(root: Path, age_s: float = 120.0) -> None:
    from refmatrix import stm
    s = stm.Stm(root, SESSION)
    s.inflight_begin("parked-1", terse="Bash run parked", refs=list(PARKED_REFS))
    p = _stm_dir(root) / f"{SESSION}.inflight.json"
    d = json.loads(p.read_text())
    d["parked-1"]["t"] = time.time() - age_s
    p.write_text(json.dumps(d))


@pytest.fixture(scope="module")
def pristine_stm(store, tmp_path_factory):
    """A copy of the seeded STM dir WITH the 120 s parked call (more than the sweep's 90 s)."""
    root = store
    _park_call(root)
    keep = tmp_path_factory.mktemp("stm-pristine") / "stm"
    shutil.copytree(_stm_dir(root), keep)
    return keep


def _restore_stm(root: Path, pristine: Path) -> None:
    shutil.rmtree(_stm_dir(root))
    shutil.copytree(pristine, _stm_dir(root))


def _input_hook(root: Path, prompt: str):
    cmd = h.generated_cmd(root, "UserPromptSubmit", "focus hook --event input")
    return h.run_hook(cmd, root=root, envelope=_envelope(prompt))


PHASE = ("turn", "stm_events_n", "focus_topics_n", "overlap")


def _phase_of(root: Path, before: int, channel: str) -> dict:
    evs = _require_events(_new_events(_ev_path(root), before), channel, "AC-8b")
    _one_call(evs)
    vals = {(tuple(e.get(k) for k in PHASE), e.get("stm_source")) for e in evs}
    assert len(vals) == 1, f"one call's events disagree on the phase inputs: {vals}"
    (phase, source), = vals
    return {**dict(zip(PHASE, phase)), "stm_source": source}


def _ordering(root: Path, pristine: Path, how: str, reader, prompt: str, channel: str) -> dict:
    from refmatrix import stm
    _restore_stm(root, pristine)
    before = h.line_count(_ev_path(root))
    if how == "i":
        _input_hook(root, prompt)
        reader(root, prompt)
    elif how == "ii":
        reader(root, prompt)
        _input_hook(root, prompt)
    else:
        s = stm.Stm(root, SESSION)
        assert hasattr(s, "snapshot_pre_prompt"), "R9: Stm.snapshot_pre_prompt not built"
        s.snapshot_pre_prompt(prompt)
        if how == "iii":
            reader(root, prompt)
            s.inflight_sweep()
            s.record("input", prompt)
        elif how == "iv":
            s.inflight_sweep()
            reader(root, prompt)
            s.record("input", prompt)
    return _phase_of(root, before, channel)


READERS = {
    "scan_prompt": lambda root, p: _run_scan(root, p),
    "prompt_recall": lambda root, p: _run_prompt_recall(root, p),
}


@pytest.mark.parametrize("channel", ["scan_prompt", "prompt_recall"])
def test_ac8b_every_phase_input_is_order_independent(store, pristine_stm, channel):
    """AC-8b: the same envelope run four ways against copies of the seeded STM state ((i) input
    hook before the reader, (ii) after, (iii) only the snapshot first, (iv) snapshot + sweep
    first) logs identical turn (5), stm_events_n (the seeded count, the swept call EXCLUDED),
    focus_topics_n and overlap, equal to (ii)'s; stm_source is `snapshot` in (i), (iii), (iv)
    and `live` in (ii)."""
    root = store
    reader = READERS[channel]
    got = {how: _ordering(root, pristine_stm, how, reader, B8_PROMPT, channel)
           for how in ("ii", "i", "iii", "iv")}
    base = {k: got["ii"][k] for k in PHASE}
    assert base["turn"] == len(SEED_INPUTS) and base["stm_events_n"] == len(SEED_INPUTS), base
    for how in ("i", "iii", "iv"):
        assert {k: got[how][k] for k in PHASE} == base, (how, got[how], base)
        assert got[how]["stm_source"] == "snapshot", (how, got[how])
    assert got["ii"]["stm_source"] == "live"


@pytest.mark.parametrize("channel", ["scan_prompt", "prompt_recall"])
def test_ac8b_an_older_identical_prompt_outside_the_window_is_not_matched(
        store, pristine_stm, channel):
    """AC-8b: an earlier prompt with IDENTICAL text whose pre.json `wall` is
    PRE_PROMPT_SKEW_S + 1 s old is not matched (stm_source `live`) and is counted in `turn`."""
    from refmatrix import stm
    root = store
    _restore_stm(root, pristine_stm)
    _input_hook(root, B8_PROMPT)                       # the earlier, recorded, identical prompt
    before = h.line_count(_ev_path(root))
    assert hasattr(stm, "PRE_PROMPT_SKEW_S"), "R9: stm.PRE_PROMPT_SKEW_S not built"
    pre = _stm_dir(root) / f"{SESSION}.pre.json"
    assert pre.is_file(), "R9: the input hook wrote no <session>.pre.json snapshot"
    d = json.loads(pre.read_text())
    d["wall"] = time.time() - (stm.PRE_PROMPT_SKEW_S + 1)
    pre.write_text(json.dumps(d))
    READERS[channel](root, B8_PROMPT)
    ph = _phase_of(root, before, channel)
    assert ph["stm_source"] == "live", ph
    assert ph["turn"] == len(SEED_INPUTS) + 1, ph


@pytest.mark.parametrize("channel", ["scan_prompt", "prompt_recall"])
def test_ac8b_ambient_prompt_snapshots_too(store, pristine_stm, channel):
    """AC-8b ambient leg: an ambient prompt (`<channel …>`) with the same parked call:
    (i) and (ii) log identical stm_events_n and focus_topics_n, (i) with stm_source=snapshot;
    the ring gains the swept event but no input event."""
    from refmatrix import stm
    root = store
    # `zorbulate` = a real corpus term, so the scan_prompt leg has an event to assert on.
    # A `<channel …>` prompt: ambient to the input hook (`stm.is_ambient_text`) yet still read by
    # both readers. A `<task-notification>` is no longer read at all (L426, bsd-0904 S1:
    # `stm.NOT_USER_PROMPT_PREFIXES`), so it left this leg with no event (bug-539).
    prompt = '<channel source="hub">agent alpha_topic_a zorbulate finished</channel>'
    assert stm.is_ambient_text(prompt) and not stm.is_agent_message(prompt), prompt
    got = {}
    for how in ("ii", "i"):
        _restore_stm(root, pristine_stm)
        ring = _stm_dir(root) / f"{SESSION}.jsonl"
        n0 = h.line_count(ring)
        before = h.line_count(_ev_path(root))
        if how == "i":
            _input_hook(root, prompt)
            READERS[channel](root, prompt)
        else:
            READERS[channel](root, prompt)
            _input_hook(root, prompt)
        got[how] = _phase_of(root, before, channel)
        added = h.jsonl(ring)[n0:]
        assert [e.get("kind") for e in added if e.get("abandoned")] == ["tool"], added
        assert not [e for e in added if e.get("kind") == "input"], added
    assert got["i"]["stm_events_n"] == got["ii"]["stm_events_n"], got
    assert got["i"]["focus_topics_n"] == got["ii"]["focus_topics_n"], got
    assert got["i"]["stm_source"] == "snapshot", got


def test_ac8b_precheck_the_input_hook_changes_ring_and_topic(store, pristine_stm):
    """AC-8b pre-check (recorded before GREEN; passes at HEAD by design -- it proves the fixture
    is not vacuous): running the input hook on the seeded copy changes the ring count by 2 (one
    swept, one input) and the member set of the active topic."""
    from refmatrix import stm
    root = store
    _restore_stm(root, pristine_stm)
    s = stm.Stm(root, SESSION)
    n0 = s.event_count()
    members0 = sorted(sorted(t["members"]) for t in stm.topic_composites(s.focus_graph()))
    _input_hook(root, B8_PROMPT)
    s = stm.Stm(root, SESSION)
    members1 = sorted(sorted(t["members"]) for t in stm.topic_composites(s.focus_graph()))
    assert s.event_count() - n0 == 2, (n0, s.event_count())
    assert members1 != members0, members0


# ---- AC-8c -----------------------------------------------------------------------------------


def _check_channel(evs: list[dict], channel: str, *, kind_ok, partition_ok) -> None:
    got = _require_events(evs, channel, f"AC-8c {channel}")
    _one_call(got)
    ret = [e for e in got if e["stage"] == "retrieved"]
    dlv = [e for e in got if e["stage"] == "delivered"]
    assert ret and dlv and len(dlv) <= len(ret), (len(ret), len(dlv))
    for e in got:
        assert kind_ok(e["kind"]), e["kind"]
        assert partition_ok(e["partition"]), e["partition"]


def test_ac8c_session_start_channel_through_the_generated_sessionstart_recall(store):
    """AC-8c session_start: the GENERATED SessionStart recall command, fed a SessionStart
    envelope, appends `session_start` events (retrieved + delivered, kind memory, partition
    intuition, one query_id)."""
    root = store
    cmd = h.generated_cmd(root, "SessionStart", "memory recall --session-start")
    before = h.line_count(_ev_path(root))
    h.run_hook(cmd, root=root, envelope={"session_id": SESSION, "source": "startup",
                                         "hook_event_name": "SessionStart"},
               RMX_PARTITION="intuition")
    _check_channel(_new_events(_ev_path(root), before), "session_start",
                   kind_ok=lambda k: k == "memory", partition_ok=lambda p: p == "intuition")


def test_ac8c_precompact_channel_and_it_is_the_only_generated_recent_recall(store):
    """AC-8c precompact: a hook-invoked `--recent` recall (the command 25.1 generated for
    PreCompact) appends `precompact` events; and a scan of the generated config shows NO other
    generated command combines `memory recall` with `--recent` (R11's recall_channel rule 3).

    Amended for task-compaction-as-handoff R2 (L195, 2026-11-24): PreCompact may print only the
    one-line summary instruction, so the generated PreCompact recall is gone and the channel is
    exercised through the same argv run as a hook; the generated config holds no `--recent`
    recall at all."""
    root = store
    cmd = (HOOK_ENV + "rmx memory recall --recent --since 1h --k 30 --scope both --pack "
           "--timeout 30")
    before = h.line_count(_ev_path(root))
    h.run_hook(cmd, root=root, envelope={"session_id": SESSION, "trigger": "auto",
                                         "hook_event_name": "PreCompact"},
               RMX_PARTITION="intuition")
    _check_channel(_new_events(_ev_path(root), before), "precompact",
                   kind_ok=lambda k: k == "memory", partition_ok=lambda p: p == "intuition")
    recents = [(ev, c) for ev, _m, c in h.hook_entries(root)
               if "memory recall" in c and "--recent" in c]
    assert recents == [], recents


@pytest.mark.parametrize("argv", [["memory", "recall", "quasar ledger", "--json"],
                                  ["memory", "recall", "--recent", "--since", "30d", "--json"]],
                         ids=["query", "recent"])
def test_ac8c_agent_recall_is_channel_recall_not_precompact(store, argv):
    """AC-8c recall: an agent (`CLAUDECODE=1`) `rmx memory recall <q>` AND an agent
    `rmx memory recall --recent` both log channel `recall` with invocation `agent` -- never
    `precompact` (the `--recent` rule needs invocation == hook)."""
    root = store
    before = h.line_count(_ev_path(root))
    h.run_rmx(argv, root=root, CLAUDECODE="1", RMX_PARTITION="intuition")
    evs = _new_events(_ev_path(root), before)
    assert not _of_channel(evs, "precompact"), "an agent --recent recall logged `precompact`"
    _check_channel(evs, "recall", kind_ok=lambda k: k == "memory",
                   partition_ok=lambda p: p == "intuition")
    assert {e["invocation"] for e in evs} == {"agent"}


def test_ac8c_context_channel_through_mcp_and_cli(store):
    """AC-8c context: an MCP `rmx_context` call through the real stdio server and a CLI
    `rmx context` call each append `context` events (kind by R10a, project partition); the MCP
    call's query_id equals its `context-mcp` query.log row's.

    Neither leg is given a session, so both resolve NONE (R9: null, never a guess) -- asserted,
    because the CLI child's owner lookup walks the RUNNER's process chain: under Claude Code it
    finds the real Claude pid, and a pointer for that pid in the sandbox `by-pid/` (written by
    an AC-8b input hook in this module before `_fresh_pointer_dir` reset it per test, bug-133)
    gave this leg `sess-emit` -- the one-off two-query_id failure of the 2026-10-16 GREEN run
    was this leak, now named instead of surfacing as a query_id mismatch."""
    root = store
    part = _store_partition(root)
    before = h.line_count(_ev_path(root))
    before_rows = h.line_count(root / "query.log")
    with h.McpServer(root) as m:
        out = m.tool("rmx_context", {"ref": "zorbulate"})
        assert not out["isError"], out["text"][:500]
    evs = _new_events(_ev_path(root), before)
    _check_channel(evs, "context", kind_ok=lambda k: k in ("code", "doc", "concept", "memory"),
                   partition_ok=lambda p: bool(p))
    rows = [x for x in h.jsonl(root / "query.log")[before_rows:]
            if x.get("source") == "context-mcp"]
    assert len(rows) == 1 and rows[0].get("query_id") == evs[0]["query_id"], rows
    assert {e["invocation"] for e in evs} == {"mcp"}
    assert {e["session"] for e in evs} == {None}, {e["session"] for e in evs}
    before = h.line_count(_ev_path(root))
    h.run_rmx(["context", "zorbulate"], root=root)
    cli = _new_events(_ev_path(root), before)
    assert {e.get("session") for e in cli} <= {None}, (
        "isolation: the CLI leg resolved a session from a pointer it did not write "
        f"(the runner's Claude pid): {sorted({str(e.get('session')) for e in cli})}")
    _check_channel(cli, "context",
                   kind_ok=lambda k: k in ("code", "doc", "concept", "memory"),
                   partition_ok=lambda p: p == part or p == "intuition")


# ---- the agent `recall` channel's TABLE output (round 13 #b3; ch-bsd r2 b1/s1/m1) ---------

LONG_NAME = "feedback_" + "very_long_memory_name_segment_" * 3 + "end"      # > 80 columns
TABLE_NAMES = ("name", "id", "rank", "score", "1", LONG_NAME)            # r2 #m1 + #s1 (M3c)
SUBJECT = "subject_zebra_rules"
# r3 #s1: one memory whose CONTENT spans several lines -- a table cell that is not made one
# line prints its row over several lines, so later rows can no longer be found by index.
MULTILINE = "multiline_zebra_note"
MULTILINE_BODY = "zebrafish ledger multi-line rule\nsecond line of the body\nthird line"
# r3 #m1: names rich would rewrite (emoji code, trailing backslash, markup-like brackets).
ODD_NAMES = ("fix:smile:now", "trail\\", "[bold]loud")


@pytest.fixture(scope="module")
def table_store():
    """A second store for the table legs: memories in `intuition` whose names collide with
    the table's header and rank cells (`name`, `id`, `rank`, `score`, `1`, r2 #m1) and one
    longer than 80 columns (r2 #s1 M3c: a terminal-width fit cuts it to `…`), all filed under
    one subject (the `--subject` table route, r2 #b1), embedded, served by a real daemon."""
    import rmx_sandbox
    from refmatrix import daemon as dm
    from refmatrix.store import Store
    root = rmx_sandbox.new_store_root(Path(os.environ["RMX_SANDBOX_ROOT"]))
    s = Store(root)
    s.init()
    try:
        with s.with_partition("intuition"):
            subj = s.add_memory(name=SUBJECT, content="zebra rules subject", mtype="subject")
            for i, nm in enumerate(TABLE_NAMES):
                leaf = s.add_memory(name=nm, content=f"zebrafish ledger rule {i}: tally",
                                    mtype="feedback")
                s.link_part_of(leaf, subj)
            leaf = s.add_memory(name=MULTILINE, content=MULTILINE_BODY, mtype="feedback")
            s.link_part_of(leaf, subj)
    finally:
        s.close()
    d = h.SandboxDaemon(root)
    try:
        res = dm.call(root, "embed", {"kinds": ["memory"], "partition": "intuition"},
                      timeout=600)
        assert res.get("ok"), res
        yield root
    finally:
        d.stop()
        rmx_sandbox.remove_tree(root.parent)


def _agent_table(root: Path, argv: list[str], **extra):
    import subprocess
    env = h.rmx_env(root, CLAUDECODE="1", RMX_PARTITION="intuition", **extra)
    return subprocess.run([h.rmx_bin(), *argv], env=env, cwd=str(root.parent),
                          capture_output=True, timeout=180)


def _row_line(out: bytes, off: int) -> bytes:
    start = out.rfind(b"\n", 0, off) + 1
    end = out.find(b"\n", off)
    return out[start:end if end >= 0 else len(out)]


def _check_table_delivery(root: Path, r, before: int, what: str) -> list[dict]:
    """Round 13 #b3 for one TABLE call: delivered events whose byte spans sit on the item's OWN
    row's name cell (after the header rule, `│ ` before, padding after, the row's id cell on
    the same line -- r2 #m1), with `payload_bytes` = len(stdout) and `block_sha` = its sha256;
    every row the table printed is delivered (no `delivered_unspanned`)."""
    out = r.stdout
    err = r.stderr.decode("utf-8", "replace")
    assert r.returncode == 0, err[-800:]
    assert not out.lstrip().startswith(b"["), f"fixture: {what} must be the TABLE output"
    assert "delivered_unspanned" not in err, f"{what}: items printed but not delivered: {err}"
    evs = _require_events(_new_events(_ev_path(root), before), "recall", what)
    _one_call(evs)
    delivered = [e for e in evs if e["stage"] == "delivered"]
    assert delivered, f"{what}: the table printed rows but no `delivered` event was emitted"
    body = out.find("┡".encode())
    assert body >= 0, f"fixture: no header rule in {out[:300]!r}"
    for e in delivered:
        assert e["invocation"] == "agent" and e["block_id"] == "recall", e
        assert e["payload_bytes"] == len(out), (
            f"{what}: delivered payload_bytes {e['payload_bytes']!r} != {len(out)} stdout bytes")
        assert e["block_sha"] in (_sha(out), _sha(out.rstrip(b"\n"))), (
            f"{what}: delivered block_sha {e['block_sha']!r} is not the stdout's sha256")
        off, n = e["offset_bytes"], e["bytes"]
        assert isinstance(off, int) and isinstance(n, int) and off >= 0 and n > 0, (off, n)
        name = e["name"].encode()
        assert out[off:off + n] == name, (
            f"{what}: span [{off},{off + n}) is {out[off:off + n]!r}, not {name!r}")
        line = _row_line(out, off)
        assert off > body, f"{what}: {e['name']!r} spanned in the HEADER: {line!r}"
        assert out[off - len("│ ".encode()):off] == "│ ".encode() and out[off + n:off + n + 1] \
            == b" ", f"{what}: {e['name']!r} spanned outside a name cell: {line!r}"
        assert f"│ {e['entity_id']} ".encode() in line, (
            f"{what}: {e['name']!r} spanned on another row (id {e['entity_id']}): {line!r}")
    return evs


@pytest.mark.parametrize("argv", [["memory", "recall", "quasar ledger"],
                                  ["memory", "recall", "--recent", "--k", "5"]],
                         ids=["query", "recent"])
def test_b3_agent_recall_default_table_output_delivers_with_byte_spans(store, argv):
    """Round 13 #b3 (R10/R11, the agent `recall` channel): `rmx memory recall <q>` AND
    `rmx memory recall --recent --k 5` (ch-bsd r2 b1: the sibling table route) in the DEFAULT
    table output deliver every printed memory with byte spans over the stdout BYTES (the box
    characters are multibyte), payload_bytes and block_sha; stderr never says
    `delivered_unspanned`. RED at HEAD: query leg -- null spans (r1); recent leg -- 0
    delivered and `delivered_unspanned=5` (r2 b1-r2)."""
    root = store
    before = h.line_count(_ev_path(root))
    r = _agent_table(root, argv)
    assert any(b >= 0x80 for b in r.stdout), "fixture: the table carries no multibyte byte"
    evs = _check_table_delivery(root, r, before, " ".join(argv[2:]))
    retrieved = [e for e in evs if e["stage"] == "retrieved"]
    printed = {e["name"] for e in retrieved if e["name"].encode() in r.stdout}
    assert printed and printed <= {e["name"] for e in evs if e["stage"] == "delivered"}, printed


@pytest.mark.parametrize("argv", [["memory", "recall", "zebrafish ledger", "--k", "10"],
                                  ["memory", "recall", "--recent", "--k", "10"],
                                  ["memory", "recall", "--subject", SUBJECT, "--k", "10"]],
                         ids=["query", "recent", "subject"])
def test_r2_table_spans_land_on_each_items_own_name_cell(table_store, argv):
    """ch-bsd r2 #m1 + #b1 + #s1 (M3c): memories named `name`, `id`, `rank`, `score` and `1`
    each get their span on their OWN row's name cell -- never the header (`┃ rank ┃ score ┃ id
    ┃ name ┃`) or a rank/id cell -- and a name longer than 80 columns is printed whole (no
    `…`) and spanned, on the query, recent and subject table routes. RED at HEAD: query --
    `name`/`score`/`id`/`rank` span the header; recent/subject -- no delivered events."""
    root = table_store
    before = h.line_count(_ev_path(root))
    r = _agent_table(root, argv)
    evs = _check_table_delivery(root, r, before, " ".join(argv[2:]))
    got = {e["name"] for e in evs if e["stage"] == "delivered"}
    want = set(TABLE_NAMES) | {MULTILINE}
    assert want <= got, f"not delivered: {want - got}"
    assert LONG_NAME.encode() in r.stdout, "M3c: the long name was cut (natural width lost)"


_GMD_HEADING = re.compile(rb"^## (.+) \{#.+\}$", re.M)


@pytest.mark.parametrize("argv", [["memory", "recall", "zebrafish ledger", "--k", "20", "--gmd"],
                                  ["memory", "recall", "--recent", "--k", "20", "--gmd"],
                                  ["memory", "recall", "--subject", SUBJECT, "--k", "20",
                                   "--gmd"]],
                         ids=["query", "recent", "subject"])
def test_r3_gmd_recall_spans_each_name_on_its_own_heading(table_store, argv):
    """ch-bsd r3 #s1: `rmx memory recall --gmd` (query, --recent, --subject) delivers every
    memory with a span that is EXACTLY its name on its OWN `## <name> {#<name>}` heading --
    starting right after `## `, followed by ` {#` -- with payload_bytes = len(stdout) and
    block_sha its sha256; every heading the document prints is delivered, nothing is
    `delivered_unspanned`. Kills: GMD spans None (0 delivered), GMD spans 1 byte off."""
    root = table_store
    before = h.line_count(_ev_path(root))
    r = _agent_table(root, argv)
    out, err = r.stdout, r.stderr.decode("utf-8", "replace")
    assert r.returncode == 0 and out.startswith(b"---"), (out[:200], err[-600:])
    assert "delivered_unspanned" not in err, f"--gmd: items printed but not delivered: {err}"
    evs = _require_events(_new_events(_ev_path(root), before), "recall", "r3 --gmd")
    _one_call(evs)
    delivered = [e for e in evs if e["stage"] == "delivered"]
    for e in delivered:
        assert e["payload_bytes"] == len(out), (e["payload_bytes"], len(out))
        assert e["block_sha"] in (_sha(out), _sha(out.rstrip(b"\n"))), e["block_sha"]
        off, n = e["offset_bytes"], e["bytes"]
        name = e["name"].encode()
        assert isinstance(off, int) and out[off:off + n] == name, (
            f"--gmd: span [{off},{off + n}) is {out[off:off + n]!r}, not {name!r}")
        line_start = out.rfind(b"\n", 0, off) + 1
        assert out[line_start:off] == b"## " and out[off + n:off + n + 3] == b" {#", (
            f"--gmd: {e['name']!r} not spanned on its own heading: "
            f"{_row_line(out, off)!r}")
    headings = {m.decode() for m in _GMD_HEADING.findall(out)}
    got = {e["name"] for e in delivered}
    assert headings and headings <= got, f"--gmd: headings not delivered: {headings - got}"
    assert set(TABLE_NAMES) | {MULTILINE} <= got, set(TABLE_NAMES) | {MULTILINE} - got


@pytest.fixture(scope="module")
def odd_store():
    """r3 #m1: memories whose NAMES rich would rewrite as markup or emoji, embedded, served."""
    import rmx_sandbox
    from refmatrix import daemon as dm
    from refmatrix.store import Store
    root = rmx_sandbox.new_store_root(Path(os.environ["RMX_SANDBOX_ROOT"]))
    s = Store(root)
    s.init()
    try:
        with s.with_partition("intuition"):
            for i, nm in enumerate(ODD_NAMES):
                s.add_memory(name=nm, content=f"walrus ledger rule {i}: tally", mtype="feedback")
    finally:
        s.close()
    d = h.SandboxDaemon(root)
    try:
        res = dm.call(root, "embed", {"kinds": ["memory"], "partition": "intuition"},
                      timeout=600)
        assert res.get("ok"), res
        yield root
    finally:
        d.stop()
        rmx_sandbox.remove_tree(root.parent)


@pytest.mark.parametrize("argv", [["memory", "recall", "walrus ledger", "--k", "10"],
                                  ["memory", "recall", "--recent", "--k", "10"]],
                         ids=["query", "recent"])
def test_r3_table_prints_names_verbatim_and_spans_them_exactly(odd_store, argv):
    """ch-bsd r3 #m1: a memory named `fix:smile:now`, `trail\\` or `[bold]loud` prints in the
    table VERBATIM (no emoji, no doubled backslash, no markup) and its span is exactly the
    name, ending at the cell's padding (a prefix match is not a span). RED at HEAD:
    `fix:smile:now` prints as an emoji (unspanned), `trail\\` prints `trail\\\\`."""
    root = odd_store
    before = h.line_count(_ev_path(root))
    r = _agent_table(root, argv)
    for nm in ODD_NAMES:
        assert f"│ {nm} ".encode() in r.stdout, (
            f"r3 #m1: {nm!r} not printed verbatim in its cell:\n{r.stdout.decode()[:1500]}")
    evs = _check_table_delivery(root, r, before, " ".join(argv[2:]))
    got = {e["name"] for e in evs if e["stage"] == "delivered"}
    assert set(ODD_NAMES) <= got, set(ODD_NAMES) - got


def test_r3_recent_table_labels_global_rows(store, global_daemon):
    """ch-bsd r3 #m2: `--recent --scope both` prints a GLOBAL row with its `[global]` label
    (the one table path owns the label, not the query caller), and its delivered event
    (global file) spans exactly its name on that row. RED at HEAD: the recent cells carry the
    bare name. (`--subject … --scope both` is not a leg: `verbs.memory_recall` asks the global
    store with no query and `recent=False` in subject mode, so it returns no global rows --
    read at HEAD a6c5634+; the label lives in the one table path either way.)"""
    root, groot = store, global_daemon
    before_g = h.line_count(_ev_path(groot))
    r = _agent_table(root, ["memory", "recall", "--recent", "--k", "20", "--scope", "both"])
    out = r.stdout.decode("utf-8")
    lines = [ln for ln in out.splitlines() if "reference_quasar_global" in ln]
    assert lines, f"fixture: no global row in the table: {out[:800]} {r.stderr[-400:]!r}"
    assert all("reference_quasar_global [global]" in ln for ln in lines), (
        f"r3 #m2: the global row has no [global] label: {lines}")
    gev = [e for e in _new_events(_ev_path(groot), before_g)
           if e.get("stage") == "delivered" and e.get("name") == "reference_quasar_global"]
    assert len(gev) == 1 and gev[0]["scope"] == "global", gev
    off, n = gev[0]["offset_bytes"], gev[0]["bytes"]
    assert r.stdout[off:off + n] == b"reference_quasar_global", r.stdout[off:off + n]


def test_r2_global_table_row_is_labelled_global(store, global_daemon):
    """ch-bsd r2 #s1 (M3b): a GLOBAL memory in the agent's table recall prints with its
    `[global]` label (rich read a bare `[global]` as markup and dropped it, so the row printed
    as a project one -- 21.1 r1 #b3), and its delivered event is scope=global in the global
    file with its span on that row. Kills the unescaped-`[global]` mutation."""
    root, groot = store, global_daemon
    before_g = h.line_count(_ev_path(groot))
    r = _agent_table(root, ["memory", "recall", "quasar ledger reconcile", "--k", "20",
                                  "--scope", "both"])
    out = r.stdout.decode("utf-8")
    lines = [ln for ln in out.splitlines() if "reference_quasar_global" in ln]
    assert lines, f"fixture: no global row in the table: {out[:800]} {r.stderr[-400:]!r}"
    assert all("[global]" in ln for ln in lines), (
        f"M3b: the global row lost its [global] label: {lines}")
    gev = [e for e in _new_events(_ev_path(groot), before_g)
           if e.get("stage") == "delivered" and e.get("name") == "reference_quasar_global"]
    assert len(gev) == 1 and gev[0]["scope"] == "global", gev
    span = r.stdout[gev[0]["offset_bytes"]:gev[0]["offset_bytes"] + gev[0]["bytes"]]
    assert span == b"reference_quasar_global", span


def test_r2_unspanned_delivered_items_are_counted_never_written(store, capsys):
    """ch-bsd r2 #s1 (M8), the `call_events` backstop (R10: a delivered event IS a span): an
    item handed as delivered without a span is NOT written as `delivered` (no null-offset
    events) and is counted on stderr (`delivered_unspanned=<n>`); a spanned sibling is
    written. Kills the mutation that writes unspanned items again."""
    from refmatrix import telemetry
    root = store
    payload = b"| mem_spanned_x |"
    spanned = {"name": "mem_spanned_x", "entity_id": 901, "catalog_kind": "memory",
               "mtype": "feedback", "scope": "project", "partition": "intuition", "rank": 1,
               "offset_bytes": 2, "bytes": len("mem_spanned_x")}
    unspanned = {**spanned, "name": "mem_unspanned_y", "entity_id": 902, "rank": 2,
                 "offset_bytes": None, "bytes": None}
    before = h.line_count(_ev_path(root))
    telemetry.emit_call(root, channel="recall", invocation="agent", session=None,
                        query_id="e" * 32, retrieved=[spanned, unspanned],
                        delivered=[spanned, unspanned], payload=payload, block_id="recall")
    evs = _new_events(_ev_path(root), before)
    dl = [e for e in evs if e["stage"] == "delivered"]
    assert [e["name"] for e in dl] == ["mem_spanned_x"], dl
    assert all(e["offset_bytes"] is not None for e in evs if e["stage"] == "delivered")
    assert "delivered_unspanned=1" in capsys.readouterr().err


def test_r2_counting_stream_close_never_flushes_or_closes_the_wrapped_stream():
    """ch-bsd r2 #s1 (M7, plan-9 r5 #m-11): `CountingStream.close()` -- called by `io.IOBase`'s
    finalizer when `cli_entry` drops the proxy -- closes the PROXY only. Flushing the wrapped
    `sys.__stdout__` there printed a SECOND "Exception ignored ... BrokenPipeError" naming
    `telemetry.py` on a closed consumer. Deterministic leg: a wrapped stream whose flush
    raises BrokenPipeError is neither flushed nor closed by close() or by finalization."""
    import gc
    from refmatrix import telemetry

    class Inner:
        flushed = closed = 0

        def write(self, s):
            return len(s)

        def flush(self):
            Inner.flushed += 1
            raise BrokenPipeError(32, "Broken pipe")

        def close(self):
            Inner.closed += 1

    p = telemetry.CountingStream(Inner())
    p.write("x" * 10)
    try:
        p.close()
    except BrokenPipeError as e:
        raise AssertionError(f"M7: close() flushed the wrapped stream and raised {e!r}")
    assert p.closed
    q = telemetry.CountingStream(Inner())
    del q
    gc.collect()                    # IOBase's finalizer calls close(); an error there is ignored
    assert (Inner.flushed, Inner.closed) == (0, 0), (
        f"M7: closing/finalizing the proxy flushed the wrapped stream {Inner.flushed}x and "
        f"closed it {Inner.closed}x")


def test_r2_closed_pipe_reports_the_broken_pipe_once_never_from_telemetry(store):
    """ch-bsd r2 #s1 (M7) end to end: `rmx telemetry --agent-usage` into a pipe whose reader
    closed before the first write reports the broken pipe exactly ONCE (the interpreter's own
    stdout line) and never in a traceback naming `telemetry.py`. (Regression guard: on
    Python 3.14 this leg alone does not kill the close()-flushes mutation -- the wrapped
    buffer is already drained when the proxy is finalized; the unit leg above does.)"""
    import subprocess
    env = h.rmx_env(store, CLAUDECODE="1", RMX_PARTITION="intuition")
    r = subprocess.run(["/bin/bash", "-c", "rmx telemetry --agent-usage | (exec 0<&-; sleep 0.5)"],
                       env=env, cwd=str(store.parent), capture_output=True, text=True,
                       timeout=180)
    err = r.stderr
    assert "telemetry.py" not in err, f"a traceback names telemetry.py:\n{err[-2000:]}"
    n = err.count("Traceback (most recent call last)") + err.count("Exception ignored")
    assert n == 1, f"the broken pipe was reported {n} times (expected once):\n{err[-2000:]}"


# ---- AC-10 -----------------------------------------------------------------------------------


@pytest.fixture
def global_daemon(store):
    """The SANDBOX global store (`$RMX_HOME`, never the live `~/.refmatrix`) holding one
    behaviour memory, served by its own real daemon for the leg."""
    from refmatrix import hub
    from refmatrix.store import Store
    groot = h.global_root()
    assert str(groot).startswith(os.environ["RMX_SANDBOX_ROOT"]), groot
    s = Store(groot)
    try:
        with s.with_partition(hub.GLOBAL_PARTITION):
            if not any(r.get("name") == "reference_quasar_global"
                       for r in s.recent_memories(since_seconds=None, limit=100)):
                s.add_memory(name="reference_quasar_global",
                             content="global rule: quasar ledger reconcile weekly",
                             mtype="reference")
    finally:
        s.close()
    d = h.SandboxDaemon(groot, RMX_PARTITION=hub.GLOBAL_PARTITION)
    try:
        yield groot
    finally:
        d.stop()


def test_ac10_global_hit_goes_to_the_global_file_project_hit_to_the_project_file(
        store, global_daemon):
    """AC-10: a recall returning one project and one global memory appends the global hit to the
    GLOBAL root's recall-events.jsonl with scope=global and `name` set, and the project hit to
    the project file -- never the other way round."""
    root, groot = store, global_daemon
    before_p = h.line_count(_ev_path(root))
    before_g = h.line_count(_ev_path(groot))
    r = _run_prompt_recall(root, "quasar ledger reconcile")
    # Task 25.1 R7 (2026-11-13 contract update): a `--pack` payload, not `--json`; a named
    # hit's scope is its fetch pointer's (R6: a global hit reads `--scope global`).
    payload = h.pack_rows(r.stdout)
    assert any(p.get("scope") == "global" for p in payload), \
        f"fixture: the recall must return a global hit: {payload} {r.stderr[-400:]!r}"
    gev = _new_events(_ev_path(groot), before_g)
    pev = _new_events(_ev_path(root), before_p)
    assert [e for e in gev if e.get("name") == "reference_quasar_global"], \
        "AC-10: the global hit has no event in the GLOBAL recall-events.jsonl"
    for e in gev:
        assert e["scope"] == "global" and e["name"], e
    assert pev and all(e["scope"] == "project" for e in pev), pev[:2]
    assert not [e for e in pev if e.get("name") == "reference_quasar_global"], \
        "a global hit was written to the PROJECT file"


# ---- AC-12 -----------------------------------------------------------------------------------

R10A = [
    ("code", None, "code"), ("code", "anything", "code"),
    ("doc", None, "doc"), ("doc", "x", "doc"),
    ("concept", None, "concept"), ("concept", "y", "concept"),
    ("memory", "subject", "subject"), ("memory", "session", "session"),
    ("memory", "feedback", "memory"), ("memory", None, "memory"),
    ("memory", "session/digest", "memory"),
]


@pytest.mark.parametrize("entity_kind,mtype,want", R10A)
def test_ac12_event_kind_maps_every_table_row(entity_kind, mtype, want):
    """AC-12: telemetry.event_kind returns R10a's value for every row of its table."""
    from refmatrix import telemetry
    assert hasattr(telemetry, "event_kind"), "R10a: telemetry.event_kind not built"
    assert telemetry.event_kind(entity_kind, mtype) == want


@pytest.mark.parametrize("entity_kind", ["function", "class", "session", "", "weird"])
def test_ac12_unknown_catalog_kind_maps_to_none(entity_kind):
    """AC-12: an unknown catalog kind maps to None (no event for that item), never copied raw."""
    from refmatrix import telemetry
    assert hasattr(telemetry, "event_kind"), "R10a: telemetry.event_kind not built"
    assert telemetry.event_kind(entity_kind, None) is None


def test_ac12_every_kind_in_the_ac8_corpus_maps(store):
    """AC-12: after ingesting AC-8's corpus, every distinct (entity kind, memory mtype) pair the
    catalog holds maps to a non-None event kind, so a new catalog kind fails HERE."""
    import subprocess
    import sys
    from refmatrix import telemetry
    root = store
    code = ("import json,sys;from pathlib import Path;from refmatrix.store import Store\n"
            "s=Store(Path(sys.argv[1]),read_only=True)\n"
            "rows=s._connect().execute(\"SELECT DISTINCT e.kind, mc.mtype FROM entities e "
            "LEFT JOIN memory_content mc ON mc.entity_id = e.id\").fetchall()\n"
            "s.close();print(json.dumps([list(r) for r in rows]))")
    from refmatrix import daemon as dm
    dm.call(root, "snapshot", {"force": True}, timeout=120)
    p = subprocess.run([sys.executable, "-c", code, str(root)], capture_output=True, text=True,
                       env=h.rmx_env(root), timeout=120)
    assert p.returncode == 0, p.stderr[-800:]
    pairs = [tuple(x) for x in json.loads(p.stdout.strip().splitlines()[-1])]
    kinds = {k for k, _ in pairs}
    assert {"code", "doc", "concept", "memory"} <= kinds, pairs    # fixture: the corpus is real
    assert hasattr(telemetry, "event_kind"), "R10a: telemetry.event_kind not built"
    unmapped = [pr for pr in pairs if telemetry.event_kind(*pr) is None]
    assert not unmapped, f"catalog (kind, mtype) pairs R10a does not map: {unmapped}"


# ---- task U1 AC-8: the schema's readers do not move ---------------------------------------------

U1_NEW_FIELDS = ("cue", "cue_n", "path", "mode", "mode_n")


def test_u1_held_out_rows_keep_the_event_schema(store):
    """Task U1 AC-8 (`workflow/plans/task-U1-use-observations.md`): `held_out` is an event stage
    and the five additive fields (D2, D2b) are written fields; a rate-1 scan-prompt through the
    generated hook writes `held_out` rows whose `v` is 1, that carry every field, that
    `row_provenance` classes `attributed` for this store, and that the delivered-set lookup
    behind `used` events (`delivered_in_session`) never reads as deliveries. Kills M11."""
    from refmatrix import telemetry
    root = store
    assert "held_out" in telemetry.EVENT_STAGES, telemetry.EVENT_STAGES
    missing = [f for f in U1_NEW_FIELDS if f not in telemetry.RECALL_EVENT_FIELDS_V1]
    assert not missing, f"U1 D2: fields not in RECALL_EVENT_FIELDS_V1: {missing}"
    sess = f"u1-ac8-{os.getpid()}-{time.monotonic_ns()}"
    h.mark_token(sess)
    rate = root / "use-holdout.rate"
    before = h.line_count(_ev_path(root))
    rate.write_text("1\n")
    try:
        cmd = h.generated_cmd(root, "UserPromptSubmit", "scan-prompt")
        h.run_hook_bytes(cmd, root=root, envelope=_envelope(SCAN_PROMPT, session=sess))
    finally:
        rate.unlink(missing_ok=True)
    evs = [e for e in _new_events(_ev_path(root), before) if e.get("session") == sess]
    held = [e for e in evs if e.get("stage") == "held_out"]
    assert held, (f"U1 D3: a rate-1 scan-prompt over doc/code items wrote no held_out row; "
                  f"stages={sorted({e.get('stage') for e in evs})}")
    for e in held:
        assert e["v"] == 1, e["v"]
        absent = [f for f in telemetry.RECALL_EVENT_FIELDS_V1 if f not in e]
        assert not absent, f"a held_out row lacks {absent}"
        assert telemetry.row_provenance(e, reader_root=root, source="events") == "attributed"
    dset = telemetry.delivered_in_session(sess, root=root)
    held_keys = {(e["name"], e["kind"], e["scope"]) for e in held}
    assert not (held_keys & set(dset)), (
        f"a withheld item reads as delivered to the used-event lookup: {held_keys & set(dset)}")


# ---- folded from test_task21_1_used_events.py: Task 21.1 AC-11 (R12): `used` events, one AC per evidence kind -- RED tests. 

ALPHA = "feedback_alpha_rule"
BETA = "reference_beta_ref"
GAMMA = "feedback_gamma_rule"
# The per-prompt recall prompt. The GLOBAL leg is a substring search (`search_memories`: name or
# content LIKE %prompt%), so BETA's content carries this prompt verbatim.
RECALL_PROMPT_task21_1_used_events = "apply the alpha rule"
ALPHA_BODY = "Always apply the alpha rule before merging parsers."
BETA_BODY = f"beta guide: {RECALL_PROMPT_task21_1_used_events} with the beta ref"
GAMMA_BODY = "The gamma rule: never merge on red."


# ---- fixtures -------------------------------------------------------------------------------


def _sid(tag: str) -> str:
    sid = f"{tag}-{uuid.uuid4().hex[:10]}"
    h.mark_token(sid)                      # the live-log guard attributes a leak of it (bug-134)
    return sid


def _seed(root: Path, *, alpha_memory=True, code=(), memories_in_intuition=(),
          concepts=()) -> dict:
    """Seed the sandbox project store BEFORE its daemon starts (the conftest's per-test store).

    code: [(concept_name, code_name)] -- a code entity `code_name` in the project partition,
      reached by a DIFFERENTLY named concept, so scan-prompt delivers the code item (CONTENT
      MATCH) without a same-named concept item that would add a third delivered key.
    memories_in_intuition: [(name, body)] in partition `intuition`.
    concepts: bare concept names in the project partition (11e's thin concept node)."""
    from refmatrix.store import Store
    proj = root.parent
    src = proj / "pkg" / "rules.py"
    src.parent.mkdir(exist_ok=True)
    lines = []
    for _c, nm in code:
        lines += [f"def {nm}():", f"    '''{nm} implementation'''", "    return 1", ""]
    src.write_text("\n".join(lines) or "# empty\n")
    ids: dict = {}
    s = Store(root)
    try:
        for cname, nm in code:
            c = s.add_concept(cname)
            e = s.upsert_entity("code", nm, path=str(src), tldr=f"def {nm}()")
            s.link("defines", c, e)
            s.link("mentions", c, e)
        for cname in concepts:
            s.add_concept(cname)
        if alpha_memory:
            ids[ALPHA] = s.add_memory(ALPHA, ALPHA_BODY, mtype="feedback")
            s.add_memory("unrelated_soup_note", "cooking recipes for soup", mtype="project")
        if memories_in_intuition:
            with s.with_partition("intuition"):
                for nm, body in memories_in_intuition:
                    ids[nm] = s.add_memory(nm, body, mtype="feedback")
        s.flush_fragments()
    finally:
        s.close()
    r = h.run_rmx(["embed", "--kinds", "memory"], root=root, timeout=600)
    assert r.returncode == 0, f"fixture: embed failed: {r.stderr[-800:]}"
    if memories_in_intuition:
        r = h.run_rmx(["embed", "--kinds", "memory"], root=root, timeout=600,
                      RMX_PARTITION="intuition")
        assert r.returncode == 0, f"fixture: intuition embed failed: {r.stderr[-800:]}"
    return ids


def _seed_global() -> Path:
    """reference_beta_ref in the SANDBOX global store (partition `global`), before its daemon."""
    from refmatrix.store import Store
    g = h.global_root()
    gs = Store(g)
    try:
        with gs.with_partition("global"):
            gs.add_memory(BETA, BETA_BODY, mtype="reference")
    finally:
        gs.close()
    return g


# ---- calls ----------------------------------------------------------------------------------

def _prompt_recall(root: Path, session: str, prompt: str = RECALL_PROMPT_task21_1_used_events, **extra) -> list:
    """The GENERATED per-prompt recall hook (`prompt_recall` channel), S's envelope on stdin.
    Returns the hits the payload NAMES. Task 25.1 R7 (2026-11-13 contract update): the hook
    prints a `--pack` text payload, not a `--json` list, so the named hits are read from its
    hook lines (`h.pack_rows`); an empty stdout (a degraded hook, d8) names none."""
    cmd = h.generated_cmd(root, "UserPromptSubmit", "memory recall --stdin-json")
    r = h.run_hook(cmd, root=root, timeout=300, envelope={
        "session_id": session, "prompt": prompt, "hook_event_name": "UserPromptSubmit",
        "cwd": str(root.parent)}, **extra)
    assert r.returncode == 0, f"fixture: recall hook failed: {r.stderr[-800:]}"
    return h.pack_rows(r.stdout)


def _scan(root: Path, session: str, prompt: str) -> str:
    """The GENERATED UserPromptSubmit scan-prompt hook (`scan_prompt` channel)."""
    cmd = h.generated_cmd(root, "UserPromptSubmit", "scan-prompt")
    r = h.run_hook(cmd, root=root, envelope={
        "session_id": session, "prompt": prompt, "hook_event_name": "UserPromptSubmit",
        "cwd": str(root.parent)})
    return r.stdout


def _agent(root: Path, args, session: str | None, **extra):
    """An AGENT call: `CLAUDECODE=1` (R2 -> invocation `agent`), session via RMX_SESSION."""
    env = {"CLAUDECODE": "1", **extra}
    if session is not None:
        env["RMX_SESSION"] = session
    return h.run_rmx(args, root=root, **env)


def _used(path_root: Path, session: str) -> list:
    return [e for e in h.events(path_root)
            if e.get("stage") == "used" and e.get("session") == session]


def _all_used(root: Path, g: Path, session: str) -> list:
    return _used(root, session) + _used(g, session)


def _delivered(path_root: Path, session: str, name: str, kind: str) -> list:
    return [e for e in h.events(path_root)
            if e.get("stage") == "delivered" and e.get("session") == session
            and e.get("name") == name and e.get("kind") == kind]


def _ref_delivery(path_root: Path, u: dict) -> dict:
    """The delivery a `used` event must point to (R12, round 13 #s1): the NEWEST delivered
    event of the same (name, kind) in the session from a DIFFERENT call -- a context call's own
    delivery of the key is excluded from its lookup by `query_id`, so it is never the target."""
    ds = [d for d in _delivered(path_root, u["session"], u["name"], u["kind"])
          if d.get("query_id") != u["query_id"]]
    assert ds, f"no earlier delivery of {(u['name'], u['kind'])} by another call: {u}"
    return ds[-1]


def _prompt_recall_delivering(root: Path, session: str, name: "str | tuple[str, ...]",
                              *, daemons, deadline_s: float = 60.0, **extra) -> list:
    """The generated per-prompt recall, required to DELIVER `name` (setup, not the AC).

    READINESS first, not a retry count (bug-184 r6, ch-bsd r6 #b-1, 2026-11-09): every
    sandbox daemon in `daemons` is waited on until its startup warmup has its embed AND rerank
    models warm (`SandboxDaemon.wait_models_warm`). A sandbox has no hub, so each fresh daemon
    cold-loads private workers (~7.5 s embed + ~5 s rerank idle), and a recall issued inside
    that window misses the hook's `--timeout 5` (`skipped_budget`) on every machine, load or
    none. The r5 helper allowed 3 attempts, which covered the window only while it was under
    15 s, and the full suite still failed 4 setups.

    After readiness the hook is called until it delivers or `deadline_s` passes (a bound on
    the setup, not a tuned count). Every attempt is a real hook call in `session`; an empty
    degrade adds no delivered event and a delivering one emits no `used` (the hook invocation
    is never a use), so a retry cannot change what an AC counts (ac11a's `deltas[0]` still
    holds). A retry WARNS with the failed attempts' `query.log` outcomes; a hook that never
    delivers (audit mutation H1: it prints `[]` always) fails with a SETUP AssertionError
    listing every attempt -- never a silent pass.

    `name` may be a tuple: every one of them must be delivered by ONE attempt (AC-11c needs
    the project AND the global memory)."""
    import warnings
    want = (name,) if isinstance(name, str) else tuple(name)
    warm = [d.wait_models_warm() for d in daemons]
    seen = []
    deadline = time.monotonic() + deadline_s      # monotonic: a host sleep is not setup time
    while True:
        n0 = h.line_count(root / "query.log")
        rows = _prompt_recall(root, session, **extra)
        rec = [q for q in h.jsonl(root / "query.log")[n0:] if q.get("kind") == "recall"]
        outcome = [(q.get("outcome"), q.get("error"), q.get("latency_ms"), q.get("cardinality"))
                   for q in rec]
        seen.append({"names": [r.get("name") for r in rows], "query_log": outcome})
        if all(w in seen[-1]["names"] for w in want):
            if len(seen) > 1:
                # r2 #m4: a retry happened AFTER readiness -- RECORD why (the failed attempts'
                # query.log outcome: skipped_budget, error, or ok-but-empty), never assume.
                warnings.warn(f"AC-11 setup: prompt recall needed {len(seen)} attempts after "
                              f"the models were warm ({warm}); earlier attempts: {seen[:-1]}")
            return rows
        if time.monotonic() >= deadline:
            raise AssertionError(
                f"setup: the prompt recall never delivered {want!r} within {deadline_s:.0f}s "
                f"after the models were warm ({warm}); {len(seen)} attempts, per attempt "
                f"(names, query.log (outcome, error, latency_ms, cardinality)): {seen}")
        time.sleep(1.0)


def _wait_context_without(root: Path, ref: str, text: str, session: str | None,
                          timeout: float = 30.0) -> None:
    """After a forget, the lock-free replica the CLI context route reads lags the writer. Wait
    until a context call no longer shows `text` (a NON-agent, sessionless probe: it can emit
    nothing that a later assertion counts)."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        r = h.run_rmx(["context", ref], root=root)
        if text not in r.stdout:
            return
        time.sleep(1.0)
    raise AssertionError(f"fixture: {ref!r} still shows {text!r} after {timeout}s")


# ---- AC-11a ---------------------------------------------------------------------------------

def test_ac11a_memory_get_by_name_emits_one_used_and_only_for_the_agent_by_name_in_session(root):
    """AC-11a memory_get_by_name (CLI, both the verb path and -- by the same command -- the
    replica fall-through's emission site). Sequence, `used` delta per call:
      prompt_recall in S (its internal per-hit `memory_get` reads)      -> 0
      `memory get feedback_alpha_rule` with RMX_INVOCATION_SOURCE=hook -> 0
      `memory get <id>` by id (agent, S)                               -> 0
      `memory get feedback_alpha_rule` in session S2 (agent)            -> 0
      `memory get feedback_alpha_rule` in S (agent, CLAUDECODE=1)       -> 1
    The one event: evidence=memory_get_by_name, ref_query_id = the delivering prompt_recall's
    query_id, kind=memory, scope=project, in the PROJECT file (none in the global file)."""
    ids = _seed(root)
    g = _seed_global()
    S, S2 = _sid("S"), _sid("S2")
    cum = []          # cumulative used events of S and S2 after each call

    def _n():
        return len(_all_used(root, g, S)) + len(_all_used(root, g, S2))
    with h.SandboxDaemon(g, RMX_PARTITION="global") as gd, h.SandboxDaemon(root) as pd:
        rows = _prompt_recall_delivering(root, S, ALPHA, daemons=(gd, pd))
        assert ALPHA in [r.get("name") for r in rows], f"fixture: recall did not deliver: {rows}"
        cum.append(_n())
        _agent(root, ["memory", "get", ALPHA], S, RMX_INVOCATION_SOURCE="hook")
        cum.append(_n())
        _agent(root, ["memory", "get", str(ids[ALPHA])], S)
        cum.append(_n())
        _agent(root, ["memory", "get", ALPHA], S2)
        cum.append(_n())
        r = _agent(root, ["memory", "get", ALPHA], S)
        cum.append(_n())
    deltas = [cum[0]] + [b - a for a, b in zip(cum, cum[1:])]
    assert ALPHA_BODY in r.stdout, f"fixture: the agent's memory get failed: {r.stderr[-500:]}"
    assert deltas == [0, 0, 0, 0, 1], (
        "R12 memory_get_by_name: used deltas per call [recall, hook get, by-id get, S2 get, "
        f"agent get in S] = {deltas}; expected exactly one, on the agent's by-name get in S")
    (u,) = _used(root, S)
    assert _used(g, S) == [], "a project memory's use must not land in the GLOBAL file"
    assert u["evidence"] == "memory_get_by_name"
    assert (u["name"], u["kind"], u["scope"]) == (ALPHA, "memory", "project"), u
    (d,) = _delivered(root, S, ALPHA, "memory")[-1:]
    assert u["ref_query_id"] == d["query_id"], (u, d)
    assert u["partition"] == d["partition"], (u, d)
    assert u["invocation"] == "agent", u


def test_ac11a_mcp_rmx_memory_get_action_by_name_emits_used(root):
    """AC-11a, MCP leg: the `rmx_memory` `get` action (`verbs.memory`, verbs.py:1157) through
    the real stdio server, session S via the server's env (`RMX_SESSION`; no pointer exists, so
    the long-lived order falls to it). By id -> 0; by name -> 1, ref_query_id = the recall's."""
    ids = _seed(root)
    g = _seed_global()
    S = _sid("S")
    with h.SandboxDaemon(g, RMX_PARTITION="global") as gd, h.SandboxDaemon(root) as pd:
        _prompt_recall_delivering(root, S, ALPHA, daemons=(gd, pd))
        with h.McpServer(root, RMX_SESSION=S) as m:
            r1 = m.tool("rmx_memory", {"action": "get", "id": ids[ALPHA]})
            after_id = len(_all_used(root, g, S))
            r2 = m.tool("rmx_memory", {"action": "get", "name": ALPHA})
            after_name = len(_all_used(root, g, S))
    assert not r1["isError"] and not r2["isError"], (r1["text"][:300], r2["text"][:300])
    assert (after_id, after_name) == (0, 1), (
        f"R12 MCP memory get: used after by-id get={after_id}, after by-name get={after_name}; "
        "expected (0, 1)")
    (u,) = _used(root, S)
    assert u["evidence"] == "memory_get_by_name" and u["invocation"] == "mcp", u
    assert u["ref_query_id"] == _delivered(root, S, ALPHA, "memory")[-1]["query_id"]


# ---- AC-11b ---------------------------------------------------------------------------------

def test_ac11b_context_by_name_on_the_memory_anchor_emits_one_used(root):
    """AC-11b: `rmx context feedback_alpha_rule` whose anchor resolves to the memory (no concept
    or code of that name in the store) emits ONE `used`, evidence=context_by_name, kind=memory,
    pointing at the prompt_recall delivery. Also through the MCP `rmx_context` route
    (`verbs.context`) in a second session S3: one `used` there too."""
    _seed(root)
    g = _seed_global()
    S, S3 = _sid("S"), _sid("S3")
    with h.SandboxDaemon(g, RMX_PARTITION="global") as gd, h.SandboxDaemon(root) as pd:
        _prompt_recall_delivering(root, S, ALPHA, daemons=(gd, pd))
        r = _agent(root, ["context", ALPHA], S)
        _prompt_recall_delivering(root, S3, ALPHA, daemons=(gd, pd))
        with h.McpServer(root, RMX_SESSION=S3) as m:
            mr = m.tool("rmx_context", {"ref": ALPHA})
    assert f"anchor: {ALPHA}  [memory]" in r.stdout, f"fixture: anchor is not the memory: {r.stdout[:400]}"
    assert not mr["isError"], mr["text"][:300]
    got = (len(_all_used(root, g, S)), len(_all_used(root, g, S3)))
    assert got == (1, 1), (
        f"R12 context_by_name: used events (CLI in S, MCP in S3) = {got}; expected (1, 1)")
    for sess in (S, S3):
        (u,) = _used(root, sess)
        assert u["evidence"] == "context_by_name", u
        assert (u["name"], u["kind"], u["scope"]) == (ALPHA, "memory", "project"), u
        # Round 13 #s1: the context call's OWN delivery of the key is excluded by query_id, so
        # the target is the prompt_recall's delivery, the newest from another call.
        d = _ref_delivery(root, u)
        assert d["channel"] == "prompt_recall", d
        assert u["ref_query_id"] == d["query_id"], (u, d)


def test_ac11b_code_symbol_sharing_a_memory_name_is_a_code_use_not_a_memory_use(root):
    """AC-11b, the kind check: in S a prompt_recall delivers MEMORY feedback_alpha_rule and a
    scan_prompt delivers CODE symbol feedback_alpha_rule. The memory is then forgotten, so
    `rmx context feedback_alpha_rule` anchors on the code symbol and attaches NO memory body:
    exactly one `used` with kind=code, NONE with kind=memory (a matcher without the kind check
    also fires on the delivered memory key)."""
    _seed(root, code=[("alpha_rules", ALPHA)])
    g = _seed_global()
    S = _sid("S")
    with h.SandboxDaemon(g, RMX_PARTITION="global") as gd, h.SandboxDaemon(root) as pd:
        _prompt_recall_delivering(root, S, ALPHA, daemons=(gd, pd))
        out = _scan(root, S, f"fix alpha_rules in {ALPHA} now")
        # task 24.6 R10 (C7): the S row `#<rank> <id> [code] …`
        assert re.search(rf"^#\d+ {re.escape(ALPHA)} \[code\]", out, re.M), (
            f"fixture: scan-prompt did not deliver the code item: {out[:600]}")
        r = h.run_rmx(["memory", "forget", "--yes", ALPHA], root=root)
        assert r.returncode == 0, r.stderr[-400:]
        _wait_context_without(root, ALPHA, ALPHA_BODY, None)
        before = len(_all_used(root, g, S))
        c = _agent(root, ["context", ALPHA], S)
    assert f"anchor: {ALPHA}  [code]" in c.stdout and ALPHA_BODY not in c.stdout, c.stdout[:500]
    kinds = sorted(u["kind"] for u in _all_used(root, g, S))
    assert (before, kinds) == (0, ["code"]), (
        f"R12 context_by_name kind check: used before={before}, kinds after the code-anchored "
        f"context call={kinds}; expected (0, ['code'])")
    (u,) = _used(root, S)
    assert u["evidence"] == "context_by_name"
    d = _ref_delivery(root, u)                 # round 13 #s1: never the call's own delivery
    assert d["channel"] == "scan_prompt", d
    assert u["ref_query_id"] == d["query_id"], (u, d)


# ---- AC-11c ---------------------------------------------------------------------------------

def test_ac11c_focus_note_emits_one_used_per_distinct_name_global_to_global_file(root):
    """AC-11c: in S, prompt_recall delivers project memory feedback_alpha_rule and GLOBAL memory
    reference_beta_ref; scan_prompt delivers code item `run` (below the matchable length). The
    note `applied feedback_alpha_rule, then feedback_alpha_rule again; see
    [[reference_beta_ref#why]]` emits EXACTLY two `used` (one per distinct name, not per
    occurrence): feedback_alpha_rule in the PROJECT file, reference_beta_ref (via the wikilink)
    in the GLOBAL file with scope=global. A second note `see feedback_alpha_rules and run it`
    emits none (a longer token; `run` is too short to match)."""
    _seed(root, code=[("runner_loop", "run")])
    g = _seed_global()
    S = _sid("S")
    note1 = (f"applied {ALPHA}, then {ALPHA} again; see [[{BETA}#why]]")
    with h.SandboxDaemon(g, RMX_PARTITION="global") as gd, h.SandboxDaemon(root) as pd:
        rows = _prompt_recall_delivering(root, S, (ALPHA, BETA), daemons=(gd, pd))
        assert {ALPHA, BETA} <= {r.get("name") for r in rows}, f"fixture: recall rows {rows}"
        out = _scan(root, S, "check the runner_loop and run it")
        # task 24.6 R10 (C7): the S row `#<rank> run [code] …`
        assert re.search(r"^#\d+ run \[code\]", out, re.M), (
            f"fixture: scan-prompt did not deliver `run`: {out[:600]}")
        r1 = _agent(root, ["focus", "note", note1], S)
        n_after_1 = (len(_used(root, S)), len(_used(g, S)))
        r2 = _agent(root, ["focus", "note", f"see {ALPHA}s and run it"], S)
        n_after_2 = (len(_used(root, S)), len(_used(g, S)))
    assert r1.returncode == 0 and r2.returncode == 0, (r1.stderr[-300:], r2.stderr[-300:])
    assert (n_after_1, n_after_2) == ((1, 1), (1, 1)), (
        f"R12 focus_note: (project, global) used after note 1 = {n_after_1}, after note 2 = "
        f"{n_after_2}; expected ((1, 1), (1, 1))")
    (p,) = _used(root, S)
    (gl,) = _used(g, S)
    assert p["evidence"] == gl["evidence"] == "focus_note"
    assert (p["name"], p["kind"], p["scope"]) == (ALPHA, "memory", "project"), p
    assert (gl["name"], gl["kind"], gl["scope"]) == (BETA, "memory", "global"), gl
    assert gl["ref_query_id"] == _delivered(g, S, BETA, "memory")[-1]["query_id"]


# ---- AC-11d ---------------------------------------------------------------------------------

def _filler_events(n_bytes: int, *, root: Path, session: str) -> bytes:
    """Schema-shaped `delivered` events of OTHER sessions (AC-11d's own setup: '6 MB of other
    sessions' events appended after the delivery')."""
    base = {"v": 1, "ts": "2026-10-16T00:00:00.000Z", "turn": 0, "channel": "prompt_recall",
            "invocation": "hook", "kind": "memory", "scope": "project", "partition": "p",
            "cwd": str(root.parent), "root": str(root), "rank": 1, "stage": "delivered",
            "entity_id": 1, "arm": "fixed", "policy": "fixed-v0", "pad": "x" * 200}
    out = bytearray()
    i = 0
    while len(out) < n_bytes:
        ev = {**base, "session": f"{session}-other-{i % 97}", "query_id": uuid.uuid4().hex,
              "name": f"other_memory_{i}"}
        out += (json.dumps(ev) + "\n").encode()
        i += 1
    return bytes(out)


def test_ac11d_lookup_reads_at_most_4mb_and_counts_the_cap_hit(root):
    """AC-11d: with 6 MB of other sessions' events appended after S's delivery of
    feedback_alpha_rule, the agent's `memory get feedback_alpha_rule` in S emits NO `used` (the
    delivery lies beyond the 4 MB backward read) and `rmx telemetry --agent-usage` reports
    `used_lookup_cap_hits` >= 1 (format not fixed by the spec: matched as the name and a
    number on one line)."""
    _seed(root)
    g = _seed_global()
    S = _sid("S")
    with h.SandboxDaemon(g, RMX_PARTITION="global") as gd, h.SandboxDaemon(root) as pd:
        _prompt_recall_delivering(root, S, ALPHA, daemons=(gd, pd))
        with open(root / "recall-events.jsonl", "ab") as f:
            f.write(_filler_events(6 * 1024 * 1024, root=root, session=S))
        _agent(root, ["memory", "get", ALPHA], S)
        rep = h.run_rmx(["telemetry", "--agent-usage"], root=root)
    m = re.search(r"used_lookup_cap_hits\D{0,4}(\d+)", rep.stdout)
    assert m and int(m.group(1)) >= 1, (
        "R12 lookup bound: `rmx telemetry --agent-usage` must count the capped lookup "
        f"(used_lookup_cap_hits >= 1); stdout={rep.stdout[-600:]!r} stderr={rep.stderr[-400:]!r}")
    assert _all_used(root, g, S) == [], "a delivery beyond the 4 MB cap must not be matched"


def test_ac11d_delivered_in_session_is_bounded_backwards_read(root):
    """AC-11d, the lookup itself (in process; the delivery event is the lookup's INPUT, so it is
    written here): S's delivery followed by 1 MB of other sessions' events IS found; the same
    delivery followed by 6 MB is NOT (the backward read stops at 4 MB per file). An unbounded
    lookup finds it in both."""
    from refmatrix import telemetry
    assert hasattr(telemetry, "delivered_in_session"), (
        "R12: telemetry.delivered_in_session (the delivered-set lookup) is not built")
    g = h.global_root()
    S = _sid("S")
    qid = uuid.uuid4().hex
    delivery = {"v": 1, "ts": "2026-10-16T00:00:00.000Z", "session": S, "turn": 0,
                "query_id": qid, "channel": "prompt_recall", "invocation": "hook",
                "name": ALPHA, "entity_id": 7, "kind": "memory", "scope": "project",
                "partition": "p", "cwd": str(root.parent), "root": str(root), "rank": 1,
                "stage": "delivered", "offset_bytes": 0, "bytes": 10, "payload_bytes": 100}
    for pad_mb, found in ((1, True), (6, False)):
        p = root / "recall-events.jsonl"
        p.write_bytes((json.dumps(delivery) + "\n").encode()
                      + _filler_events(pad_mb * 1024 * 1024, root=root, session=S))
        got = telemetry.delivered_in_session(S, root=root, global_root=g)
        assert ((ALPHA, "memory", "project") in got) is found, (
            f"R12 lookup with {pad_mb} MB after the delivery: found="
            f"{(ALPHA, 'memory', 'project') in got}, expected {found}")
        if found:
            assert got[(ALPHA, "memory", "project")]["query_id"] == qid


# ---- AC-11e ---------------------------------------------------------------------------------

def test_ac11e_concept_anchor_with_attached_memory_body(root):
    """AC-11e: memory feedback_gamma_rule in partition `intuition` AND a same-named concept in
    the PROJECT partition (the bridge's shape). `rmx context feedback_gamma_rule` anchors on the
    concept and attaches the memory body; its events are one `delivered` kind=concept (project
    partition) and one `delivered` kind=memory (partition intuition, body span set).
    After a prompt_recall delivered that memory in S, the agent's same context call emits
    exactly one `used`, kind=memory, evidence=context_by_name. With the memory deleted (concept
    only, no body), the call emits no kind=memory `used`.

    The recall hook runs with RMX_PARTITION=intuition so its dense leg reads the partition the
    memory lives in (the generated command reads the project partition by default)."""
    _seed(root, alpha_memory=False, memories_in_intuition=[(GAMMA, GAMMA_BODY)],
          concepts=[GAMMA])
    g = _seed_global()
    from refmatrix.discovery import store_name
    project_partition = store_name(root)
    S0, S = _sid("S0"), _sid("S")
    with h.SandboxDaemon(g, RMX_PARTITION="global") as gd, h.SandboxDaemon(root) as pd:
        c0 = _agent(root, ["context", GAMMA], S0)
        rows = _prompt_recall_delivering(root, S, GAMMA, prompt="the gamma rule",
                                         daemons=(gd, pd), RMX_PARTITION="intuition")
        assert GAMMA in [r.get("name") for r in rows], f"fixture: recall rows {rows}"
        c1 = _agent(root, ["context", GAMMA], S)
        used_after_c1 = [u["kind"] for u in _all_used(root, g, S)]
        r = h.run_rmx(["memory", "forget", "--yes", GAMMA], root=root, RMX_PARTITION="intuition")
        assert r.returncode == 0, r.stderr[-400:]
        _wait_context_without(root, GAMMA, GAMMA_BODY, None)
        c2 = _agent(root, ["context", GAMMA], S)
        used_after_c2 = [u["kind"] for u in _all_used(root, g, S)]
    assert f"anchor: {GAMMA}  [concept]" in c0.stdout and GAMMA_BODY in c0.stdout, c0.stdout[:400]
    ctx_delivered = [e for e in h.events(root)
                     if e.get("session") == S0 and e.get("channel") == "context"
                     and e.get("stage") == "delivered" and e.get("name") == GAMMA]
    kinds = sorted((e["kind"], e["partition"]) for e in ctx_delivered)
    assert kinds == sorted([("concept", project_partition), ("memory", "intuition")]), (
        f"R11 context delivers the concept anchor AND the attached body: got {kinds}")
    (mem,) = [e for e in ctx_delivered if e["kind"] == "memory"]
    assert mem["body_offset_bytes"] is not None and mem["body_bytes"], mem
    assert GAMMA_BODY not in c2.stdout, "fixture: the body is still attached after the forget"
    # AC-11e: c1 emits exactly one `used`, kind=memory (the concept was not delivered in S
    # before c1, and c1's own delivery is excluded). The concept-only c2 emits NO kind=memory
    # `used`; round 13 #s1 lets it use the CONCEPT key c1 delivered (an earlier context call is
    # evidence), which AC-11e does not forbid -- so c2 adds at most that one concept use.
    assert used_after_c1 == ["memory"], (
        f"R12 context_by_name on an attached body: used kinds after the context call="
        f"{used_after_c1}; expected ['memory']")
    added = used_after_c2[len(used_after_c1):]
    assert used_after_c2[:len(used_after_c1)] == used_after_c1 and "memory" not in added, (
        f"AC-11e: the concept-only call emitted a kind=memory `used`: {used_after_c2}")
    assert added == ["concept"], (
        f"AC-11e / round 13 #s1 (r2 #m2): the concept-only call must use the concept key c1 "
        f"delivered (an earlier context call is evidence); added={added}")
    (u,) = [x for x in _used(root, S) if x["kind"] == "memory"]
    assert u["evidence"] == "context_by_name" and u["partition"] == "intuition", u
    for x in _used(root, S):
        d = _ref_delivery(root, x)
        assert x["ref_query_id"] == d["query_id"], (x, d)


# ---- AC-11f ---------------------------------------------------------------------------------

def test_ac11f_focus_note_sentence_final_name_and_one_used_per_key(root):
    """AC-11f: in S with feedback_alpha_rule delivered as a MEMORY (prompt_recall):
      note `applied feedback_alpha_rule.` -> none (`.` is a token character; under-count stated);
    then with a CODE symbol feedback_alpha_rule ALSO delivered by scan_prompt:
      note `applied feedback_alpha_rule now` -> two `used`, one per key (memory, code)."""
    _seed(root, code=[("alpha_rules", ALPHA)])
    g = _seed_global()
    S = _sid("S")
    with h.SandboxDaemon(g, RMX_PARTITION="global") as gd, h.SandboxDaemon(root) as pd:
        _prompt_recall_delivering(root, S, ALPHA, daemons=(gd, pd))
        assert _delivered(root, S, ALPHA, "memory"), (
            "setup: the recall returned the memory but logged no delivered kind=memory event")
        _agent(root, ["focus", "note", f"applied {ALPHA}."], S)
        after_final = len(_all_used(root, g, S))
        out = _scan(root, S, f"fix alpha_rules in {ALPHA} now")
        # task 24.6 R10 (C7): the S row `#<rank> <id> [code] …`
        assert re.search(rf"^#\d+ {re.escape(ALPHA)} \[code\]", out, re.M), (
            f"fixture: scan-prompt did not deliver the code item: {out[:600]}")
        _agent(root, ["focus", "note", f"applied {ALPHA} now"], S)
        kinds = sorted(u["kind"] for u in _all_used(root, g, S))
    assert (after_final, kinds) == (0, ["code", "memory"]), (
        f"R12 focus_note edges: used after the sentence-final note={after_final}, kinds after "
        f"the plain note={kinds}; expected (0, ['code', 'memory'])")
    for u in _used(root, S):
        d = _delivered(root, S, ALPHA, u["kind"])[-1]
        assert u["ref_query_id"] == d["query_id"], (u, d)


# ---- R12 "Whose session" ----------------------------------------------------------------------

def test_r12_no_resolved_session_emits_no_used(root):
    """R12 'Whose session': an agent call that resolves NO session (no RMX_SESSION, no envelope,
    no pointer for its owner) emits no `used` -- the newest ring is never used; the same call
    with S resolved emits one. Deltas [0, 1]."""
    _seed(root)
    g = _seed_global()
    S = _sid("S")
    with h.SandboxDaemon(g, RMX_PARTITION="global") as gd, h.SandboxDaemon(root) as pd:
        _prompt_recall_delivering(root, S, ALPHA, daemons=(gd, pd))
        from refmatrix import stm
        stm.Stm(root, S).record("input", "make S the newest ring on disk")
        _agent(root, ["memory", "get", ALPHA], None)
        unresolved = len([e for e in h.events(root) if e.get("stage") == "used"])
        _agent(root, ["memory", "get", ALPHA], S)
        resolved = len(_all_used(root, g, S))
    assert (unresolved, resolved) == (0, 1), (
        f"R12 whose session: used with no resolved session={unresolved}, with S={resolved}; "
        "expected (0, 1)")


# ---- round 13 #s1: context_by_name sees an EARLIER context call; one write per call ----------

def test_r12_context_by_name_matches_a_key_an_earlier_context_call_delivered(root):
    """Round 13 #s1 (R12 `context_by_name`): only the CURRENT call's own `query_id` is left out
    of the delivered-set lookup. `rmx context feedback_alpha_rule` twice in S (agent): the
    first call has nothing earlier -> 0 `used`; the second matches the key the FIRST context
    call delivered -> exactly 1 `used`, `query_id` = the second call's, `ref_query_id` = the
    first call's. Every event of the second call is written once and in ONE writer call (R11:
    one `ts` per `emit_recall_events` call). RED at HEAD: `context_used_keys` drops every
    `context`-channel delivery, so the deltas are (0, 0)."""
    _seed(root)
    S = _sid("S")
    with h.SandboxDaemon(root):
        r1 = _agent(root, ["context", ALPHA], S)
        n1 = len(_used(root, S))
        r2 = _agent(root, ["context", ALPHA], S)
        n2 = len(_used(root, S))
    for r in (r1, r2):
        assert f"anchor: {ALPHA}  [memory]" in r.stdout, (
            f"fixture: anchor is not the memory: {r.stdout[:400]} {r.stderr[-400:]}")
    qids = [q.get("query_id") for q in h.query_rows(root)
            if q.get("kind") == "context" and q.get("session") == S]
    assert len(qids) == 2 and None not in qids, qids
    q1, q2 = qids
    assert (n1, n2) == (0, 1), (
        f"R12 context_by_name (round 13 #s1): used after the 1st / 2nd context call in S = "
        f"{(n1, n2)}; expected (0, 1) -- an earlier context delivery is evidence")
    (u,) = _used(root, S)
    assert u["evidence"] == "context_by_name", u
    assert (u["name"], u["kind"], u["scope"]) == (ALPHA, "memory", "project"), u
    assert (u["query_id"], u["ref_query_id"]) == (q2, q1), (u, q1, q2)
    evs2 = [e for e in h.events(root) if e.get("query_id") == q2]
    keys = [(e.get("stage"), e.get("name"), e.get("kind"), e.get("entity_id"),
             e.get("offset_bytes")) for e in evs2]
    assert len(keys) == len(set(keys)), f"R11: an event of one call written twice: {keys}"
    assert len({e.get("ts") for e in evs2}) == 1, (
        f"R11: one context call's events came from more than one writer call: "
        f"{sorted({e.get('ts') for e in evs2})}")


@pytest.mark.parametrize("earlier", ["prompt_recall", "context"])
def test_r11_one_context_call_hands_all_its_events_to_the_writer_once(root, monkeypatch,
                                                                      earlier):
    """Round 13 #s1 (R11 "EXACTLY ONCE per call"): `telemetry.emit_context_call` -- the context
    channel's one emission, shared by all four routes -- hands its `retrieved`, `delivered` AND
    `context_by_name` `used` events to `emit_recall_events` in ONE call. The key was delivered
    earlier in S by a `prompt_recall` or by an earlier `context` call (another query_id); both
    are evidence. `emit_recall_events` is wrapped by a pass-through spy (registered), so the
    real writer still writes. RED at HEAD: prompt_recall -> two writer calls (delivered, then
    used); context -> no `used` at all."""
    from refmatrix import telemetry
    S = _sid("S")
    item = {"name": ALPHA, "entity_id": 7, "catalog_kind": "memory", "mtype": "feedback",
            "scope": "project", "partition": "intuition", "rank": 1}
    prior = f"[{ALPHA}]\n".encode()
    telemetry.emit_call(root, channel=earlier, invocation="hook" if earlier != "context"
                        else "agent", session=S, query_id="a" * 32, retrieved=[item],
                        delivered=[{**item, "offset_bytes": 1, "bytes": len(ALPHA)}],
                        payload=prior, block_id=telemetry.RECALL_BLOCK_IDS.get(earlier))
    calls: list[list[dict]] = []
    real = telemetry.emit_recall_events

    def spy(events, **kw):
        calls.append(list(events))
        return real(events, **kw)
    monkeypatch.setattr(telemetry, "emit_recall_events", spy)
    payload = f"anchor: {ALPHA}  [memory]\n".encode()
    off = payload.index(ALPHA.encode())
    telemetry.emit_context_call(root, ref=ALPHA,
                                items=[{**item, "offset_bytes": off, "bytes": len(ALPHA)}],
                                payload=payload, query_id="b" * 32, session=S,
                                invocation="agent")
    stages = [sorted(e.get("stage") for e in c) for c in calls]
    assert stages == [["delivered", "retrieved", "used"]], (
        f"R11 (round 13 #s1): one context call = ONE writer call carrying retrieved, delivered "
        f"and used; writer calls were {stages}")
    (u,) = [e for e in calls[0] if e.get("stage") == "used"]
    assert (u["query_id"], u["ref_query_id"]) == ("b" * 32, "a" * 32), u


# ---- folded from test_task21_1_recall_skip.py: Task 21.1 AC-2b: a recall the hook SKIPS is still a `query.log` row (round-8 #nm-5, as 

SESSION_task21_1_recall_skip = "sess-ac2b-0001"
PROMPT = "which parser handles the widget tokens"
h.mark_token(SESSION_task21_1_recall_skip, PROMPT)                                  # live-log guard (bug-134)


@pytest.fixture
def root_task21_1_recall_skip():
    return Path(os.environ["REFMATRIX_ROOT"])


def _envelope_task21_1_recall_skip() -> dict:
    return {"session_id": SESSION_task21_1_recall_skip, "prompt": PROMPT, "hook_event_name": "UserPromptSubmit",
            "cwd": "", "transcript_path": ""}


def _recall_cmd(root: Path) -> str:
    return h.generated_cmd(root, "UserPromptSubmit", "memory recall --stdin-json")


def _recall_rows(root: Path) -> list[dict]:
    return [r for r in h.query_rows(root) if r.get("kind") == "recall"]


def _stdout_is_empty(out: str) -> bool:
    """Task 25.1 (2026-11-13 contract update): the generated recall hook is `--pack` (R7), and a
    degraded `--pack` hook "prints NOTHING to stdout" (R5 d8) -- the hook injects no context.
    HEAD's `--json` hook printed `[]`; the intent (a skip injects no rows and no prose) holds,
    and is now stricter: zero bytes, not an empty list."""
    return out == ""


def _bootstrap_window(root: Path) -> None:
    """Put the sandbox store in the state whose hook traffic the spec records for HEAD
    ([ping, partition_list, ping, memory_recall], AC-2b / round-11 #s11-1): a rotated store
    (`active` = A, `catalog.A.duckdb`) whose lock-free reader slot does not exist yet. A fresh
    `Store.init()` store reads its own `catalog.duckdb` as the "replica", so the legacy-partition
    probe never asks the daemon and the traffic is only [ping, memory_recall] (measured at
    HEAD d4bf001); without a reader slot the probe asks the daemon (`ping`, `partition_list`,
    `_legacy_memory_partition_exists` path 2) and the replica recall leg falls through to
    `require_daemon` (`ping`) and the `memory_recall` op."""
    (root / "catalog.duckdb").rename(root / "catalog.A.duckdb")
    wal = root / "catalog.duckdb.wal"
    if wal.exists():
        wal.rename(root / "catalog.A.duckdb.wal")
    (root / "active").write_text("A")
    for name in ("catalog.read.duckdb", "read_only.duckdb", "catalog.B.duckdb"):
        assert not (root / name).exists(), name


class _SilentListener:
    """A plain AF_UNIX listener at the daemon socket path that accepts and NEVER replies (the
    spec's busy-leg peer; same shape as the registry's `_SilentDaemon`)."""

    def __init__(self, root: Path):
        from refmatrix import daemon as daemon_mod
        self.path = daemon_mod.socket_path(root)
        if self.path.exists():
            self.path.unlink()
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.bind(str(self.path))
        self.sock.listen(16)
        self.conns: list = []
        self._stop = False
        self.t = threading.Thread(target=self._serve, daemon=True)
        self.t.start()

    def _serve(self):
        while not self._stop:
            try:
                c, _ = self.sock.accept()
            except OSError:
                return
            self.conns.append(c)         # held open, never answered

    def stop(self):
        self._stop = True
        for c in self.conns:
            try:
                c.close()
            except OSError:
                pass
        try:
            self.sock.close()
        except OSError:
            pass
        try:
            self.path.unlink()
        except FileNotFoundError:
            pass


@pytest.fixture
def busy_daemon(root_task21_1_recall_skip):
    """Busy precondition (round-10 #s10-2): the pid file names a LIVE helper whose argv carries
    "rmx", and the socket path is held by a peer that never answers."""
    from refmatrix import daemon as daemon_mod
    helper = h.spawn_rmx_named_helper()
    daemon_mod.pid_path(root_task21_1_recall_skip).write_text(str(helper.pid))
    peer = _SilentListener(root_task21_1_recall_skip)
    try:
        yield helper
    finally:
        peer.stop()
        helper.kill()
        helper.wait(timeout=30)
        try:
            daemon_mod.pid_path(root_task21_1_recall_skip).unlink()
        except FileNotFoundError:
            pass


# ---- busy leg: skipped_budget -----------------------------------------------------------------

def test_ac2b_busy_daemon_skip_writes_one_skipped_budget_recall_row(root_task21_1_recall_skip, busy_daemon):
    """AC-2b busy leg: `require_daemon`'s VerbBusyError under `budgeted=True` is
    `skipped_budget`. The generated per-prompt recall command exits 0 with an empty stdout
    (`--pack`, 25.1 d8), and the store's query.log gains exactly ONE kind=recall row with
    outcome=skipped_budget, budget_s = the generated `--timeout` and the envelope's session; recall-events.jsonl gains
    no event."""
    from refmatrix import discovery
    assert discovery.daemon_status(root_task21_1_recall_skip, retries=0)["busy"] is True, (
        "busy precondition: the leg must reach require_daemon's busy classification")
    before_rows = len(_recall_rows(root_task21_1_recall_skip))
    before_events = h.line_count(root_task21_1_recall_skip / "recall-events.jsonl")

    r = h.run_hook(_recall_cmd(root_task21_1_recall_skip), root=root_task21_1_recall_skip, envelope=_envelope_task21_1_recall_skip(), timeout=120)

    rows = _recall_rows(root_task21_1_recall_skip)[before_rows:]
    assert len(rows) == 1, (
        f"R3/R4: a skipped recall must still write exactly one kind=recall query.log row; "
        f"got {len(rows)}: {rows}\nstderr={r.stderr[-800:]}")
    row = rows[0]
    assert row["outcome"] == "skipped_budget", row
    assert row["budget_s"] == PROMPT_RECALL_TIMEOUT_S, row   # 10 since L554 (bug-626)
    assert row["session"] == SESSION_task21_1_recall_skip, row
    assert row.get("query_id"), row
    assert h.line_count(root_task21_1_recall_skip / "recall-events.jsonl") == before_events, (
        "a skipped call writes NO recall events")
    assert r.returncode == 0, r.stderr
    assert _stdout_is_empty(r.stdout), r.stdout


# ---- ok leg: a live sandbox daemon ------------------------------------------------------------

def _seed_memories(root: Path) -> None:
    from refmatrix.store import Store
    s = Store(root)
    try:
        for i in range(3):
            s.add_memory(name=f"feedback_widget_{i}",
                         content=f"the widget parser handles token family {i}",
                         mtype="feedback")
    finally:
        s.close()


def test_ac2b_live_daemon_recall_writes_one_ok_recall_row(root_task21_1_recall_skip):
    """AC-2b, "the same run against a live sandbox daemon logs outcome=ok": the same generated
    command, served by a real `rmx daemon` on the sandbox root, writes exactly one kind=recall
    row with outcome=ok (`ok`: an answer was rendered, however many items), budget_s = the
    generated `--timeout` (`hooks.PROMPT_RECALL_TIMEOUT_S`, 10 s since L554) and the envelope's
    session.

    bug-228 (T0.3 + 29.4c, 2026-11-15; ruling L157 (1)): at load 3 this failed `skipped_budget`
    with latency 5,018 ms because the embedder's cold load (5.6-9.1 s from daemon start) spent
    the 5 s budget before the recall op ran. The hook now runs after the daemon's startup
    warm-up has finished for both models (bug-184's readiness signal, `wait_models_warm`), so
    the side of the budget the run falls on is no longer decided by the cold load. Whether a
    live recall meets its 5 s budget under load is a product question, recorded in its own
    registry row, not asserted here."""
    _seed_memories(root_task21_1_recall_skip)
    before = len(_recall_rows(root_task21_1_recall_skip))
    with h.SandboxDaemon(root_task21_1_recall_skip) as d:
        d.wait_models_warm()
        r = h.run_hook(_recall_cmd(root_task21_1_recall_skip), root=root_task21_1_recall_skip, envelope=_envelope_task21_1_recall_skip(), timeout=240)
    rows = _recall_rows(root_task21_1_recall_skip)[before:]
    assert len(rows) == 1, (
        f"R3: one kind=recall row per recall call; got {len(rows)}: {rows}\n"
        f"stderr={r.stderr[-800:]}")
    assert rows[0]["outcome"] == "ok", rows[0]
    assert rows[0]["budget_s"] == PROMPT_RECALL_TIMEOUT_S, rows[0]   # 10 since L554 (bug-626)
    assert rows[0]["session"] == SESSION_task21_1_recall_skip, rows[0]
    assert r.returncode == 0, r.stderr


# ---- non-budget leg: a refused connect is `error`, not `skipped_budget` ----------------------

def test_ac2b_non_budget_refused_connect_is_error(root_task21_1_recall_skip):
    """AC-2b non-budget leg (round-9 #m9-5, round-10 #s10-2, round-11 #s11-1, round-12
    #m12-1). The dispatcher answers `ping` and `partition_list`; on the SECOND `ping` it reads
    the request, closes its LISTENING socket (the socket file stays), and only then replies
    `{"ok": true}` on the accepted connection, so the `memory_recall` connect raises
    ConnectionRefusedError (an OSError: `error` under R4, never `skipped_budget`).
    Asserts: ops == [ping, partition_list, ping]; exactly one kind=recall row, outcome=error,
    `error` starting "ConnectionRefusedError"; no recall event; exit 0 and an empty stdout
    (`--pack`, 25.1 d8)."""

    def on_op(op, n, conn, server):
        if op == "ping" and n == 2:
            server.close_listener()                     # close BEFORE replying
            conn.sendall(b'{"ok": true}\n')
            conn.close()
            return True
        return False

    _bootstrap_window(root_task21_1_recall_skip)
    before_rows = len(_recall_rows(root_task21_1_recall_skip))
    before_events = h.line_count(root_task21_1_recall_skip / "recall-events.jsonl")
    with h.OpDispatcher(root_task21_1_recall_skip, on_op=on_op) as peer:
        r = h.run_hook(_recall_cmd(root_task21_1_recall_skip), root=root_task21_1_recall_skip, envelope=_envelope_task21_1_recall_skip(), timeout=120)
        ops = list(peer.ops)

    assert ops == ["ping", "partition_list", "ping"], (
        f"op sequence drifted (round-11 #s11-1): the leg must reach the recall op's connect; "
        f"got {ops}\nstderr={r.stderr[-800:]}")
    rows = _recall_rows(root_task21_1_recall_skip)[before_rows:]
    assert len(rows) == 1, (
        f"R3/R4: a degraded recall still writes exactly one kind=recall row; got {len(rows)}: "
        f"{rows}\nstderr={r.stderr[-800:]}")
    assert rows[0]["outcome"] == "error", rows[0]
    assert str(rows[0].get("error") or "").startswith("ConnectionRefusedError"), rows[0]
    assert h.line_count(root_task21_1_recall_skip / "recall-events.jsonl") == before_events
    assert r.returncode == 0, r.stderr
    assert _stdout_is_empty(r.stdout), r.stdout


# ---- mid-answer leg: a peer that closes mid-answer is `error`, never a traceback -------------

def test_ac2b_mid_answer_close_is_error_not_traceback(root_task21_1_recall_skip):
    """AC-2b mid-answer leg (round-10 #s10-2, round-11 #s11-1). On `memory_recall` the
    dispatcher reads the full request line, then closes without replying, so the client's recv
    sees EOF and `json.loads(b"")` raises JSONDecodeError -- outside HEAD's degrade tuple, so
    the hook dies with a traceback today. Asserts: ops == [ping, partition_list, ping,
    memory_recall]; one kind=recall row, outcome=error, `error` starting "JSONDecodeError";
    exit 0, an empty stdout (`--pack`, 25.1 d8), and no traceback on stderr."""

    def on_op(op, n, conn, server):
        if op == "memory_recall":
            conn.close()                                 # request already read; no reply
            return True
        return False

    _bootstrap_window(root_task21_1_recall_skip)
    before_rows = len(_recall_rows(root_task21_1_recall_skip))
    before_events = h.line_count(root_task21_1_recall_skip / "recall-events.jsonl")
    with h.OpDispatcher(root_task21_1_recall_skip, on_op=on_op) as peer:
        r = h.run_hook(_recall_cmd(root_task21_1_recall_skip), root=root_task21_1_recall_skip, envelope=_envelope_task21_1_recall_skip(), timeout=120)
        ops = list(peer.ops)

    assert ops == ["ping", "partition_list", "ping", "memory_recall"], (
        f"op sequence drifted (round-11 #s11-1); got {ops}\nstderr={r.stderr[-800:]}")
    rows = _recall_rows(root_task21_1_recall_skip)[before_rows:]
    assert len(rows) == 1, (
        f"R3/R4: a mid-answer close still writes exactly one kind=recall row; got "
        f"{len(rows)}: {rows}\nstderr={r.stderr[-800:]}")
    assert rows[0]["outcome"] == "error", rows[0]
    assert str(rows[0].get("error") or "").startswith("JSONDecodeError"), rows[0]
    assert h.line_count(root_task21_1_recall_skip / "recall-events.jsonl") == before_events
    assert "Traceback" not in r.stderr, r.stderr[-1500:]
    assert r.returncode == 0, r.stderr
    assert _stdout_is_empty(r.stdout), r.stdout


# ---- report legs ------------------------------------------------------------------------------

def _row(**kw) -> dict:
    """A `kind=recall` row as the GREEN writer writes it for the per-prompt hook recall. It
    carries R11's channel flags (`session_start` / `stdin_json` / `recent`): round 13 #b1 --
    every recall row carries them, and a row without them is a writer defect the report
    counts, never classifies. A key set to None is removed (the flagless defect row)."""
    base = {"ts": "2026-10-16T10:00:00", "kind": "recall", "body": PROMPT,
            "source": "memory-recall", "invocation": "hook", "cardinality": None,
            "latency_ms": 10, "outcome": "ok", "error": None, "session": SESSION_task21_1_recall_skip,
            "query_id": "0" * 32, "cwd": None, "root": None, "budget_s": 5,
            "session_start": False, "stdin_json": True, "recent": False}
    base.update(kw)
    return {k: v for k, v in base.items() if v is not None or k not in _FLAGS}


_FLAGS = ("session_start", "stdin_json", "recent")


def _write_query_log(root: Path, rows: list[dict]) -> None:
    proj = str(root.parent)
    with (root / "query.log").open("a") as f:
        for r in rows:
            r = dict(r)
            r["cwd"] = r["cwd"] or proj
            r["root"] = r["root"] or str(root)
            f.write(json.dumps(r) + "\n")


def _agent_usage(root: Path, *args) -> "h.subprocess.CompletedProcess":
    return h.run_rmx(["telemetry", "--agent-usage", *args], root=root, timeout=120)


def test_ac2b_report_counts_prompt_recall_outcomes(root_task21_1_recall_skip):
    """AC-2b report leg: `rmx telemetry --agent-usage` over one ok and one skipped_budget
    per-prompt recall row prints `prompt_recall: ok=1 skipped_budget=1 error=0` (R7: per recall
    channel, recomputed from the row by `recall_channel`, the count of each outcome). The rows
    are the shape AC-2b's two hook legs write at GREEN (a `--stdin-json` recall under
    `invocation=hook`, `budget_s=5`); they are written directly so this leg isolates the
    report from the writer. The row's `body`/`source` do not decide the channel -- the spec
    recomputes it from the row's flags, which the fixture carries (round 13 #b1)."""
    _write_query_log(root_task21_1_recall_skip, [
        _row(outcome="ok", query_id="a" * 32),
        _row(outcome="skipped_budget", query_id="b" * 32),
    ])
    r = _agent_usage(root_task21_1_recall_skip)
    assert "prompt_recall: ok=1 skipped_budget=1 error=0" in r.stdout, (
        f"R7: per-channel outcome counts missing.\nrc={r.returncode}\nstdout={r.stdout[-1500:]}"
        f"\nstderr={r.stderr[-1500:]}")
    assert r.returncode == 0, r.stderr


def test_ac2b_report_daemon_down_prints_expired_reads_unavailable(root_task21_1_recall_skip):
    """AC-2b report leg: with no daemon and no listener, `--agent-usage` prints
    `expired_reads: unavailable (daemon down)` -- never `expired_reads: 0` (R7, the
    `_op_stats` `expired_reads` key; mutation: a down daemon printed as 0)."""
    from refmatrix import daemon as daemon_mod
    assert not daemon_mod.socket_path(root_task21_1_recall_skip).exists()
    _write_query_log(root_task21_1_recall_skip, [_row(outcome="ok")])
    r = _agent_usage(root_task21_1_recall_skip)
    assert "expired_reads: unavailable (daemon down)" in r.stdout, (
        f"rc={r.returncode}\nstdout={r.stdout[-1500:]}\nstderr={r.stderr[-1500:]}")
    assert not re.search(r"expired_reads:\s*0\b", r.stdout), r.stdout
    assert r.returncode == 0, r.stderr


def test_ac2b_report_counts_outcome_invalid_rows(root_task21_1_recall_skip):
    """AC-2b validation leg, report half: a row written by a `log_query` handle given
    `t.outcome = "timeout"` (rewritten by the GREEN writer to outcome=error,
    error="outcome-invalid: timeout") makes `--agent-usage` print `outcome-invalid=1`.

    The row is produced through the real writer when it supports a set `t.outcome`; at HEAD
    the writer ignores it, so the row the GREEN writer would write is appended instead (the
    in-process writer half is the validation unit leg, owned by another file)."""
    from refmatrix import telemetry
    with telemetry.log_query(None, kind="recall", body=PROMPT, source="memory-recall",
                             root=root_task21_1_recall_skip) as t:
        t.outcome = "timeout"
    rows = [r for r in h.query_rows(root_task21_1_recall_skip) if r.get("kind") == "recall"]
    if not rows or rows[-1].get("error") != "outcome-invalid: timeout":
        _write_query_log(root_task21_1_recall_skip, [_row(outcome="error", error="outcome-invalid: timeout",
                                     query_id="c" * 32)])
    r = _agent_usage(root_task21_1_recall_skip)
    assert "outcome-invalid=1" in r.stdout, (
        f"R4: an outcome outside CALL_OUTCOMES is counted by the report.\nrc={r.returncode}\n"
        f"stdout={r.stdout[-1500:]}\nstderr={r.stderr[-1500:]}")
    assert r.returncode == 0, r.stderr


def test_ac2b_report_counts_a_flagless_recall_row_as_a_writer_defect(root_task21_1_recall_skip):
    """Round 13 #b1 (R7/R11): a `kind=recall` row WITHOUT `session_start` / `stdin_json` /
    `recent` is a writer defect -- COUNTED on the report (an `unflagged=<n>` count) and put
    in NO recall channel, never guessed from `invocation` / `body`. One flagged per-prompt
    row (ok) and one flagless query-less hook row (skipped_budget, the shape the r1 heuristic
    misread as `precompact`): the channel lines show exactly the flagged row, and the defect
    count is 1. RED at HEAD: `_recall_flags_of` guesses (the flagless row prints a
    `precompact:` outcome line) and nothing counts it."""
    flagless = _row(outcome="skipped_budget", query_id="d" * 32, body="",
                    session_start=None, stdin_json=None, recent=None)
    assert not any(k in flagless for k in _FLAGS), flagless
    _write_query_log(root_task21_1_recall_skip, [_row(outcome="ok", query_id="e" * 32), flagless])
    r = _agent_usage(root_task21_1_recall_skip)
    out = r.stdout
    assert r.returncode == 0, r.stderr
    counts = re.findall(r"unflagged=(\d+)", out)
    assert counts == ["1"], (
        f"#b1: the flagless recall row is not counted as a writer defect (unflagged=<n>): "
        f"{counts}\nstdout={out[-1500:]}")
    assert "prompt_recall: ok=1 skipped_budget=0 error=0" in out, out[-1500:]
    chan_lines = [ln.strip() for ln in out.splitlines()
                  if re.match(r"^\s*(session_start|precompact|recall|prompt_recall)\s*:", ln)]
    assert chan_lines == ["prompt_recall: ok=1 skipped_budget=0 error=0"], (
        f"#b1: a flagless row was classified into a channel: {chan_lines}")


# ---- folded from test_task21_1_mcp_route.py: Task 21.1 AC-1: the MCP `rmx_context` route writes exactly one caller-side `query.log` row 

@pytest.fixture
def live_guard():
    snap = h.live_snapshot()
    yield
    h.assert_live_logs_unchanged(snap)


@pytest.fixture
def root_task21_1_mcp_route(monkeypatch, live_guard) -> Path:
    for k in h.CLAUDE_ENV:
        monkeypatch.delenv(k, raising=False)
    ptr = h.global_root() / "by-pid" / f"{os.getpid()}.json"   # D3: user-level, per pid
    ptr.unlink(missing_ok=True)
    yield Path(os.environ["REFMATRIX_ROOT"])
    ptr.unlink(missing_ok=True)


def _session_start_cmd(root: Path) -> str:
    """The generated SessionStart pointer writer (D4). When the generator lacks it (HEAD) the
    literal command the spec names is used, so this leg's recorded failure is the row, not
    the generator lookup (the generator leg is AC-1b's own test)."""
    hits = [c for ev, _m, c in h.hook_entries(root, "SessionStart")
            if "focus hook --event session-start" in c]
    if hits:
        return hits[0]
    from refmatrix.hooks import HOOK_ENV
    return HOOK_ENV + "rmx focus hook --event session-start"


def test_ac1_mcp_context_writes_one_context_mcp_row_with_the_pointer_session(root_task21_1_mcp_route):
    """AC-1: one MCP `rmx_context` call through the real stdio server produces exactly one
    `query.log` row: invocation=mcp, kind=context, source=context-mcp, a non-null query_id,
    and session == the session of the pid pointer written for the server's parent (this test
    process) by the GENERATED SessionStart command."""
    sess = "sess-ac1-pointer"
    hook = h.run_hook(_session_start_cmd(root_task21_1_mcp_route), root=root_task21_1_mcp_route,
                      envelope={"session_id": sess, "source": "startup",
                                "hook_event_name": "SessionStart"},
                      CLAUDE_PID=os.getpid())
    with h.SandboxDaemon(root_task21_1_mcp_route):
        before = len(h.query_rows(root_task21_1_mcp_route))
        with h.McpServer(root_task21_1_mcp_route) as srv:
            r = srv.tool("rmx_context", {"ref": "anything_at_all"})
        rows = h.query_rows(root_task21_1_mcp_route)[before:]
    mcp_rows = [x for x in rows if x.get("source") == "context-mcp"]
    assert len(mcp_rows) == 1, (
        f"AC-1/R3: expected exactly one source=context-mcp row; new rows: {rows}; "
        f"tool answer: {r['text'][:300]}")
    row = mcp_rows[0]
    assert row["kind"] == "context", row
    assert row["invocation"] == "mcp", f"R1: the server must set RMX_INVOCATION_SOURCE=mcp: {row}"
    assert row.get("query_id"), f"R4: query_id missing: {row}"
    assert len(rows) == 1, f"R3: exactly one row per call (none from the daemon op): {rows}"
    # The pointer observable (D3/D4): written by the generated hook under the global by-pid/.
    ptr = h.global_root() / "by-pid" / f"{os.getpid()}.json"
    assert ptr.is_file(), (f"D3/D4: the SessionStart writer left no pointer at {ptr}; "
                           f"hook rc={hook.returncode} stderr={hook.stderr[-400:]}")
    assert json.loads(ptr.read_text())["session"] == sess
    assert row.get("session") == sess, f"R4/R9: row session must be the pointer's: {row}"


# ---- folded from test_task21_1_agent_usage_report.py: Task 21.1 RED: R5's ONE row classifier and R7's `rmx telemetry --agent-usage` report. 

REPO = Path(__file__).resolve().parents[1]
FIXTURE = REPO / "tests" / "fixtures" / "agent_usage"
PYTEST_A = "/private/var/folders/x/pytest-of-u/pytest-7/test_a0"
PYTEST_B = "/private/var/folders/x/pytest-of-u/pytest-7/test_b0"
LIVE_ROOT = "/Users/x/proj/.refmatrix"


@pytest.fixture
def R() -> Path:
    """The reader's store root: the per-test sandbox store (`/private/tmp/rmx-*/r/N/...`)."""
    r = Path(os.environ["REFMATRIX_ROOT"])
    assert "/tmp/rmx-" in str(r), r
    return r


def _need(name: str) -> None:
    assert hasattr(telemetry, name), f"R5: telemetry.{name} is not built"


def _prov(row, **kw):
    _need("row_provenance")
    return telemetry.row_provenance(row, **kw)


def _report(*args) -> "tuple[int, str]":
    r = CliRunner().invoke(main, ["telemetry", "--agent-usage", *args])
    return r.exit_code, r.output


def _write_jsonl(path: Path, rows, extra_lines=()) -> None:
    with path.open("w") as f:
        for row in rows:
            f.write(json.dumps(row) + "\n")
        for ln in extra_lines:
            f.write(ln + "\n")


def _grep_row(**kw) -> dict:
    row = {"ts": "2026-10-15T10:00:00", "kind": "grep", "body": "foo", "source": "grep-replica",
           "invocation": "unknown", "cardinality": 1, "latency_ms": 3, "outcome": "ok",
           "error": None, "answered_by": "floor"}
    row.update(kw)
    return row


def _five_rows(R: Path) -> list[dict]:
    """AC-7's (a)-(e). (b)'s cwd/root are inside R's project."""
    a = _grep_row(body="a-row", cwd=PYTEST_A, root=PYTEST_A + "/.refmatrix")
    b = _grep_row(body="b-row", cwd=str(R.parent), root=str(R))
    c = _grep_row(body="foo")
    d = _grep_row(body="alpha|beta")
    e = _grep_row(body="alpha")
    return [a, b, c, d, e]


def _line_with(out: str, *needles: str) -> list[str]:
    return [ln for ln in out.splitlines() if all(n in ln for n in needles)]


# ---- AC-7: the report over five rows ----------------------------------------------------------

def test_ac7_report_counts_b_c_e_and_prints_the_three_exclusion_counts(R):
    """AC-7: on a sandbox store R, five query.log rows -> the report counts 3 (b, c, e) and
    prints `excluded_test_rows=1 legacy_fixture_rows=1 legacy_unattributed=2`. The count is
    matched tolerantly (the spec fixes no per-source line format): a `grep-replica` line holding
    the number 3 as a word."""
    _need("row_provenance")
    _write_jsonl(R / "query.log", _five_rows(R))
    code, out = _report()
    assert "excluded_test_rows=1 legacy_fixture_rows=1 legacy_unattributed=2" in out, out
    hits = [ln for ln in _line_with(out, "grep-replica") if re.search(r"\b3\b", ln)]
    assert hits, f"no grep-replica line counting 3 (b, c, e):\n{out}"
    assert not [ln for ln in _line_with(out, "grep-replica") if re.search(r"\b5\b", ln)], out
    assert code == 0, out


# ---- AC-7: row_provenance unit cases ----------------------------------------------------------

def test_ac7_the_five_rows_classify_as_the_spec_lists(R):
    """AC-7 (a)-(e) through row_provenance with reader_root=R."""
    a, b, c, d, e = _five_rows(R)
    got = [_prov(r, reader_root=R) for r in (a, b, c, d, e)]
    assert got == ["test_artifact", "attributed", "legacy_unattributed", "legacy_fixture",
                   "legacy_unattributed"], got


@pytest.mark.parametrize("body", ["alpha", "alpha|GAMMA", "alpha.beta", "alpha|beta "])
def test_ac7_d9g_shape_is_exact_string_equality(R, body):
    """AC-7 / R5 class 2: only `body == "alpha|beta"` exactly is a legacy fixture row."""
    assert _prov(_grep_row(body=body), reader_root=R) == "legacy_unattributed"


def test_ac7_d9g_shape_needs_kind_grep(R):
    """R5 class 2: `kind == "grep"` is part of the shape."""
    assert _prov(_grep_row(body="alpha|beta", kind="context"), reader_root=R) \
        == "legacy_unattributed"


def test_ac7_another_sandbox_is_a_test_artifact_for_R_and_for_a_live_reader(R):
    """AC-7: a row whose root is ANOTHER /tmp/rmx-* sandbox is test_artifact for a reader at R
    and for a reader at a non-temp root."""
    other = "/private/tmp/rmx-zzother9/r/1/.refmatrix"
    row = _grep_row(cwd=str(Path(other).parent), root=other)
    assert _prov(row, reader_root=R) == "test_artifact"
    assert _prov(row, reader_root=Path(LIVE_ROOT)) == "test_artifact"
    assert _prov(row) == "test_artifact"          # reader_root=None: a live reader


def test_ac7_own_sandbox_row_is_attributed_for_R(R):
    """AC-7 (mutation: reader_root ignored -> a sandbox reader drops its own rows)."""
    row = _grep_row(cwd=str(R.parent), root=str(R))
    assert _prov(row, reader_root=R) == "attributed"


def test_ac7_a_sibling_store_in_R_s_own_sandbox_is_attributed(R):
    """AC-7: the test base of R is its `/tmp/rmx-*` dir, so another store under the SAME
    sandbox root shares the base and is attributed for a reader at R."""
    sandbox = Path(str(R).split("/r/", 1)[0])
    sib = sandbox / "r" / "999" / ".refmatrix"
    row = _grep_row(cwd=str(sib.parent), root=str(sib))
    assert _prov(row, reader_root=R) == "attributed"


def test_ac7_two_test_bases_keyed_on_root_not_cwd(R):
    """AC-7 two-test-base cases (round-3 #s-3; mutation: classifier keyed on cwd)."""
    in_r = _grep_row(cwd=PYTEST_B, root=str(R))
    assert _prov(in_r, reader_root=R) == "attributed"
    from_repo = _grep_row(cwd=str(REPO), root=str(R))
    assert _prov(from_repo, reader_root=R) == "attributed"
    pytest_root = _grep_row(cwd=str(R.parent), root=PYTEST_A + "/.refmatrix")
    assert _prov(pytest_root, reader_root=R) == "test_artifact"


def test_ac7_cwd_is_the_key_only_without_root(R):
    """AC-7 cwd fallback: cwd in pytest temp and no root -> test_artifact for a reader at R."""
    row = _grep_row(cwd=PYTEST_A)
    assert _prov(row, reader_root=R) == "test_artifact"


def test_ac7_a_live_tree_row_is_never_a_test_artifact(R):
    """AC-7 live-tree case (mutation: a base-None row classified test_artifact)."""
    row = _grep_row(cwd="/Users/x/proj", root=LIVE_ROOT)
    assert _prov(row, reader_root=R) == "attributed"
    _need("is_test_artifact_row")
    assert telemetry.is_test_artifact_row(row, reader_root=R) is False


def test_ac7_is_test_artifact_row_default_call_is_23_0_s_call(R):
    """R5 / 23.0 AC-4: `telemetry.is_test_artifact_row(row)` is valid as written (reader_root
    and source default) and equals `row_provenance(row) == "test_artifact"`."""
    _need("is_test_artifact_row")
    a = _grep_row(cwd=PYTEST_A, root=PYTEST_A + "/.refmatrix")
    live = _grep_row(cwd="/Users/x/proj", root=LIVE_ROOT)
    assert telemetry.is_test_artifact_row(a) is True
    assert telemetry.is_test_artifact_row(live) is False
    assert telemetry.is_test_artifact_row(_grep_row(body="alpha|beta")) is False


def test_ac7_malformed_is_only_for_events(R):
    """R5 class 0 applies to `source="events"` only: a query.log row is never `malformed`."""
    row = _grep_row(channel="cli")
    assert _prov(row, reader_root=R) == "legacy_unattributed"


# ---- AC-7: the event leg ----------------------------------------------------------------------

def _event(**kw) -> dict:
    ev = {"v": 1, "ts": "2026-10-15T10:00:00.000Z", "session": "s1", "turn": 0,
          "query_id": "q" * 32, "channel": "prompt_recall", "invocation": "hook",
          "name": "feedback_alpha_rule", "entity_id": 7, "kind": "memory", "scope": "project",
          "partition": "intuition", "rank": 1, "stage": "delivered"}
    ev.update(kw)
    return ev


def _seven_events(R: Path) -> list[dict]:
    """AC-7 event leg: a-e as events (c-e stripped of cwd/root), f channel=cli, g legacy ts."""
    a = _event(name="a", cwd=PYTEST_A, root=PYTEST_A + "/.refmatrix")
    b = _event(name="b", cwd=str(R.parent), root=str(R))
    c = _event(name="foo")
    d = _event(name="alpha|beta")
    e = _event(name="alpha")
    f = _event(name="f", channel="cli", cwd=str(R.parent), root=str(R))
    g = _event(name="g", ts="2026-10-14T14:04:41", cwd=str(R.parent), root=str(R))
    return [a, b, c, d, e, f, g]


def test_ac7_event_leg_classes(R):
    """AC-7 event leg: c-g are malformed, a test_artifact, b attributed (mutations: the
    channel-enum check dropped -> f folded; ts in local naive form -> g folded)."""
    evs = _seven_events(R)
    got = [_prov(ev, reader_root=R, source="events") for ev in evs]
    assert got == ["test_artifact", "attributed", "malformed", "malformed", "malformed",
                   "malformed", "malformed"], got


@pytest.mark.parametrize("missing", ["v", "stage", "name", "channel", "cwd", "root", "ts"])
def test_ac7_event_missing_a_required_field_is_malformed(R, missing):
    """R5 class 0: any of v, stage, name, channel, cwd, root, ts absent -> malformed."""
    ev = _event(cwd=str(R.parent), root=str(R))
    del ev[missing]
    assert _prov(ev, reader_root=R, source="events") == "malformed"


@pytest.mark.parametrize("bad", [{"v": 2}, {"channel": "mcp"}, {"ts": "2026-10-15T10:00:00Z"},
                                 {"ts": "2026-10-15T10:00:00.000+00:00"}])
def test_ac7_event_wrong_version_channel_or_ts_form_is_malformed(R, bad):
    """R5 class 0: v != 1, a channel outside R10's enum, a ts not `YYYY-MM-DDTHH:MM:SS.mmmZ`."""
    ev = _event(cwd=str(R.parent), root=str(R), **bad)
    assert _prov(ev, reader_root=R, source="events") == "malformed"


def test_ac7_event_reader_prints_malformed_and_unparseable(R):
    """AC-7 event leg through the report: `malformed=5 unparseable=1` (one garbage line added),
    and only b folds (the other attributed-looking events are a test artifact or malformed)."""
    _need("row_provenance")
    _write_jsonl(R / "recall-events.jsonl", _seven_events(R), extra_lines=["{not json"])
    code, out = _report()
    assert "malformed=5 unparseable=1" in out, out
    assert code == 0, out


# ---- AC-7: no reader carries its own copy of the predicate -------------------------------------

_CHANNELS = {"session_start", "prompt_recall", "scan_prompt", "precompact", "context", "recall",
             "nudge"}


def _reader_modules() -> list[Path]:
    """Every module that reads query.log / recall-events.jsonl for a report or fold: the
    --agent-usage report (wherever it lives), 19.2's fold module and 21.4's draw script. 19.2
    and 21.4 are not built at this HEAD; the globs pick them up once they exist."""
    out = []
    for p in sorted((REPO / "src" / "refmatrix").rglob("*.py")):
        txt = p.read_text()
        if "agent_usage" in txt or "agent-usage" in txt or "recall-events.jsonl" in txt:
            out.append(p)
    for pat in ("src/refmatrix/*fold*.py", "eval/**/*fold*.py", "eval/**/*draw*.py",
                "scripts/*draw*.py"):
        out.extend(sorted(REPO.glob(pat)))
    return sorted(set(out))


def _offending_literals(path: Path, allowed_funcs: set[str]) -> list[str]:
    tree = ast.parse(path.read_text())
    bad = []

    class V(ast.NodeVisitor):
        def __init__(self):
            self.stack: list[str] = []

        def visit_FunctionDef(self, node):
            self.stack.append(node.name)
            self.generic_visit(node)
            self.stack.pop()

        visit_AsyncFunctionDef = visit_FunctionDef

        def _allowed(self):
            return any(f in allowed_funcs for f in self.stack)

        def visit_Constant(self, node):
            if isinstance(node.value, str) and not self._allowed():
                if any(lit in node.value for lit in ("pytest-of-", "/tmp/rmx-")):
                    bad.append(f"{path.name}:{node.lineno} {node.value!r}")

        def _collection(self, node):
            vals = {e.value for e in node.elts
                    if isinstance(e, ast.Constant) and isinstance(e.value, str)}
            if len(vals & _CHANNELS) >= 5 and not self._allowed():
                bad.append(f"{path.name}:{node.lineno} channel enum {sorted(vals)}")
            if {"cwd", "root"} <= vals and not self._allowed():
                bad.append(f"{path.name}:{node.lineno} cwd/root presence check {sorted(vals)}")
            self.generic_visit(node)

        visit_Tuple = visit_List = visit_Set = _collection

    V().visit(tree)
    return bad


@pytest.mark.repo_guard("code", "process")
def test_ac7_every_reader_imports_row_provenance_and_owns_no_predicate():
    """AC-7 (mutations: each reader given its own copy of the predicate; the `malformed` rule
    moved out of row_provenance into a reader). Every reader module imports/calls
    `row_provenance` from telemetry and holds no test-base literal, no channel-enum collection
    and no cwd/root presence check of its own. In telemetry.py itself only row_provenance and
    its test-base helper may hold them (the channel enum's ONE definition, a module-level
    constant, is allowed). 19.2's fold module and 21.4's draw script do not exist yet: they are
    checked when the globs find them."""
    _need("row_provenance")
    readers = _reader_modules()
    report = [p for p in readers if "agent_usage" in p.read_text()
              or "agent-usage" in p.read_text()]
    assert report, "R7: no module implements --agent-usage"
    tel = REPO / "src" / "refmatrix" / "telemetry.py"
    problems = []
    for p in readers:
        txt = p.read_text()
        if p != tel:
            if "row_provenance" not in txt and "is_test_artifact_row" not in txt:
                problems.append(f"{p.name}: reads the logs but never calls row_provenance")
            problems += _offending_literals(p, allowed_funcs=set())
        else:
            allowed = {"row_provenance", "is_test_artifact_row"} | {
                n.name for n in ast.walk(ast.parse(txt))
                if isinstance(n, ast.FunctionDef) and "test_base" in n.name}
            # module-level constants (the enum's ONE definition) are not inside a function:
            tree = ast.parse(txt)
            for node in ast.walk(tree):
                if isinstance(node, ast.FunctionDef) and node.name not in allowed:
                    seg = ast.get_source_segment(txt, node) or ""
                    for lit in ("pytest-of-", "/tmp/rmx-"):
                        if lit in seg:
                            problems.append(f"telemetry.{node.name} holds {lit!r}")
    assert not problems, problems


def test_ac7_the_bypass_check_can_fail(tmp_path):
    """AC-7 control: the literal scan reports a planted private predicate (so the check above
    cannot pass vacuously)."""
    planted = tmp_path / "planted_reader.py"
    planted.write_text(
        "CH = ('session_start', 'prompt_recall', 'scan_prompt', 'precompact', 'context')\n"
        "def mine(row):\n"
        "    return '/pytest-of-' in row.get('cwd', '') or not {'cwd', 'root'} <= set(row)\n")
    bad = _offending_literals(planted, allowed_funcs=set())
    assert len(bad) == 3, bad


# ---- AC-6: the frozen fixture -----------------------------------------------------------------

def test_ac6_frozen_fixture_prints_the_exact_counts(R):
    """AC-6. The fixture (cut by the user 2026-10-19 with `tools/cut_agent_usage_fixture.py`,
    trimmed by its `--from-fixture` re-cut, spec round 14): `--since 2026-09-23 --until
    2026-10-07T11:06:35` prints EXACTLY 3 context calls (context-replica), 1,121 grep-replica
    greps, 34 memory recalls (R11 channel `recall`: the agent's own `memory recall`, not the
    hooks' 210; not 68: phase=start excluded) and `excluded_test_rows=0 legacy_fixture_rows=0
    legacy_unattributed=<L>` (L from the manifest). Count lines matched tolerantly (the spec
    fixes no per-route format): a line naming the surface and holding the number as a word.

    1,121, not plan-21's 1,119 (round 14, measured on the fixture): 1,119 was counted with the
    upper bound `2026-10-07T11:06` (minute precision; bsd 3104a81 "to 2026-10-07T11:06", 837
    dropin + 21 index), which drops the two grep-replica rows at 11:06:04. This AC's own window
    ends at 11:06:35 and holds them (839 dropin + 21 index). Same rows, a different cut."""
    manifest = FIXTURE / "manifest.json"
    assert manifest.is_file(), (
        "AC-6 BLOCKED: the redacted fixture is not committed; run "
        "`python3 tools/cut_agent_usage_fixture.py` (reads this project's .refmatrix logs, "
        "writes tests/fixtures/agent_usage/)")
    L = json.loads(manifest.read_text())["L"]
    for name in ("query.log", "cli.log"):
        (R / name).write_bytes((FIXTURE / name).read_bytes())
    code, out = _report("--since", "2026-09-23", "--until", "2026-10-07T11:06:35")
    assert f"excluded_test_rows=0 legacy_fixture_rows=0 legacy_unattributed={L}" in out, out
    assert [ln for ln in _line_with(out, "context-replica") if re.search(r"\b3\b", ln)], out
    assert [ln for ln in _line_with(out, "grep-replica")
            if re.search(r"\b1,?121\b", ln)], out
    rec = [ln for ln in out.splitlines() if "recall" in ln.lower()]
    assert [ln for ln in rec if re.search(r"\b34\b", ln)], out
    assert not [ln for ln in rec if re.search(r"\b68\b", ln)], out
    assert code == 0, out


def test_ac6_cli_log_recalls_are_split_per_channel(R):
    """AC-6 / R7 (round 14, RED at 246efb8): R7 prints recall "per invocation" and "per recall
    channel (R11's `recall_channel`, recomputed from the row)". A pre-21.1 store has no
    `kind=recall` query.log rows, so its recalls exist only in cli.log; the report lumps them
    into ONE `cli.log: memory recall commands=<n>` line, so the frozen fixture prints 244
    (201 prompt_recall + 6 session_start + 3 precompact hook calls + 34 agent calls) and the 34
    AC-6 pins is printed nowhere. The channel is recomputable from a cli.log row: the flag NAMES
    survive redaction (`--session-start`, `--stdin-json`, `--recent`) and `source` is the
    invocation (`hook` / `unknown`). Here: 5 prompt_recall, 2 session_start, 3 precompact
    (hook `--recent`), 4 recall (3 agent queries + 1 agent `--recent`, which R11 files as
    `recall`, not `precompact`), each with its phase=start row (never counted)."""
    def pair(ts, argv, source):
        return [_cli_row(ts, argv, phase="start", source=source), _cli_row(ts, argv, source=source)]
    cli = []
    for i in range(5):
        cli += pair(f"2026-10-01T10:0{i}:00",
                    ["memory", "recall", "--stdin-json", "--k", "sha256:" + "a" * 64,
                     "--scope", "sha256:" + "b" * 64, "--json"], "hook")
    for i in range(2):
        cli += pair(f"2026-10-02T10:0{i}:00",
                    ["memory", "recall", "--session-start", "--json"], "hook")
    for i in range(3):
        cli += pair(f"2026-10-03T10:0{i}:00",
                    ["memory", "recall", "--recent", "--scope", "sha256:" + "c" * 64], "hook")
    for i in range(3):
        cli += pair(f"2026-10-04T10:0{i}:00",
                    ["memory", "recall", "sha256:" + "d" * 64, "--k", "sha256:" + "e" * 64],
                    "unknown")
    cli += pair("2026-10-05T10:00:00", ["memory", "recall", "--recent"], "unknown")
    _write_jsonl(R / "query.log", [])
    _write_jsonl(R / "cli.log", cli)
    code, out = _report("--since", "2026-09-23", "--until", "2026-10-07T11:06:35")
    assert code == 0, out

    def chan(name: str, n: int) -> list:
        word = re.compile(rf"(?<![\w-]){name}(?![\w-])")
        return [ln for ln in out.splitlines() if word.search(ln) and re.search(rf"\b{n}\b", ln)]
    assert chan("prompt_recall", 5), out
    assert chan("session_start", 2), out
    assert chan("precompact", 3), out
    # channel `recall` = 4: a line naming the bare channel (not `memory recall commands=14`)
    assert [ln for ln in chan("recall", 4) if "commands=" not in ln], out
    assert not chan("precompact", 4), out   # the agent's --recent is `recall`, not precompact


def _cli_row(ts, argv, *, phase=None, source="unknown"):
    if phase == "start":
        return {"ts": ts, "phase": "start", "op": "recall", "argv": argv, "pid": 1,
                "source": source}
    return {"ts": ts, "argv": argv, "cwd": "/Users/x/proj", "exit_code": 0, "latency_ms": 40,
            "outcome": "ok", "error": None, "pid": 1, "source": source, "out_bytes": 10,
            "out_tokens_est": 2}


def test_ac6_synthetic_mechanisms_window_phase_start_and_legacy_counts(R):
    """AC-6 companion (RED at HEAD: --agent-usage does not parse). A hand-built legacy store:
    query.log holds 2 context-replica + 3 grep-replica rows inside the window, one
    context-replica row before --since and one grep-replica row after --until; cli.log holds
    4 `memory recall` end rows inside the window, EACH with its phase=start intent row, plus
    one pair after --until. The report prints context-replica 2, grep-replica 3, recalls 4 (not
    8: phase=start excluded; not 5: windowed) and `excluded_test_rows=0 legacy_fixture_rows=0
    legacy_unattributed=5` (the five in-window legacy query.log rows, counted, not dropped:
    mutation "legacy rule flipped to EXCLUDE")."""
    q = [
        {"ts": "2026-09-20T09:00:00", "kind": "context", "body": "x", "source": "context-replica",
         "invocation": "unknown", "cardinality": 1, "latency_ms": 5, "error": None},
        {"ts": "2026-09-24T09:00:00", "kind": "context", "body": "y", "source": "context-replica",
         "invocation": "unknown", "cardinality": 1, "latency_ms": 5, "error": None},
        {"ts": "2026-10-01T09:00:00", "kind": "context", "body": "z", "source": "context-replica",
         "invocation": "unknown", "cardinality": 1, "latency_ms": 7, "error": None},
    ]
    for i in range(3):
        q.append({"ts": f"2026-10-0{2 + i}T09:00:00", "kind": "grep", "body": f"g{i}",
                  "source": "grep-replica", "invocation": "unknown", "cardinality": 2,
                  "latency_ms": 9, "error": None})
    q.append({"ts": "2026-10-07T11:07:00", "kind": "grep", "body": "late",
              "source": "grep-replica", "invocation": "unknown", "cardinality": 2,
              "latency_ms": 9, "error": None})
    cli = []
    for i in range(4):
        ts = f"2026-10-0{1 + i}T10:00:00"
        argv = ["memory", "recall", "--stdin-json", "--k", "5"]
        cli += [_cli_row(ts, argv, phase="start"), _cli_row(ts, argv)]
    cli += [_cli_row("2026-10-07T11:07:05", ["memory", "recall", "q"], phase="start"),
            _cli_row("2026-10-07T11:07:05", ["memory", "recall", "q"])]
    _write_jsonl(R / "query.log", q)
    _write_jsonl(R / "cli.log", cli)
    code, out = _report("--since", "2026-09-23", "--until", "2026-10-07T11:06:35")
    assert "excluded_test_rows=0 legacy_fixture_rows=0 legacy_unattributed=5" in out, out
    assert [ln for ln in _line_with(out, "context-replica") if re.search(r"\b2\b", ln)], out
    assert not [ln for ln in _line_with(out, "context-replica") if re.search(r"\b3\b", ln)], out
    assert [ln for ln in _line_with(out, "grep-replica") if re.search(r"\b3\b", ln)], out
    assert not [ln for ln in _line_with(out, "grep-replica") if re.search(r"\b4\b", ln)], out
    rec = [ln for ln in out.splitlines() if "recall" in ln.lower()]
    assert [ln for ln in rec if re.search(r"\b4\b", ln)], out
    assert not [ln for ln in rec if re.search(r"\b[58]\b", ln)], out
    assert code == 0, out


# ---- T0.8 R8.2: a call in both logs is counted once -------------------------------------------

def _recall_qrow(R: Path, ts: str, *, invocation: str, session_start=False, stdin_json=False,
                 recent=False) -> dict:
    """A `kind=recall` query.log row as `cli.memory_recall` writes it (`source=memory-recall`,
    the three R11 flags, `invocation` = the same `invocation_source()` value the call's cli.log
    end row carries as `source`). `body` is a hash, never a prompt."""
    return {"ts": ts, "kind": "recall", "body": "sha256:" + "f" * 64, "source": "memory-recall",
            "invocation": invocation, "cardinality": None, "latency_ms": 40, "outcome": "ok",
            "error": None, "session": None, "query_id": None, "cwd": str(R.parent),
            "root": str(R), "budget_s": 5.0, "session_start": session_start,
            "stdin_json": stdin_json, "recent": recent}


def test_t0_8_a_call_in_cli_log_and_query_log_is_counted_once(R):
    """T0.8 R8.2 / AC-8.2 (RED at c4b44d0). Since 21.1 one `rmx memory recall` call writes
    BOTH a cli.log end row (`cli_entry`) and a `kind=recall` query.log row (`log_query` in
    `cli.memory_recall`): the same cwd (`Path.cwd()` on both), the same invocation (`source`
    on the one, `invocation` on the other) and the same flags. The two rows share no call id,
    and their `ts` can differ: `log_query` exits inside `main()` and `cli_entry` stamps the end
    row afterwards, in its `finally`, so the end row can land one second later. One paired
    call here does (query.log 10-05T10:01:00, cli.log end row :01). The query.log leg already
    counts the query.log rows per channel (`memory_recall <channel>: n`, `outcomes:`), so
    R8.1's per-channel cli.log leg counts only the calls query.log does not hold (ruling L130).

    First, AC-8.1 on the frozen fixture (ruling L130; the AC-6 tests stay as they are, R8.3):
    its cli.log holds 244 recall end rows and its query.log no `kind=recall` row, so the
    cli.log leg prints one line per channel, 201 prompt_recall, 6 session_start, 3 precompact
    and 34 recall (recomputed with `recall_channel` from the argv flag names and `source` at
    c4b44d0; hook 210, unknown 34). M8.1 (one channel for every cli.log recall) fails here.

    The store mixes three kinds of call, each in the window:
      - pre-21.1, cli.log only (10-01): 2 prompt_recall, 2 session_start, 1 precompact,
        1 recall;
      - paired, in both logs (10-05): 2 prompt_recall, 1 session_start, 2 precompact,
        3 recall (2 agent queries + 1 agent `--recent`, which R11 files as `recall`);
      - post-21.1, cli.log only (10-06): 1 prompt_recall whose query.log row was never
        written (a call that died before `log_query` exited). Pairing is per call: a cut-over
        date ("ignore cli.log after the first `kind=recall` row") drops it.
    So the query.log leg prints prompt_recall 2, session_start 1, precompact 2, recall 3, and
    the cli.log leg prints prompt_recall 3, session_start 2, precompact 1, recall 1. Counting
    the paired calls twice prints the cli.log leg as 5 / 3 / 3 / 4 (mutation M8.2); every one
    of those numbers is absent from the correct report for that channel. Each phase=start
    row is never counted (21.1 R7)."""
    def chan(out: str, name: str, n: int) -> list:
        word = re.compile(rf"(?<![\w-]){name}(?![\w-])")
        return [ln for ln in out.splitlines() if word.search(ln) and re.search(rf"\b{n}\b", ln)
                and "commands=" not in ln]

    # AC-8.1: the frozen fixture, one line per channel, summing to the old 244
    assert (FIXTURE / "cli.log").is_file() and (FIXTURE / "query.log").is_file(), FIXTURE
    for name in ("query.log", "cli.log"):
        (R / name).write_bytes((FIXTURE / name).read_bytes())
    code, fx = _report("--since", "2026-09-23", "--until", "2026-10-07T11:06:35")
    assert code == 0, fx
    assert chan(fx, "prompt_recall", 201), fx
    assert chan(fx, "session_start", 6), fx
    assert chan(fx, "precompact", 3), fx
    assert chan(fx, "recall", 34), fx

    # AC-8.2: the synthetic store below replaces both logs
    def pair(ts, argv, source, end_ts=None):
        return [_cli_row(ts, argv, phase="start", source=source),
                {**_cli_row(end_ts or ts, argv, source=source), "cwd": str(R.parent)}]
    prompt = ["memory", "recall", "--stdin-json", "--k", "sha256:" + "a" * 64, "--json"]
    start = ["memory", "recall", "--session-start", "--json"]
    pre = ["memory", "recall", "--recent", "--scope", "sha256:" + "c" * 64]
    agent_q = ["memory", "recall", "sha256:" + "d" * 64]
    agent_recent = ["memory", "recall", "--recent"]
    cli: list[dict] = []
    q: list[dict] = []
    # pre-21.1: cli.log only
    for i in range(2):
        cli += pair(f"2026-10-01T10:0{i}:00", prompt, "hook")
    for i in range(2):
        cli += pair(f"2026-10-01T11:0{i}:00", start, "hook")
    cli += pair("2026-10-01T12:00:00", pre, "hook")
    cli += pair("2026-10-01T13:00:00", agent_q, "unknown")
    # paired: the same call in both logs
    for i in range(2):
        ts = f"2026-10-05T10:0{i}:00"
        # the second call's cli.log end row is stamped one second after its query.log row
        cli += pair(ts, prompt, "hook", end_ts=None if i == 0 else f"2026-10-05T10:0{i}:01")
        q.append(_recall_qrow(R, ts, invocation="hook", stdin_json=True))
    ts = "2026-10-05T11:00:00"
    cli += pair(ts, start, "hook")
    q.append(_recall_qrow(R, ts, invocation="hook", session_start=True, recent=True))
    for i in range(2):
        ts = f"2026-10-05T12:0{i}:00"
        cli += pair(ts, pre, "hook")
        q.append(_recall_qrow(R, ts, invocation="hook", recent=True))
    for i in range(2):
        ts = f"2026-10-05T13:0{i}:00"
        cli += pair(ts, agent_q, "agent")
        q.append(_recall_qrow(R, ts, invocation="agent"))
    ts = "2026-10-05T13:05:00"
    cli += pair(ts, agent_recent, "agent")
    q.append(_recall_qrow(R, ts, invocation="agent", recent=True))
    # post-21.1: a call whose query.log row was never written
    cli += pair("2026-10-06T10:00:00", prompt, "hook")
    _write_jsonl(R / "query.log", q)
    _write_jsonl(R / "cli.log", cli)
    code, out = _report("--since", "2026-09-23", "--until", "2026-10-07T11:06:35")
    assert code == 0, out
    # the cli.log leg, per channel, holds only the calls query.log does not
    assert chan(out, "prompt_recall", 3), out
    assert chan(out, "session_start", 2), out
    assert chan(out, "precompact", 1), out
    assert chan(out, "recall", 1), out
    # the query.log leg is unchanged
    assert chan(out, "prompt_recall", 2), out
    assert chan(out, "recall", 3), out
    # no channel counts a paired call twice
    assert not chan(out, "prompt_recall", 5), out
    assert not chan(out, "session_start", 3), out
    assert not chan(out, "precompact", 3), out
    assert not chan(out, "recall", 4), out


# ---- T0.8 ch-bsd r1 S1/S2 (ruling L143): the pairing rules and the cli.log counters ----------

_WINDOW = ("--since", "2026-09-23", "--until", "2026-10-07T11:06:35")
_PROMPT_ARGV = ["memory", "recall", "--stdin-json", "--k", "sha256:" + "a" * 64, "--json"]
_START_ARGV = ["memory", "recall", "--session-start", "--json"]
_QUERY_ARGV = ["memory", "recall", "sha256:" + "d" * 64]


def _end(R: Path, ts: str, argv: list, source: str, cwd: "str | None" = None) -> list[dict]:
    """One call's cli.log rows: its phase=start intent row (never counted) and its end row."""
    end = {**_cli_row(ts, argv, source=source), "cwd": cwd or str(R.parent)}
    return [_cli_row(ts, argv, phase="start", source=source), end]


def _cli_counters(out: str) -> dict:
    """The `cli.log: memory_recall ...` header's `name=<n>` counters (GREEN e314b19's line)."""
    lines = [ln for ln in out.splitlines() if ln.startswith("cli.log: memory_recall ")]
    assert len(lines) == 1, out
    return {k: int(v) for k, v in re.findall(r"(\w+)=(\d+)", lines[0])}


def _cli_channel_lines(out: str) -> dict:
    """`cli.log memory_recall <channel>: <n> invocation ...` → {channel: (n, line)}."""
    got = {}
    for ln in out.splitlines():
        m = re.match(r"\s+cli\.log memory_recall (\w+): (\d+)\b", ln)
        if m:
            got[m.group(1)] = (int(m.group(2)), ln)
    return got


def _run_logs(R: Path, cli: list, q: list, *extra) -> str:
    _write_jsonl(R / "query.log", q)
    _write_jsonl(R / "cli.log", cli)
    code, out = _report(*_WINDOW, *extra)
    assert code == 0, out
    return out


def test_t0_8_a_same_key_burst_pairs_one_to_one_earliest_first(R):
    """ch-bsd r1 S1 (a)+(b): one-to-one pairing, earliest eligible query row first. The copied
    live query.log holds 6 same-key recall rows each within 1 s of the previous: concurrent
    hook calls. Here 7 prompt_recall hook calls in one cwd, each end row 0 or 1 s after its
    query row: (00,00) (00,01) (01,01) (01,02) (02,02) (02,03), plus one call at 03 whose
    query.log row was never written. 6 pair, 1 is counted on the cli.log leg.
    - one query row absorbing every eligible end row (M8.6): 7 pair, 0 counted, so the
      lost-query call vanishes from both legs (an undercount);
    - the LATEST eligible query row matched (M8.13): end rows 02 and 03 lose their partners,
      5 pair and 2 are counted (one call on both legs)."""
    cli: list[dict] = []
    for ts in ("00", "01", "01", "02", "02", "03", "03"):
        cli += _end(R, f"2026-10-05T10:00:{ts}", _PROMPT_ARGV, "hook")
    q = [_recall_qrow(R, f"2026-10-05T10:00:{ts}", invocation="hook", stdin_json=True)
         for ts in ("00", "00", "01", "01", "02", "02")]
    out = _run_logs(R, cli, q)
    c = _cli_counters(out)
    assert (c.get("end_rows"), c.get("paired_with_query_log"), c.get("counted")) == (7, 6, 1), out
    assert _cli_channel_lines(out).get("prompt_recall", (None,))[0] == 1, out


def test_t0_8_an_end_row_never_pairs_with_a_later_query_row(R):
    """ch-bsd r1 S1 (d), ruling L143 (the window is "after only", Q1 answered from 613 real
    pairs: 610 at 0 s, 3 at 1 s, none with the end row first). Call X died before `log_query`
    exited: an end row at 10:05:00 and no query row. Call Y, same key, was killed after
    `log_query` exited (a hook timeout): a query row at 10:05:01 and no end row. They are two
    calls; X is counted on the cli.log leg. A symmetric window (M8.5) pairs X's end row with Y's
    query row and X vanishes."""
    cli = _end(R, "2026-10-05T10:05:00", _PROMPT_ARGV, "hook")
    q = [_recall_qrow(R, "2026-10-05T10:05:01", invocation="hook", stdin_json=True)]
    out = _run_logs(R, cli, q)
    c = _cli_counters(out)
    assert (c.get("end_rows"), c.get("paired_with_query_log"), c.get("counted")) == (1, 0, 1), out
    assert _cli_channel_lines(out).get("prompt_recall", (None,))[0] == 1, out


@pytest.mark.parametrize("differs", ["cwd", "invocation", "channel"])
def test_t0_8_the_pairing_key_holds_cwd_invocation_and_channel(R, differs):
    """ch-bsd r1 S1 (c): each key component is load-bearing. Two calls one second apart that
    differ ONLY in `differs`: A is query-only (killed after `log_query` exited), B is
    cli-only (died before). Under the full key nothing pairs and B is counted on the cli.log
    leg. A key without that component, dropped on both sides (M8.14 cwd, M8.15 invocation,
    M8.16 channel), pairs B's end row with A's query row, and B vanishes."""
    other_cwd = str(R.parent / "other")
    if differs == "cwd":       # same channel (prompt_recall) and invocation (hook)
        q = [{**_recall_qrow(R, "2026-10-05T10:10:00", invocation="hook", stdin_json=True),
              "cwd": str(R.parent)}]
        cli = _end(R, "2026-10-05T10:10:01", _PROMPT_ARGV, "hook", cwd=other_cwd)
        ch = "prompt_recall"
    elif differs == "invocation":   # same channel (recall: a plain query) and cwd
        q = [_recall_qrow(R, "2026-10-05T10:10:00", invocation="agent")]
        cli = _end(R, "2026-10-05T10:10:01", _QUERY_ARGV, "unknown")
        ch = "recall"
    else:                      # same invocation (hook) and cwd; prompt_recall vs session_start
        q = [_recall_qrow(R, "2026-10-05T10:10:00", invocation="hook", stdin_json=True)]
        cli = _end(R, "2026-10-05T10:10:01", _START_ARGV, "hook")
        ch = "session_start"
    out = _run_logs(R, cli, q)
    c = _cli_counters(out)
    assert (c.get("end_rows"), c.get("paired_with_query_log"), c.get("counted")) == (1, 0, 1), out
    assert _cli_channel_lines(out).get(ch, (None,))[0] == 1, out


def _counter_store(R: Path) -> "tuple[list, list]":
    """ch-bsd r1 S2's fixture. cli.log: one agent recall (counted), one `source=internal`
    recall (an eval harness: excluded and counted as excluded), and one prompt_recall hook end
    row whose `ts` is inside the string window but does not parse (`+99:99` is no UTC offset).
    query.log: one session_start hook recall row whose `ts` does not parse, and no end row for
    it. No row pairs."""
    bad = "2026-10-05T10:00:00+99:99"
    cli = (_end(R, "2026-10-04T09:00:00", _QUERY_ARGV, "agent")
           + _end(R, "2026-10-04T09:30:00", _QUERY_ARGV, "internal")
           + _end(R, bad, _PROMPT_ARGV, "hook"))
    q = [_recall_qrow(R, "2026-10-05T11:00:00+99:99", invocation="hook", session_start=True,
                      recent=True)]
    return cli, q


def test_t0_8_cli_log_counters_internal_and_unparseable_ts(R):
    """ch-bsd r1 S2: every counter the cli.log line prints has a fixture. Expect
    `internal_excluded=1 ts_unparseable=1 query_ts_unparseable=1`, end_rows=2, counted=2, and
    the bad-ts end row counted on its channel line (it cannot pair, so it is kept: counted
    once, never dropped). Kills: internal_excluded hard-wired 0 (M8.7); the internal filter
    removed (M8.8, the harness recall counted as a real one); the bad-ts end row silently
    dropped (M8.9, CLAUDE.md #no-silent-failures); the bad-ts query row skipped uncounted
    (M8.9q)."""
    cli, q = _counter_store(R)
    out = _run_logs(R, cli, q)
    c = _cli_counters(out)
    assert {k: c.get(k) for k in ("end_rows", "paired_with_query_log", "counted",
                                  "ts_unparseable", "query_ts_unparseable",
                                  "internal_excluded")} == {
        "end_rows": 2, "paired_with_query_log": 0, "counted": 2, "ts_unparseable": 1,
        "query_ts_unparseable": 1, "internal_excluded": 1}, out
    lines = _cli_channel_lines(out)
    assert lines.get("prompt_recall", (None,))[0] == 1, out
    assert lines.get("recall", (None,))[0] == 1, out
    assert "internal=" not in lines["recall"][1], out


def test_t0_8_cli_log_counters_with_include_internal(R):
    """ch-bsd r1 S2, `--include-internal`: the harness recall is counted on its channel line,
    by invocation, and `internal_excluded=0`."""
    cli, q = _counter_store(R)
    out = _run_logs(R, cli, q, "--include-internal")
    c = _cli_counters(out)
    assert {k: c.get(k) for k in ("end_rows", "counted", "ts_unparseable",
                                  "query_ts_unparseable", "internal_excluded")} == {
        "end_rows": 3, "counted": 3, "ts_unparseable": 1, "query_ts_unparseable": 1,
        "internal_excluded": 0}, out
    n, line = _cli_channel_lines(out).get("recall", (None, ""))
    assert n == 2 and "agent=1" in line and "internal=1" in line, out


# ---- task U1 AC-8: `--agent-usage` does not move when held_out rows are in the file -------------

def _u1_event(R: Path, *, stage: str, name: str, rank: int, arm: str, policy: str) -> dict:
    row = {f: None for f in telemetry.RECALL_EVENT_FIELDS_V1}
    row.update(v=1, ts=telemetry.event_ts(), session="u1-ac8", turn=3, query_id="a" * 32,
               channel="scan_prompt", invocation="hook", name=name, entity_id=10 + rank,
               kind="doc", scope="project", partition="p", cwd=str(R.parent), root=str(R),
               rank=rank, stage=stage, arm=arm, policy=policy)
    if stage == "delivered":
        row.update(offset_bytes=0, bytes=len(name), payload_bytes=200)
    return row


def test_u1_agent_usage_prints_the_same_counts_with_held_out_rows(R):
    """Task U1 AC-8 (`workflow/plans/task-U1-use-observations.md`): `rmx telemetry
    --agent-usage` prints the same counts with and without `held_out` rows in
    recall-events.jsonl: every line of the report without them is printed unchanged with them,
    and any line it adds names the held-out rows. RED at HEAD: the fold counts every stage, so
    `folded=` grows."""
    base = [_u1_event(R, stage="retrieved", name=f"d{i}.md", rank=i, arm="fixed",
                      policy="fixed-v0") for i in (1, 2, 3)]
    base += [_u1_event(R, stage="delivered", name="d1.md", rank=1, arm="delivered",
                       policy="holdout-v1@0.5")]
    _write_jsonl(R / "recall-events.jsonl", base)
    code_a, out_a = _report()
    held = [_u1_event(R, stage="held_out", name=f"d{i}.md", rank=i, arm="held-out",
                      policy="holdout-v1@0.5") for i in (2, 3)]
    _write_jsonl(R / "recall-events.jsonl", base + held)
    code_b, out_b = _report()
    assert code_a == 0 and code_b == 0, (out_a[-800:], out_b[-800:])
    assert "folded=4" in out_a, out_a                      # precheck: the fixture is folded
    lines_b = out_b.splitlines()
    moved = [ln for ln in out_a.splitlines() if ln not in lines_b]
    assert not moved, f"AC-8: lines changed by held_out rows: {moved}\n--- with:\n{out_b}"
    added = [ln for ln in lines_b if ln not in out_a.splitlines()]
    assert all(re.search(r"held[_ -]?out", ln) for ln in added), added


def test_u1_agent_usage_folds_out_used_events_of_held_out_rows(R):
    """Task U1 L291 (4) B4: a `used` event whose `ref_query_id` names a `held_out` row (the agent
    fetched a withheld memory) is kept out of `--agent-usage`'s fold: every line of the report
    without it is printed unchanged with it."""
    held = _u1_event(R, stage="held_out", name="project_lark_plan", rank=1, arm="held-out",
                     policy="holdout-v1@1")
    held.update(kind="memory", channel="prompt_recall", query_id="b" * 32)
    _write_jsonl(R / "recall-events.jsonl", [held])
    code_a, out_a = _report()
    used = {**held, "stage": "used", "query_id": "c" * 32, "ref_query_id": "b" * 32,
            "evidence": "memory_get_by_name", "invocation": "agent", "arm": "fixed",
            "policy": "fixed-v0"}
    _write_jsonl(R / "recall-events.jsonl", [held, used])
    code_b, out_b = _report()
    assert code_a == 0 and code_b == 0, (out_a[-800:], out_b[-800:])
    moved = [ln for ln in out_a.splitlines() if ln not in out_b.splitlines()]
    added = [ln for ln in out_b.splitlines() if ln not in out_a.splitlines()]
    assert not moved and all(re.search(r"held[_ -]?out", ln) for ln in added), (
        f"B4: the used event of a held-out row moved the fold: moved={moved} added={added}")


# ---- folded from test_task21_1_pointer_lifecycle.py: Task 21.1 AC-4b (ix)-(xii): the user-level pointer-error log's lifecycle. 

SS_NEEDLE = "focus hook --event session-start"


# ---- fixtures -------------------------------------------------------------------------------


@pytest.fixture
def X() -> Path:
    return Path(os.environ["REFMATRIX_ROOT"])


@pytest.fixture
def ghome(X, monkeypatch) -> Path:
    """A fresh, EXISTING global store root for this test (see the module docstring)."""
    g = X.parent / "gh" / ".refmatrix"
    g.mkdir(parents=True)
    monkeypatch.setenv("RMX_HOME", str(g))
    return g


def _pdir(g: Path) -> Path:
    return g / "by-pid"


def _log(g: Path) -> Path:
    return _pdir(g) / "_errors.jsonl"


def _rows(g: Path) -> list[dict]:
    p = _log(g)
    if not p.exists():
        return []
    return [json.loads(l) for l in p.read_text().splitlines() if l.strip()]


def _root_file(g: Path, root: Path) -> Path:
    return _pdir(g) / f"_errors.seen.root.{hashlib.sha1(str(root).encode()).hexdigest()[:12]}"


def _ss_cmd(root: Path) -> str:
    """D4: the generated SessionStart writer. Absent at HEAD -- this assertion is the first
    observable-state failure of every SessionStart-driven leg below."""
    m, cmd = h.generated_entry(root, "SessionStart", SS_NEEDLE)
    assert m == "startup|resume|clear|compact", m
    assert "2>/dev/null" not in cmd, cmd
    return cmd


def _ss(root: Path, cmd: str, *, session: str = "sess-P1", source: str = "startup",
        owner: int | None = None, **extra) -> subprocess.CompletedProcess:
    env = {"session_id": session, "source": source, "hook_event_name": "SessionStart"}
    return h.run_hook(cmd, root=root, envelope=env,
                      CLAUDE_PID=str(owner if owner is not None else os.getpid()), **extra)


def _lines(text: str, needle: str) -> list[str]:
    return [l for l in text.splitlines() if needle in l]


def _start(pid: int) -> str:
    from refmatrix import stm
    s = stm._proc_start(pid)
    assert s is not None, pid
    return s


# ---- helper owners P2 / P3 ------------------------------------------------------------------

_HELPER = r'''
import os, subprocess, sys
CHILD = ("import sys; from pathlib import Path; from refmatrix import verbs; "
         "print(verbs.resolve_session_source(Path(sys.argv[1]), None, purpose='event'))")
print("READY", os.getpid(), flush=True)
for line in sys.stdin:
    cmd = line.strip()
    if cmd == "exit":
        break
    if cmd.startswith("row "):
        env = dict(os.environ)
        env["CLAUDE_PID"] = str(os.getpid())          # this helper owns its child's rows
        env.pop("RMX_SESSION", None)
        r = subprocess.run([sys.executable, "-c", CHILD, cmd[4:]], env=env,
                           capture_output=True, text=True, timeout=120)
        out = (r.stdout + " " + r.stderr).replace("\n", " ")[-400:]
        print("DONE", r.returncode, out, flush=True)
'''


class Owner:
    """A helper Claude-owner process (P2 / P3): writes one resolver-miss row scoped to a root
    through its OWN child (`CLAUDE_PID` = the helper's pid), and stays alive until told."""

    def __init__(self):
        self.proc = subprocess.Popen([sys.executable, "-c", _HELPER, "rmx-owner-helper"],
                                     env=h.clean_env(), stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, text=True, bufsize=1)
        ready = self.proc.stdout.readline().split()
        assert ready[:1] == ["READY"], ready
        self.pid = int(ready[1])
        self.start = _start(self.pid)

    def row(self, root: Path) -> str:
        self.proc.stdin.write(f"row {root}\n")
        self.proc.stdin.flush()
        return self.proc.stdout.readline().strip()

    def exit(self) -> None:
        if self.proc.poll() is None:
            self.proc.stdin.write("exit\n")
            self.proc.stdin.flush()
            self.proc.wait(timeout=30)

    def kill(self) -> None:
        if self.proc.poll() is None:
            self.proc.kill()
            self.proc.wait(timeout=30)


def _owned(g: Path, pid: int) -> list[dict]:
    return [r for r in _rows(g) if r.get("owner") == pid]


# ---- (ix) ended sessions --------------------------------------------------------------------

def test_ac4b_ix_ended_sessions_consumed_by_owner_never_a_live_one(X, ghome):
    """AC-4b (ix) steps 1-5 (round-8 #ns-2, reordered round-9 #s9-2). P3 (alive) writes FIRST,
    P2 writes later and exits; P1's run prints P2's row once as `ended_sessions`, not P3's;
    `consumed` == [[P2, P2_start, P2_t]]; a second run prints none; after P3 exits its OLDER
    row prints once; recall-state still reports every row."""
    cmd = _ss_cmd(X)
    p3, p2 = Owner(), Owner()
    try:
        d3 = p3.row(X)
        assert len(_owned(ghome, p3.pid)) == 1, (d3, _rows(ghome))
        time.sleep(0.05)
        d2 = p2.row(X)
        assert len(_owned(ghome, p2.pid)) == 1, (d2, _rows(ghome))
        p2_row = _owned(ghome, p2.pid)[0]
        p3_row = _owned(ghome, p3.pid)[0]
        assert p2_row["t"] > p3_row["t"]
        assert p2_row["root"] == str(X) and p2_row["owner_start"] == p2.start, p2_row
        p2.exit()

        r1 = _ss(X, cmd)
        ended = _lines(r1.stdout, "ended_sessions:")
        assert len(ended) == 1 and "pointer-unresolved=1" in ended[0], r1.stdout + r1.stderr
        rf = json.loads(_root_file(ghome, X).read_text())
        assert rf["root"] == str(X)
        assert rf["consumed"] == [[p2.pid, p2.start, p2_row["t"]]], rf     # P3 is alive

        r2 = _ss(X, cmd)
        assert _lines(r2.stdout, "ended_sessions:") == [], r2.stdout

        p3.exit()
        r3 = _ss(X, cmd)
        ended = _lines(r3.stdout, "ended_sessions:")
        assert len(ended) == 1 and "pointer-unresolved=1" in ended[0], r3.stdout + r3.stderr
        r4 = _ss(X, cmd)
        assert _lines(r4.stdout, "ended_sessions:") == [], r4.stdout

        from refmatrix import handoff
        anomalies = " ".join(handoff.session_pointer_anomalies(X))
        assert "pointer-unresolved x2" in anomalies, anomalies     # consumption is SessionStart's only
    finally:
        p2.kill()
        p3.kill()


def test_ac4b_ix_consumed_entries_pruned_past_the_24h_window(X, ghome):
    """AC-4b (ix) pruning leg (round-9 #s9-2): a `consumed` entry whose `t_max` is 25 h old is
    gone after the next run, and that owner's rows (also 25 h old) are not printed again."""
    cmd = _ss_cmd(X)
    from refmatrix import stm
    assert hasattr(stm, "_append_error_rows"), "D8: the ONE locked writer is not built"
    dead = h.reaped_pid()
    old = time.time() - 25 * 3600
    _pdir(ghome).mkdir(parents=True, exist_ok=True)
    assert stm._append_error_rows([{"t": old, "reason": "pointer-unresolved", "root": str(X),
                                    "owner": dead, "owner_start": "1.000000"}]) is True
    _root_file(ghome, X).write_text(json.dumps(
        {"root": str(X), "consumed": [[dead, "1.000000", old]]}))
    r = _ss(X, cmd)
    assert _lines(r.stdout, "ended_sessions:") == [], r.stdout
    rf = json.loads(_root_file(ghome, X).read_text())
    assert all(e[0] != dead for e in rf["consumed"]), rf


def test_ac4b_ix_lookup_unavailable_skips_every_liveness_decision(X, ghome, monkeypatch):
    """AC-4b (ix) lookup-unavailable leg (round-9 #m9-1; round-11 #m11-2). With
    `stm._proc_info` -> None for every pid (in process), the SessionStart run prints
    `ended_sessions skipped`, `own rows skipped` and, with a legacy log present, `migration
    skipped`, each `... process lookup unavailable`; the legacy file, the owner's watermark
    and the per-root file are unchanged, and a LIVE owner's row is not consumed."""
    _ss_cmd(X)
    from refmatrix import stm
    from refmatrix.cli import main
    live = h.spawn_rmx_named_helper()
    try:
        assert stm.record_pointer_error("pointer-unresolved", root=X, owner=live.pid) is True
        legacy = X / "stm" / "by-pid" / "_errors.jsonl"
        legacy.parent.mkdir(parents=True, exist_ok=True)
        legacy.write_text(json.dumps({"t": time.time() - 60, "reason": "no-owner"}) + "\n")
        own_wm = _pdir(ghome) / f"_errors.seen.{os.getpid()}"
        own_wm.write_text(json.dumps({"pid_start": _start(os.getpid()), "t": 0.0}))
        rootf = _root_file(ghome, X)
        rootf.write_text(json.dumps({"root": str(X), "consumed": []}))
        before = {p: p.read_bytes() for p in (legacy, own_wm, rootf)}

        monkeypatch.setenv("CLAUDE_PID", str(os.getpid()))
        monkeypatch.setattr(stm, "_proc_info", lambda pid: None)       # registered mock
        env = {"session_id": "sess-P1", "source": "startup", "hook_event_name": "SessionStart"}
        r = CliRunner().invoke(main, ["focus", "hook", "--event", "session-start"],
                               input=json.dumps(env))
        out = r.output
        assert "ended_sessions skipped: process lookup unavailable" in out, out
        assert "own rows skipped: process lookup unavailable" in out, out
        assert "migration skipped: process lookup unavailable" in out, out
        assert "Traceback" not in out and not isinstance(r.exception, TypeError), out
        for p, b in before.items():
            assert p.read_bytes() == b, f"{p} changed with the lookup unavailable"
        assert not list(legacy.parent.glob("_errors.migrating.*")), "claimed without identity"
    finally:
        live.kill()
        live.wait(timeout=30)


# ---- (x) one writer, concurrent -------------------------------------------------------------

_WRITER = r'''
import sys
from pathlib import Path
from refmatrix import stm
root, owner, n, tag = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
bad = 0
for i in range(n):
    if not stm.record_pointer_error("pointer-unresolved", root=Path(root), owner=owner,
                                    seq=f"{tag}-{i}", pad="x" * 120):
        bad += 1
print("FAILED", bad, flush=True)
'''


def test_ac4b_x_two_writers_lose_no_append_and_no_count(X, ghome):
    """AC-4b (x) (round-8 #nm-2; round-9 #m9-3). Two processes x 2,000 rows through
    `record_pointer_error` (~1.2 MB against 256 KiB: several halvings, so earlier
    `errors-truncated` rows are themselves dropped). Non-truncation rows + sum(`dropped`) over
    the truncation rows still present == 4,000; per root over `dropped_by_root` == 2,000 each;
    every line parses."""
    from refmatrix import stm
    assert hasattr(stm, "_errors_locked") and hasattr(stm, "_append_error_rows"), (
        "D8: the ONE locked writer (_errors_locked + _append_error_rows) is not built")
    Y = X.parent / "y" / ".refmatrix"
    procs = [subprocess.Popen([sys.executable, "-c", _WRITER, str(r), str(os.getpid()), "2000",
                               tag], env=h.clean_env(), stdout=subprocess.PIPE, text=True)
             for r, tag in ((X, "a"), (Y, "b"))]
    outs = [p.communicate(timeout=180)[0] for p in procs]
    assert all(p.returncode == 0 for p in procs), outs
    assert all(o.strip() == "FAILED 0" for o in outs), outs
    lines = [l for l in _log(ghome).read_text().splitlines() if l.strip()]
    rows = [json.loads(l) for l in lines]                         # every line parses
    assert all(isinstance(r, dict) for r in rows)
    trunc = [r for r in rows if r.get("reason") == "errors-truncated"]
    plain = [r for r in rows if r.get("reason") != "errors-truncated"]
    assert trunc, "no errors-truncated row: the file never halved (fixture vacuous)"
    dropped = sum(int(t["dropped"]) for t in trunc)
    avg = sum(len(l) + 1 for l in lines) / len(lines)
    per_half = (stm._ERRORS_MAX_BYTES / 2) / avg
    assert dropped >= 3 * per_half * 0.8, ("fewer than three halvings", dropped, per_half)
    assert len(plain) + dropped == 4000, (len(plain), dropped)
    for r in (X, Y):
        kept = sum(1 for p in plain if p.get("root") == str(r))
        lost = sum(int(t.get("dropped_by_root", {}).get(str(r), 0)) for t in trunc)
        assert kept + lost == 2000, (str(r), kept, lost)


def test_ac4b_x_news_leg_unseen_dropped_is_never_reported_twice(X, ghome):
    """AC-4b (x) news leg (round-10 #m10-3). After the first halving the owner's SessionStart
    surfaces truncation row T1 (its watermark passes t1); when a later halving drops T1, the new
    truncation row's `unseen_dropped["<pid>:<start>"]` equals the owned rows removed with `t`
    above the watermark (recounted here) and does NOT include T1's count, while `dropped`
    rolls T1's `dropped` up."""
    cmd = _ss_cmd(X)
    from refmatrix import stm
    assert hasattr(stm, "_append_error_rows"), "D8: the ONE locked writer is not built"
    pid = os.getpid()
    key = f"{pid}:{_start(pid)}"
    n = 0

    def write():
        nonlocal n
        n += 1
        assert stm.record_pointer_error("pointer-unresolved", root=X, owner=pid,
                                        seq=n, pad="y" * 2000) is True

    def file_lines():
        return [l for l in _log(ghome).read_text().splitlines() if l.strip()]

    t1 = None
    for _ in range(3000):
        write()
        tr = [json.loads(l) for l in file_lines() if '"errors-truncated"' in l]
        if tr:
            t1 = tr[0]
            break
    assert t1 is not None, "the file never halved"
    assert t1["unseen_dropped"].get(key, 0) > 0, t1
    r = _ss(X, cmd)
    assert "errors-truncated" in r.stdout, r.stdout + r.stderr
    w = json.loads((_pdir(ghome) / f"_errors.seen.{pid}").read_text())["t"]
    assert w >= t1["t"]
    t1_line = json.dumps(t1, sort_keys=True)
    for _ in range(3000):
        halves = _log(ghome).stat().st_size > stm._ERRORS_MAX_BYTES
        old = file_lines()
        write()
        if not halves:
            continue
        new = file_lines()
        new_set = set(new)
        removed = [json.loads(l) for l in old if l not in new_set]
        added = [json.loads(l) for l in new if l not in set(old)]
        tn = [a for a in added if a.get("reason") == "errors-truncated"]
        assert len(tn) == 1, added
        tn = tn[0]
        if any(json.dumps(x, sort_keys=True) == t1_line for x in removed):
            plain = [x for x in removed if x.get("reason") != "errors-truncated"]
            rtr = [x for x in removed if x.get("reason") == "errors-truncated"]
            exp_unseen = (sum(1 for x in plain if x.get("owner") == pid and x["t"] > w)
                          + sum(int(x.get("unseen_dropped", {}).get(key, 0))
                                for x in rtr if x["t"] > w))
            assert tn["unseen_dropped"].get(key, 0) == exp_unseen, (tn, exp_unseen, t1)
            assert tn["dropped"] == len(plain) + sum(int(x["dropped"]) for x in rtr), tn
            return
    pytest.fail("T1 was never dropped by a later halving")


# ---- (xi) migration claimed once ------------------------------------------------------------

def _legacy(X: Path, lines: list[str], *, age_s: float) -> Path:
    p = X / "stm" / "by-pid" / "_errors.jsonl"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("".join(l + "\n" for l in lines))
    t = time.time() - age_s
    os.utime(p, (t, t))
    return p


def _migrated(g: Path, X: Path) -> list[dict]:
    return [r for r in _rows(g) if r.get("migrated_from")
            and str(r["migrated_from"]).endswith("stm/by-pid/_errors.jsonl")
            and r.get("root") == str(X)]


def test_ac4b_xi_two_concurrent_runs_migrate_once(X, ghome, tmp_path):
    """AC-4b (xi) (round-8 #nm-2; round-9 #m9-4): the legacy log is one DAY old (an mtime
    adoption rule would take the live claim); two SessionStart runs released together by a
    barrier file migrate exactly two rows between them, exactly one prints `migrated=2`.
    Tolerance stated: the other prints `migrate-claim-lost=1` when it saw the legacy file
    before the winner's claim rename; one that starts after the rename sees no legacy file
    and prints neither (the barrier makes overlap likely, not certain)."""
    cmd = _ss_cmd(X)
    now = time.time()
    _legacy(X, [json.dumps({"t": now - 3600, "reason": "pointer-unresolved", "owner": 1}),
                json.dumps({"t": now - 7200, "reason": "no-owner"})], age_s=86400)
    barrier = tmp_path / "go"
    wrapped = f'while [ ! -e "{barrier}" ]; do sleep 0.005; done; {cmd}'
    procs = []
    for i in range(2):
        env = h.rmx_env(X, CLAUDE_PID=str(os.getpid()))
        p = subprocess.Popen(["/bin/bash", "-c", wrapped], env=env, cwd=str(X.parent),
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, text=True)
        p.stdin.write(json.dumps({"session_id": f"sess-{i}", "source": "startup",
                                  "hook_event_name": "SessionStart"}))
        p.stdin.close()
        procs.append(p)
    barrier.touch()
    outs = []
    for p in procs:
        p.wait(timeout=120)
        outs.append(p.stdout.read() + p.stderr.read())
    assert len(_migrated(ghome, X)) == 2, (_rows(ghome), outs)
    assert {r["t"] for r in _migrated(ghome, X)} == {now - 3600, now - 7200}
    winners = [o for o in outs if "migrated=2" in o]
    assert len(winners) == 1, outs
    loser = outs[1 - outs.index(winners[0])]
    assert "migrated=" not in loser or "migrated=0" in loser, loser
    assert (X / "stm" / "by-pid" / "_errors.migrated.jsonl").exists()


def test_ac4b_xi_absent_global_root_leaves_the_claim_then_a_dead_claim_is_adopted(X, ghome):
    """AC-4b (xi): with the global store root absent a run appends nothing, leaves
    `_errors.migrating.<pid>.<token>.jsonl` (no `.migrated`) and prints `migration
    incomplete`; once the root exists the next run adopts that claim (its pid is dead) and
    migrates both rows."""
    cmd = _ss_cmd(X)
    now = time.time()
    _legacy(X, [json.dumps({"t": now - 3600, "reason": "pointer-unresolved", "owner": 1}),
                json.dumps({"t": now - 7200, "reason": "no-owner"})], age_s=86400)
    g2 = X.parent / "gh2" / ".refmatrix"
    r1 = _ss(X, cmd, RMX_HOME=str(g2))
    bp = X / "stm" / "by-pid"
    claims = list(bp.glob("_errors.migrating.*.jsonl"))
    assert len(claims) == 1, (list(bp.iterdir()), r1.stdout, r1.stderr)
    assert not (bp / "_errors.migrated.jsonl").exists()
    assert "migration incomplete" in r1.stderr, r1.stderr
    assert not _log(g2).exists()
    g2.mkdir(parents=True)
    r2 = _ss(X, cmd, RMX_HOME=str(g2))
    assert len(_migrated(g2, X)) == 2, (_rows(g2), r2.stdout, r2.stderr)
    assert "migrated=2" in r2.stdout, r2.stdout
    assert not list(bp.glob("_errors.migrating.*.jsonl"))
    assert (bp / "_errors.migrated.jsonl").exists()


def test_ac4b_xi_a_live_claimants_claim_is_not_adopted(X, ghome):
    """AC-4b (xi): a claim file named with the pid and start token of a LIVE helper process
    is left alone: not renamed, not migrated."""
    cmd = _ss_cmd(X)
    live = h.spawn_rmx_named_helper()
    try:
        token = hashlib.sha1(_start(live.pid).encode()).hexdigest()[:8]
        bp = X / "stm" / "by-pid"
        bp.mkdir(parents=True, exist_ok=True)
        claim = bp / f"_errors.migrating.{live.pid}.{token}.jsonl"
        body = json.dumps({"t": time.time() - 60, "reason": "no-owner"}) + "\n"
        claim.write_text(body)
        r = _ss(X, cmd)
        assert claim.exists() and claim.read_text() == body, (list(bp.iterdir()), r.stdout)
        assert _migrated(ghome, X) == [], _rows(ghome)
        assert "migrated=1" not in r.stdout, r.stdout
    finally:
        live.kill()
        live.wait(timeout=30)


def test_ac4b_xi_legacy_unreadable_row_migrates_once(X, ghome):
    """AC-4b (xi) (round-9 #m9-4): the `legacy-unreadable` row's `t` is the legacy file's
    mtime, so a repeated run (the legacy name restored with the same mtime, as after an
    interruption) does not append it again."""
    cmd = _ss_cmd(X)
    p = _legacy(X, [json.dumps({"t": time.time() - 3600, "reason": "no-owner"}), "not json"],
                age_s=7200)
    m = p.stat().st_mtime
    r1 = _ss(X, cmd)
    unr = [r for r in _rows(ghome) if r.get("reason") == "legacy-unreadable"
           and r.get("root") == str(X)]
    assert len(unr) == 1 and unr[0].get("n") == 1, (_rows(ghome), r1.stdout, r1.stderr)
    assert abs(float(unr[0]["t"]) - m) < 1.0, (unr, m)
    done = p.parent / "_errors.migrated.jsonl"
    assert done.exists()
    p.write_text(done.read_text())
    os.utime(p, (m, m))
    r2 = _ss(X, cmd)
    unr = [r for r in _rows(ghome) if r.get("reason") == "legacy-unreadable"
           and r.get("root") == str(X)]
    assert len(unr) == 1, (_rows(ghome), r2.stdout, r2.stderr)
    assert sum(1 for r in _migrated(ghome, X) if r.get("reason") == "no-owner") == 1


# ---- (xii) AST bypass checks ----------------------------------------------------------------

def _func_stack_walk(tree):
    """Yield (node, innermost enclosing function name or None)."""
    def rec(node, fn):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                yield child, fn
                yield from rec(child, child.name)
            else:
                yield child, fn
                yield from rec(child, fn)
    yield from rec(tree, None)


def _call_name(call: ast.Call) -> str | None:
    f = call.func
    if isinstance(f, ast.Name):
        return f.id
    if isinstance(f, ast.Attribute):
        return f.attr
    return None


_ERR_PATH_CALLS = {"errors_log_path", "pointer_dir"}


def _tainted_expr(e, tainted: set) -> bool:
    for n in ast.walk(e):
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and "_errors" in n.value:
            return True
        if isinstance(n, ast.Call) and _call_name(n) in _ERR_PATH_CALLS:
            return True
        if isinstance(n, ast.Name) and n.id in tainted:
            return True
    return False


def _function_taint(fn_node) -> set:
    tainted: set = set()
    assigns = [n for n in ast.walk(fn_node)
               if isinstance(n, (ast.Assign, ast.AnnAssign, ast.withitem))]
    for _ in range(4):                       # fixed point over chained assignments
        for a in assigns:
            if isinstance(a, ast.withitem):
                val, tgts = a.context_expr, [a.optional_vars] if a.optional_vars else []
            else:
                val = a.value
                tgts = a.targets if isinstance(a, ast.Assign) else [a.target]
            if val is None or not _tainted_expr(val, tainted):
                continue
            for t in tgts:
                if isinstance(t, ast.Name):
                    tainted.add(t.id)
    return tainted


def _mode_writes(call: ast.Call, pos: int) -> bool:
    mode = None
    if len(call.args) > pos:
        mode = call.args[pos]
    for kw in call.keywords:
        if kw.arg == "mode":
            mode = kw.value
    return (isinstance(mode, ast.Constant) and isinstance(mode.value, str)
            and any(c in mode.value for c in "wax"))


def errors_write_sites(path: Path) -> list[tuple[str, str | None, int]]:
    """D8's list: every WRITE operation whose path expression holds an `_errors` constant or
    derives from `errors_log_path()` / `pointer_dir()` -- `open(...)`/`.open(...)` with a
    w/a/x mode, `.write_text`, `.write_bytes`, `.unlink`, `os.replace`, `os.rename`, and the
    Path `.replace`/`.rename` method on such a path. Docstrings and messages are not writes."""
    tree = ast.parse(path.read_text())
    taint_by_fn: dict = {None: _function_taint(tree)}
    out = []
    for node, fn in _func_stack_walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            taint_by_fn[node.name] = _function_taint(node)
            continue
        if not isinstance(node, ast.Call):
            continue
        tainted = taint_by_fn.get(fn, set())
        f = node.func
        target = None
        if isinstance(f, ast.Name) and f.id == "open" and node.args and _mode_writes(node, 1):
            target = [node.args[0]]
        elif isinstance(f, ast.Attribute):
            recv_is_os = isinstance(f.value, ast.Name) and f.value.id == "os"
            if recv_is_os and f.attr in ("replace", "rename"):
                target = list(node.args[:2])
            elif f.attr == "open" and _mode_writes(node, 0):
                target = [f.value]
            elif f.attr in ("write_text", "write_bytes", "unlink", "replace", "rename"):
                target = [f.value] + (list(node.args[:1]) if f.attr in ("replace", "rename")
                                      else [])
        if target and any(_tainted_expr(t, tainted) for t in target):
            out.append((path.name, fn, node.lineno))
    return out


_ALLOWED_EXACT = {"_errors_locked", "_append_error_rows"}
_ALLOWED_PATTERN = re.compile(r"(watermark|consumed|migrat|prune)")


def _write_allowed(module: str, fn: str | None) -> bool:
    """D8's allow-list. The spec names `_errors_locked` and `_append_error_rows` and describes
    the rest by role (the watermark and `consumed` advance, the migration, D7's prune) without
    names; those are matched by role words in the function name, in `stm.py` only."""
    return module == "stm.py" and fn is not None and (
        fn in _ALLOWED_EXACT or bool(_ALLOWED_PATTERN.search(fn)))


def errors_path_joins(path: Path) -> list[tuple[str, str | None, int]]:
    """A path join of the literal `_errors.jsonl` (`/`, `os.path.join`, `.joinpath`)."""
    tree = ast.parse(path.read_text())
    out = []

    def lit(e):
        return isinstance(e, ast.Constant) and isinstance(e.value, str) and \
            "_errors.jsonl" in e.value
    for node, fn in _func_stack_walk(tree):
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div) and lit(node.right):
            out.append((path.name, fn, node.lineno))
        elif isinstance(node, ast.Call) and _call_name(node) in ("join", "joinpath") and \
                any(lit(a) for a in node.args):
            out.append((path.name, fn, node.lineno))
    return out


def _src_modules():
    return sorted(SRC_PKG.rglob("*.py"))


@pytest.mark.repo_guard("code")
def test_ac4b_xii_a_every_errors_write_sits_in_the_allow_listed_stm_functions():
    """AC-4b (xii)(a) (round-8 #nm-2; round-9 #m9-2). RED at HEAD: the halving's `write_text`
    and the append's `open("a")` sit in `record_pointer_error`, outside any `_errors_locked`.
    Second check (in the same assertion): no module outside `stm.py` joins `_errors.jsonl` onto
    a path (handoff takes it from `errors_log_path()`)."""
    bad = []
    for p in _src_modules():
        for mod, fn, line in errors_write_sites(p):
            if not _write_allowed(mod, fn):
                bad.append(f"{p.relative_to(h.SRC)}:{line} in {fn}")
    joins = [f"{p.relative_to(h.SRC)}:{line} in {fn}" for p in _src_modules()
             if p.name != "stm.py" for _m, fn, line in errors_path_joins(p)]
    assert (bad, joins) == ([], []), {"writes outside the allow-list": bad,
                                      "_errors.jsonl joined outside stm.py": joins}


def test_ac4b_xii_a_control_the_write_scan_reports_a_planted_bypass(tmp_path):
    """AC-4b (xii)(a) non-vacuity control: a planted `open(pointer_dir() / "_errors.jsonl",
    "a")` is reported (and a join of the literal is reported by the second check). Passes at
    HEAD by design: the scanner is test code; this proves the RED scan above can fail."""
    f = tmp_path / "planted.py"
    f.write_text(textwrap.dedent('''
        def sneaky():
            with open(pointer_dir() / "_errors.jsonl", "a") as fh:
                fh.write("x")

        def reader():
            return open(errors_log_path()).read()     # a read: not listed
    '''))
    sites = errors_write_sites(f)
    assert [(fn, ln) for _m, fn, ln in sites] == [("sneaky", 3)], sites
    assert not _write_allowed("planted.py", "sneaky")
    assert [fn for _m, fn, _l in errors_path_joins(f)] == ["sneaky"]


def callers_of(name: str, files) -> set:
    """Functions (bare names in stm.py, `module.func` elsewhere) that call `name(`."""
    out = set()
    for p in files:
        tree = ast.parse(p.read_text())
        for node, fn in _func_stack_walk(tree):
            if isinstance(node, ast.Call) and _call_name(node) == name:
                label = fn if p.name == "stm.py" else f"{p.stem}.{fn}"
                out.add(label)
    return out


@pytest.mark.repo_guard("code")
def test_ac4b_xii_b_liveness_and_identity_have_one_accessor_each():
    """AC-4b (xii)(b) (round-9 #m9-1; round-10 #m10-2). Callers of `_proc_start(` ==
    {owner_alive, liveness_available, proc_identity}; callers of `_proc_info(` ==
    {_proc_start, owner_lookup}. RED at HEAD: `owner_alive` does not exist and
    `read_pid_pointer` / `write_pid_pointer` call `_proc_start` themselves."""
    files = _src_modules()
    got = (callers_of("_proc_start", files), callers_of("_proc_info", files))
    assert got == ({"owner_alive", "liveness_available", "proc_identity"},
                   {"_proc_start", "owner_lookup"}), got


def test_ac4b_xii_b_control_a_planted_private_liveness_check_is_reported(tmp_path):
    """AC-4b (xii)(b) non-vacuity control (passes at HEAD by design: scanner is test code)."""
    f = tmp_path / "stm.py"
    f.write_text("def prune_mine(pid, s):\n    return _proc_start(pid) == s\n")
    assert callers_of("_proc_start", [f]) == {"prune_mine"}


def _stdin_derived(e) -> bool:
    for n in ast.walk(e):
        if isinstance(n, ast.Attribute) and n.attr == "stdin":
            return True
        if isinstance(n, ast.Name) and "stdin" in n.id:
            return True
        if isinstance(n, ast.Call) and "stdin" in (_call_name(n) or ""):
            return True
    return False


def stdin_json_parses(path: Path) -> list[tuple[str, str | None, int]]:
    """Every `json.load(<stdin>)` / `json.loads(<stdin read>)`: the argument is a stdin
    expression, or a name assigned in the same function from one (`raw = sys.stdin.read()`,
    `raw = _read_stdin_text()`)."""
    tree = ast.parse(path.read_text())
    stdin_names: dict = {}
    for node, fn in _func_stack_walk(tree):
        if isinstance(node, ast.Assign) and _stdin_derived(node.value):
            for t in node.targets:
                if isinstance(t, ast.Name):
                    stdin_names.setdefault(fn, set()).add(t.id)
    out = []
    for node, fn in _func_stack_walk(tree):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and isinstance(node.func.value, ast.Name) and node.func.value.id == "json"
                and node.func.attr in ("load", "loads") and node.args):
            continue
        a = node.args[0]
        if _stdin_derived(a) or (isinstance(a, ast.Name) and a.id in stdin_names.get(fn, ())):
            out.append((path.name, fn, node.lineno))
    return out


def prompt_reads(path: Path) -> set:
    """`.get("prompt")` / `["prompt"]` sites as (file, function)."""
    tree = ast.parse(path.read_text())
    out = set()
    for node, fn in _func_stack_walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and \
                node.func.attr == "get" and node.args and \
                isinstance(node.args[0], ast.Constant) and node.args[0].value == "prompt":
            out.add((path.name, fn))
        elif isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Constant) and \
                node.slice.value == "prompt":
            out.add((path.name, fn))
    return out


# The reviewed list of `prompt` reads in cli.py / scan.py that are NOT on a stdin envelope.
# Read at HEAD d4bf001 there are exactly two prompt reads and BOTH are on a stdin envelope, so
# both must move into `stm.read_hook_envelope` / `HookEnvelope.prompt` (D9) and this list is
# empty:
#   cli.py focus_hook      `d.get("prompt")`   -- the UserPromptSubmit envelope (input branch)
#   cli.py _resolve_query  `env.get("prompt")` -- the `--stdin-json` / `{`-prefixed envelope
# (scan.read_stdin_prompt reads the four keys through a loop variable, so it is caught by the
# "user_prompt" constant check and the stdin-parse check instead.) A new private prompt read
# fails here until it is reviewed and added with its reason.
KEPT_PROMPT_READS: set = set()

# The reviewed list of stdin JSON parses in cli/ and scan.py that are NOT a hook envelope, as
# (file, function), each with its reason. A new private stdin parse fails the guard below until it
# is reviewed and added here.
#   verb_cmds.py verb_run -- `rmx verb run` reads a verb request (`{"args": {...}}`) on stdin,
#       the call the mod makes (task 24.2 R11, since 2863a2f9); no hook envelope reaches it, so
#       `stm.read_hook_envelope` is the wrong reader (bug-539).
KEPT_STDIN_PARSES: set = {("verb_cmds.py", "verb_run")}


@pytest.mark.repo_guard("code")
def test_ac4b_xii_c_one_hook_envelope_reader():
    """AC-4b (xii)(c) (round-8 #nm-4; round-9 #s9-4). RED at HEAD: `cli.focus_hook`,
    `cli._resolve_query` and `scan.read_stdin_prompt` parse their own envelopes; scan.py holds
    the constant "user_prompt"; the two prompt reads above are private. A reviewed non-envelope
    parse (`KEPT_STDIN_PARSES`) is exempt by (file, function) only, never by file."""
    files = [*sorted((SRC_PKG / "cli").glob("*.py")), SRC_PKG / "scan.py"]
    found = [s for f in files for s in stdin_json_parses(f) if s[1] != "read_hook_envelope"]
    assert KEPT_STDIN_PARSES <= {(m, fn) for m, fn, _ln in found}, (
        "stale KEPT_STDIN_PARSES entry (the parse is gone; drop it)",
        sorted(KEPT_STDIN_PARSES - {(m, fn) for m, fn, _ln in found}))
    parses = [s for s in found if (s[0], s[1]) not in KEPT_STDIN_PARSES]
    user_prompt = sorted(
        f"{p.relative_to(h.SRC)}:{n.lineno}" for p in _src_modules() if p.name != "stm.py"
        for n in ast.walk(ast.parse(p.read_text()))
        if isinstance(n, ast.Constant) and n.value == "user_prompt")
    reads = set().union(*(prompt_reads(f) for f in files))
    assert (parses, user_prompt, reads) == ([], [], KEPT_PROMPT_READS), {
        "private stdin envelope parses": parses, "user_prompt outside stm.py": user_prompt,
        "prompt reads != reviewed list": sorted(reads ^ KEPT_PROMPT_READS)}


def test_ac4b_xii_c_control_a_planted_stdin_parse_is_reported(tmp_path):
    """AC-4b (xii)(c) non-vacuity control (passes at HEAD by design: scanner is test code)."""
    f = tmp_path / "planted.py"
    f.write_text(textwrap.dedent('''
        import json, sys
        def hook():
            return json.loads(sys.stdin.read())
        def hook2():
            raw = sys.stdin.read()
            env = json.loads(raw)
            return env.get("prompt")
    '''))
    assert [(fn, ln) for _m, fn, ln in stdin_json_parses(f)] == [("hook", 4), ("hook2", 7)]
    assert prompt_reads(f) == {("planted.py", "hook2")}
