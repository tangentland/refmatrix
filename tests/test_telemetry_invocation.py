"""`query.log` learns WHO asked — hook, human, MCP, or the machine itself.

RED first for task 9.1 (plan-9). `telemetry.invocation_source()` has existed and
been correct since the hook work; it is written into `cli.log` and was simply
never written into `query.log`. The cost of that omission is on record: the
`brief/unanswered` confound gate named this field as the cheapest signal that
would separate a question ASKED from a pattern GREPPED, and could not use it,
because 174 of 465 zero-result rows came from an always-on hook firing on "yes"
and "go" and nothing on the row said so.

Two things these tests pin that are easy to get wrong:

  * **`invocation` is not `source`.** `query.log`'s `source` already means the
    SURFACE (`scan-prompt`, `grep-replica`); `cli.log`'s `source` means the
    FORM. Overloading one name across two logs makes every later join wrong in
    a way no test would catch.
  * **Old rows still read.** 2,527 records predate the field. A reader that
    assumes it destroys the only baseline this work has.
"""
from __future__ import annotations

import json

import pytest

from refmatrix import telemetry
from refmatrix.store import Store


@pytest.fixture
def store(tmp_path):
    s = Store(tmp_path / ".refmatrix")
    s.init()
    yield s
    s.close()


def _rows(store) -> list[dict]:
    p = store.root / telemetry.LOG_NAME
    return [json.loads(l) for l in p.read_text().splitlines() if l.strip()]


def _emit(store, *, kind="scan", body="a prompt", source="scan-prompt",
          cardinality=1):
    with telemetry.log_query(store, kind=kind, body=body, source=source) as t:
        t.cardinality = cardinality


# ── the field ──────────────────────────────────────────────────────────────

def test_a_hook_sourced_query_is_recorded_as_a_hook(store, monkeypatch):
    monkeypatch.setenv("RMX_INVOCATION_SOURCE", "hook")
    _emit(store)
    assert _rows(store)[-1]["invocation"] == "hook"


def test_an_unhinted_non_tty_query_is_recorded_as_unknown(store, monkeypatch):
    monkeypatch.delenv("RMX_INVOCATION_SOURCE", raising=False)
    # Task 21.1 R2: `CLAUDECODE` is the agent signal (`agent` outranks the tty / `unknown`
    # legs), and the suite inherits it from its own runner. "Unhinted" means no signal at all.
    monkeypatch.delenv("CLAUDECODE", raising=False)
    _emit(store)
    assert _rows(store)[-1]["invocation"] == "unknown"


def test_an_unrecognised_value_is_not_written_through(store, monkeypatch):
    """A typo in a hook template must not create a new category silently."""
    monkeypatch.setenv("RMX_INVOCATION_SOURCE", "hoook")
    _emit(store)
    assert _rows(store)[-1]["invocation"] == "unknown"


def test_invocation_and_source_are_different_keys_on_the_same_record(store,
                                                                     monkeypatch):
    """`source` stays the SURFACE. Overloading it would break every join."""
    monkeypatch.setenv("RMX_INVOCATION_SOURCE", "hook")
    _emit(store, source="scan-prompt")
    row = _rows(store)[-1]
    assert row["source"] == "scan-prompt"
    assert row["invocation"] == "hook"
    assert row["source"] != row["invocation"]


def test_every_recognised_form_round_trips(store, monkeypatch):
    for form in telemetry.INVOCATION_SOURCES:
        if form == "unknown":
            continue
        monkeypatch.setenv("RMX_INVOCATION_SOURCE", form)
        _emit(store, body=f"q for {form}")
    got = [r["invocation"] for r in _rows(store)]
    assert got == [f for f in telemetry.INVOCATION_SOURCES if f != "unknown"]


# ── the summary ────────────────────────────────────────────────────────────

def test_summarize_partitions_the_row_set_by_invocation(store, monkeypatch):
    for form, n in (("hook", 3), ("interactive", 2)):
        monkeypatch.setenv("RMX_INVOCATION_SOURCE", form)
        for i in range(n):
            _emit(store, body=f"{form}-{i}")
    s = telemetry.summarize(store)
    assert s["by_invocation"] == {"hook": 3, "interactive": 2}
    assert sum(s["by_invocation"].values()) == s["total"]


def test_zero_results_can_be_sliced_by_invocation(store, monkeypatch):
    """The exact slice the failed brief/unanswered gate needed: which misses
    came from a human asking, and which from a hook firing on 'yes'."""
    monkeypatch.setenv("RMX_INVOCATION_SOURCE", "hook")
    _emit(store, body="yes", cardinality=0)
    _emit(store, body="go", cardinality=0)
    monkeypatch.setenv("RMX_INVOCATION_SOURCE", "interactive")
    _emit(store, body="slot rotation catalog sync", cardinality=0)
    s = telemetry.summarize(store)
    assert s["zero_result_count"] == 3
    assert s["zero_by_invocation"] == {"hook": 2, "interactive": 1}


# ── the history ────────────────────────────────────────────────────────────

def test_a_legacy_record_without_the_field_reads_as_unknown(store):
    """2,527 rows predate this field. A reader that assumes it kills the
    baseline."""
    p = store.root / telemetry.LOG_NAME
    p.write_text(json.dumps({
        "ts": "2026-06-03T17:12:14", "kind": "scan", "body": "old row",
        "source": "scan-prompt", "cardinality": 0, "latency_ms": 12,
        "error": None,
    }) + "\n")
    s = telemetry.summarize(store)
    assert s["total"] == 1
    assert s["by_invocation"] == {"unknown": 1}
    assert s["zero_by_invocation"] == {"unknown": 1}


def test_a_mixed_legacy_and_new_log_is_summarised_without_raising(store,
                                                                  monkeypatch):
    p = store.root / telemetry.LOG_NAME
    p.write_text(json.dumps({
        "ts": "2026-06-03T17:12:14", "kind": "grep", "body": "old",
        "source": "grep-replica", "cardinality": 3, "latency_ms": 9,
        "error": None,
    }) + "\n")
    monkeypatch.setenv("RMX_INVOCATION_SOURCE", "hook")
    _emit(store, body="new")
    s = telemetry.summarize(store)
    assert s["total"] == 2
    assert s["by_invocation"] == {"unknown": 1, "hook": 1}


# ── the rule that telemetry never breaks the command ───────────────────────

def test_a_failing_classifier_does_not_break_the_query(store, monkeypatch):
    """These logs are diagnostics, not memory. A counting failure must never
    fail the command it describes."""
    def boom():
        raise RuntimeError("classifier exploded")

    monkeypatch.setattr(telemetry, "invocation_source", boom)
    _emit(store)                       # must not raise
    rows = _rows(store)
    assert rows, "the record should still be written"
    assert rows[-1]["invocation"] == "unknown"


# ---- task 24.2a (R1, R9): the "mod" invocation, the caller's form, the recall trigger -----------

def test_invocation_source_is_the_callers_and_mod_is_a_source(monkeypatch):
    """R1: `INVOCATION_SOURCES` gains "mod"; `invocation_source()` returns `CALLER.invocation`
    when set, ahead of `$RMX_INVOCATION_SOURCE` (the host process has no hook env of its own),
    and the env wins again once the caller block ends."""
    from refmatrix import verbs
    assert "mod" in telemetry.INVOCATION_SOURCES
    monkeypatch.setenv("RMX_INVOCATION_SOURCE", "hook")
    with verbs.caller(session="S1", invocation="mod", in_host=True):
        assert telemetry.invocation_source() == "mod"
    assert telemetry.invocation_source() == "hook"


@pytest.mark.parametrize("trigger,expected", [("prompt", "prompt_recall"),
                                              ("session_start", "session_start")])
def test_the_recall_trigger_names_the_channel_before_any_inference(trigger, expected):
    """R9: `recall_channel(trigger=...)` reads the trigger FIRST: `prompt` is `prompt_recall` and
    `session_start` is `session_start`, for the "mod" invocation whose flags say nothing; with no
    trigger today's inference stands (a bare `--recent` hook is `precompact`, else `recall`).
    `precompact` has no trigger (no producer since C1)."""
    assert telemetry.recall_channel(session_start=False, stdin_json=False, recent=False,
                                    invocation="mod", trigger=trigger) == expected
    assert telemetry.recall_channel(session_start=False, stdin_json=False, recent=False,
                                    invocation="mod") == "recall"
    assert telemetry.recall_channel(session_start=False, stdin_json=False, recent=True,
                                    invocation="hook", trigger=None) == "precompact"


@pytest.mark.parametrize("as_mod", [False, True], ids=["control-no-caller", "mod-caller"])
def test_a_mod_callers_context_call_carries_its_session_and_invocation(monkeypatch, as_mod):
    """AC-1 (R1, R2). `control-no-caller` is the fixture's proof (it passes at HEAD by design: the
    same call with no caller writes a context row, delivers an item and resolves the session
    through the ladder, to S2 or S3, never S1). `mod-caller`:: through `rmx_context`, run in-process on a fixture store served by a real
    daemon, with `verbs.caller(session="S1", invocation="mod", in_host=True)` active,
    `$RMX_SESSION=S2` and a pid pointer naming S3: the call's query.log row and every
    recall-event row carry `session == "S1"` and `invocation == "mod"`. HEAD: the verb resolves
    through the pid ladder and `invocation_source()` reads the env, so the rows name S2 / S3 and
    not `mod`."""
    import os
    from pathlib import Path

    import rmx_sandbox

    from refmatrix import stm, verbs
    from refmatrix.ingest_gmd import ingest_gmd_paths
    from tests import task21_1_support as h
    root = rmx_sandbox.new_store_root(Path(os.environ["RMX_SANDBOX_ROOT"]))
    proj = root.parent
    s = Store(root)
    s.init()
    try:
        d = proj / "docs"
        d.mkdir()
        (d / "doc-0.md").write_text(
            '---\ngmd: "0.1"\nid: doc-0\ntitle: "D0"\ntags: [t]\n'
            'metadata: {node_type: memory, type: test/doc}\n---\n\n# D0 {#root}\n\n'
            "The widget_registry keeps every widget; see widget_registry for the table.\n",
            encoding="utf-8")
        ingest_gmd_paths(s, [d / "doc-0.md"], as_memory=True, memory_mtype_default="test/doc")
        cid = s.add_concept("widget_registry")
        ent = s.get_entity("memory", "doc-0")
        assert ent is not None, "fixture: no memory row doc-0"
        s.link("mentions", cid, ent.id)
        s.flush_fragments()
    finally:
        s.close()
    monkeypatch.setenv("REFMATRIX_ROOT", str(root))
    monkeypatch.setenv("RMX_SESSION", "S2")
    monkeypatch.setenv("CLAUDE_PID", str(os.getpid()))
    monkeypatch.delenv("RMX_INVOCATION_SOURCE", raising=False)
    stm.write_pid_pointer(os.getpid(), "S3", root=root)
    daemon = h.SandboxDaemon(root, RMX_NO_EMBED_WARMUP="1", RMX_RERANK="0")
    try:
        if as_mod:
            with verbs.caller(session="S1", invocation="mod", in_host=True):
                out = verbs.VERBS["rmx_context"].run(root, {"ref": "widget_registry"})
        else:
            out = verbs.VERBS["rmx_context"].run(root, {"ref": "widget_registry"})
    finally:
        daemon.stop()
        try:
            rows = [r for r in h.query_rows(root) if r.get("kind") == "context"]
            evs = h.events(root)
        finally:
            rmx_sandbox.remove_tree(proj)
    assert out, "fixture: the context call answered nothing"
    assert len(rows) == 1 and evs, (
        f"fixture: {len(rows)} context row(s) and {len(evs)} recall event(s) were written")
    if not as_mod:
        assert rows[0].get("session") != "S1" and rows[0].get("invocation") != "mod", rows
        return
    assert [(r.get("session"), r.get("invocation")) for r in rows] == [("S1", "mod")], rows
    assert {(e.get("session"), e.get("invocation")) for e in evs} == {("S1", "mod")}, evs
