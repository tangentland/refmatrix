"""plan-3 task 3.1 — recall semantics live in ONE verb, exercised on a real
store behind a real daemon (no monkeypatching the function under test).

2026-09-14: `--session-start` widening and the session/* exclusion existed
only in cli.py, so the MCP tool answered differently from the hook."""
from __future__ import annotations

import shutil
import tempfile
import time
from pathlib import Path

import pytest

from refmatrix import daemon as dm
from refmatrix import verbs
from refmatrix.store import Store

DAY = 86400.0


def _spawn(fresh_age: float):
    """A short-path tmp store with four memories at controlled ages, served by
    a spawned daemon: fresh (fresh_age), old (10d), older (20d, feedback), and
    a session/digest card (2d) that hook modes must hide."""
    base = Path(tempfile.mkdtemp(prefix="rmxv-"))
    root = base / "proj" / ".refmatrix"
    root.parent.mkdir()
    s = Store(root); s.init()
    now = time.time()
    rows = [("fresh", "project", fresh_age), ("old", "project", 10 * DAY),
            ("older", "feedback", 20 * DAY), ("digest", "session/digest", 2 * DAY)]
    for name, mtype, age in rows:
        s.add_memory(name=name, content=f"body of {name}", mtype=mtype)
        s._connect().execute("UPDATE entities SET created_at=? WHERE name=? AND kind='memory'",
                             [now - age, name])
    s.close()
    pid = dm.spawn_daemon_subprocess(root, watch_root=[])
    assert pid and dm.ping(root)
    return base, root


@pytest.fixture
def live():
    base, root = _spawn(1 * DAY)
    yield root
    dm.stop_daemon(root)
    shutil.rmtree(base, ignore_errors=True)


@pytest.fixture
def live_old():
    """Everything older than the 7d session-start window."""
    base, root = _spawn(8 * DAY)
    yield root
    dm.stop_daemon(root)
    shutil.rmtree(base, ignore_errors=True)


def _names(res):
    return [m["name"] for m in res["memories"]]


def test_session_start_uses_the_7d_window_and_hides_session_cards(live):
    res = verbs.memory_recall(live, session_start=True, k=5)
    assert _names(res) == ["fresh"]
    assert res["mode"] == "session-start" and res["widened"] is False


def test_session_start_widens_when_the_window_is_empty(live_old):
    res = verbs.memory_recall(live_old, session_start=True, k=5)
    assert res["widened"] is True
    assert _names(res) == ["fresh", "old", "older"]     # newest first, digest hidden


def test_explicit_since_is_honored_not_widened(live):
    res = verbs.memory_recall(live, recent=True, since="12h", k=5)
    assert _names(res) == [] and res["widened"] is False


def test_include_session_opts_back_in(live):
    res = verbs.memory_recall(live, session_start=True, k=5, include_session=True)
    assert set(_names(res)) == {"fresh", "digest"}


def test_recent_with_wide_window_returns_newest_first(live):
    res = verbs.memory_recall(live, recent=True, since="30d", k=5, include_session=True)
    assert _names(res) == ["fresh", "digest", "old", "older"]


def test_exclude_mtype_glob_applies(live):
    res = verbs.memory_recall(live, recent=True, since="30d", k=5, exclude_mtype=["feed*", "session/*"])
    assert _names(res) == ["fresh", "old"]


# ---- bug-325: the recall hooks deliver the live successor, not the superseded memory ------------
#
# M4 (2026-11-25): 4.7% of memory deliveries were superseded when delivered, 19.4% of queries that
# delivered memories carried one. Q88 = a (L254), with the lead's ruling on bsd-325 r1 S1 (the
# SessionStart hook is a hook entry point too): on the hook recalls a superseded memory is
# replaced by its live successor(s) (chains to the heads), deduplicated against the payload; an
# amended memory carries one `amended by:` line; a cycle is loud, once, and delivers the
# original; each substitution is in the call's `recall-events.jsonl` delivered row
# (`superseded`) and counted on its query.log row, as is a skipped check. Pull calls are
# unchanged. The store is GMD files with real `rel:` lines through the real bridge, served by a
# real sandbox daemon (or none: the SessionStart hook's replica fall-through), and the call is
# the GENERATED hook command.

from tests import task21_1_support as h  # noqa: E402

_SUP = h.B325_PROMPTS
h.mark_token(*_SUP.values())                       # live-log guard (bug-134)


@pytest.fixture(scope="module")
def supersede_store():
    """Embedded and served by a live sandbox daemon."""
    root, d = h.build_b325_store(embed=True)
    try:
        yield root
    finally:
        h.remove_b325_store(root, d)


@pytest.fixture(scope="module")
def supersede_replica():
    """The same memories, snapshotted, with its daemon STOPPED: the hooks read the replica."""
    root, d = h.build_b325_store(embed=False)
    d.stop()
    try:
        yield root
    finally:
        h.remove_b325_store(root, d)


@pytest.fixture
def _live_logs_untouched_here():
    snap = h.live_snapshot()
    yield
    h.assert_live_logs_unchanged(snap)


def _hook_recall(root, event: str, prompt: str = "", *, argv: str = ""):
    """The generated recall hook of `event` (UserPromptSubmit: per-prompt; SessionStart), with
    `argv` (a test-sized knob) appended: (pack text, stderr, the call's delivered events, the
    call's query.log row)."""
    needle = {"UserPromptSubmit": "memory recall --stdin-json",
              "SessionStart": "memory recall --session-start"}[event]
    cmd = h.generated_cmd(root, event, needle) + (f" {argv}" if argv else "")
    before_ev = h.line_count(root / "recall-events.jsonl")
    before_q = h.line_count(root / "query.log")
    env = {"session_id": "sess-b325", "prompt": prompt, "hook_event_name": event, "cwd": "",
           "transcript_path": ""}
    if event == "SessionStart":
        env["source"] = "resume"
    r = h.run_hook_bytes(cmd, root=root, envelope=env)
    err = r.stderr.decode("utf-8", "replace")
    assert r.returncode == 0, (r.returncode, err[-2000:])
    text = r.stdout.decode("utf-8")
    assert h.pack_rows(text), f"{event}: the hook delivered no memory: {text!r} {err[-1500:]}"
    evs = [e for e in h.events(root)[before_ev:] if e.get("stage") == "delivered"]
    rows = [q for q in h.query_rows(root)[before_q:] if q.get("kind") == "recall"]
    assert len(rows) == 1, rows
    return text, err, evs, rows[0]


# (case, the memory the recall retrieves, its live heads, superseded memories not delivered)
_RECALL_CASES = [
    ("plain", "b325_plain_old", ["b325_plain_new"], ["b325_plain_old"]),
    ("chain", "b325_chain_1", ["b325_chain_3"], ["b325_chain_1", "b325_chain_2"]),
    ("dup", "b325_dup_old", ["b325_dup_new"], ["b325_dup_old"]),
    ("fork", "b325_fork_old", ["b325_fork_a", "b325_fork_b"], ["b325_fork_old"]),
]


@pytest.mark.parametrize("case,retrieved,heads,gone", _RECALL_CASES,
                         ids=[c[0] for c in _RECALL_CASES])
def test_prompt_recall_hook_delivers_the_live_successor_of_a_superseded_memory(
        supersede_store, _live_logs_untouched_here, case, retrieved, heads, gone):
    """The superseded memory the recall found is not in the pack; each live head is, ONCE (a
    chain is followed to C; two successors are both delivered, bsd-325 r1 M2; a head already in
    the pack is not repeated); the delivered event for a head carries `superseded` = the memory
    retrieved (`dup`: the head was there on its own, the superseded one is only dropped)."""
    text, _err, evs, _row = _hook_recall(supersede_store, "UserPromptSubmit", _SUP[case])
    names = [r["name"] for r in h.pack_rows(text)]
    for g in gone:
        assert g not in names, f"{case}: superseded {g} delivered: {names}"
    for head in heads:
        assert names.count(head) == 1, f"{case}: {head} delivered {names.count(head)}x: {names}"
        sub = [e for e in evs if e.get("name") == head]
        assert len(sub) == 1, f"{case}: delivered events for {head}: {sub}"
        assert sub[0].get("superseded") == (None if case == "dup" else retrieved), sub[0]


def test_prompt_recall_hook_names_an_amendment_on_one_line(supersede_store,
                                                           _live_logs_untouched_here):
    """bug-325 #fix 3: an amended memory is still delivered, followed by ONE line naming its
    amendment by id."""
    text, _err, _evs, _row = _hook_recall(supersede_store, "UserPromptSubmit", _SUP["amend"])
    lines = text.splitlines()
    hook = [i for i, ln in enumerate(lines) if ln.startswith("- b325_amend_base ")]
    assert len(hook) == 1, f"amended memory not delivered once: {text!r}"
    assert lines[hook[0] + 1:hook[0] + 2] == ["  amended by: b325_amend_note"], \
        lines[hook[0]:hook[0] + 2]


def test_prompt_recall_hook_cycle_is_loud_once_and_delivers_the_originals(
        supersede_store, _live_logs_untouched_here):
    """bug-325 #fix 1: A supersedes B supersedes A. Both originals are delivered (never
    nothing), and the cycle is ONE stderr line however many of its members were retrieved."""
    text, err, _evs, row = _hook_recall(supersede_store, "UserPromptSubmit", _SUP["cycle"])
    names = [r["name"] for r in h.pack_rows(text)]
    assert {"b325_cycle_a", "b325_cycle_b"} <= set(names), names
    said = [ln for ln in err.splitlines() if "supersedes cycle among" in ln]
    assert said == ["# rmx: warning: supersedes cycle among b325_cycle_a, b325_cycle_b; "
                    "delivered the original (bug-325)"], err[-2000:]
    assert row.get("supersede_cycles") == 1, row


@pytest.mark.parametrize("served_by", ["daemon", "replica"])
def test_session_start_hook_delivers_the_live_successors(
        supersede_store, supersede_replica, _live_logs_untouched_here, served_by):
    """bsd-325 r1 S1 (the lead's ruling: SessionStart is a hook entry point): the 7-day window
    holds `b325_plain_old`, `b325_chain_1`, `b325_fork_old` and `b325_amend_base`; the hook
    delivers their live heads and the amended memory with its pointer, through the verb (daemon
    up) and through the CLI's replica fall-through (daemon down), and counts the three
    substitutions on its query.log row."""
    root = supersede_store if served_by == "daemon" else supersede_replica
    text, err, evs, row = _hook_recall(root, "SessionStart")
    if served_by == "replica":
        assert "reading the replica" in err, err[-1500:]
    names = [r["name"] for r in h.pack_rows(text)]
    assert sorted(names) == ["b325_amend_base", "b325_chain_3", "b325_fork_a", "b325_fork_b",
                             "b325_plain_new"], names
    lines = text.splitlines()
    i = next(n for n, ln in enumerate(lines) if ln.startswith("- b325_amend_base "))
    assert lines[i + 1] == "  amended by: b325_amend_note", lines[i:i + 2]
    sup = {e["name"]: e.get("superseded") for e in evs if e.get("channel") == "session_start"}
    assert sup.get("b325_plain_new") == "b325_plain_old", sup
    assert sup.get("b325_chain_3") == "b325_chain_1", sup
    assert sup.get("b325_fork_a") == sup.get("b325_fork_b") == "b325_fork_old", sup
    assert row.get("supersede_substituted") == 3, row
    # `b325_section_ref` supersedes a section: its `#root` edge and the root mirror, 2 skipped.
    assert row.get("supersede_skipped_endpoints") == 2, row


def test_prompt_recall_hook_says_and_counts_a_skipped_check(supersede_store,
                                                            _live_logs_untouched_here):
    """bsd-325 r1 S2: with no read snapshot under a live daemon the check cannot read the
    edges; the recall still answers with the rows as retrieved, says why on stderr and counts
    the skip on its query.log row (CLAUDE.md #no-silent-failures: counted and printed)."""
    from refmatrix import daemon as dm
    (supersede_store / "catalog.read.duckdb").unlink()
    try:
        text, err, _evs, row = _hook_recall(supersede_store, "UserPromptSubmit", _SUP["plain"])
    finally:
        assert dm.call(supersede_store, "snapshot", {"force": True}, timeout=300).get("ok")
    assert "b325_plain_old" in [r["name"] for r in h.pack_rows(text)], text
    assert [ln for ln in err.splitlines() if "supersede check skipped" in ln], err[-1500:]
    assert row.get("supersede_skipped") == 1, row


@pytest.mark.parametrize("served_by", ["daemon", "replica"])
def test_hook_recall_skips_and_counts_the_check_it_has_no_budget_for(
        supersede_store, supersede_replica, _live_logs_untouched_here, served_by):
    """bsd-325 c1 G2 / MEH: with a test-sized `--timeout 0.95` the supersede check can never
    have its `supersede.MIN_BUDGET_S` (1 s) left, through the verb (daemon up) or the CLI's
    replica fall-through (daemon down). The hook still answers, with the rows as retrieved,
    says the skip and counts it on its query.log row; it never runs past the budget."""
    root = supersede_store if served_by == "daemon" else supersede_replica
    text, err, _evs, row = _hook_recall(root, "SessionStart", argv="--timeout 0.95")
    assert "b325_plain_old" in [r["name"] for r in h.pack_rows(text)], text
    said = [ln for ln in err.splitlines() if "supersede check skipped (" in ln]
    assert len(said) == 1 and "left of the recall budget, needs 1s" in said[0], err[-1500:]
    assert row.get("supersede_skipped") == 1, row


@pytest.mark.parametrize("call", ["memory_get", "context", "mcp_recall"])
def test_pull_calls_return_the_superseded_memory_asked_for(supersede_store,
                                                           _live_logs_untouched_here, call):
    """bug-325 #fix 5: an agent that asks for a superseded memory by name (or recalls it
    through MCP) gets that memory, not its successor."""
    if call == "memory_get":
        r = h.run_rmx(["memory", "get", "b325_plain_old"], root=supersede_store)
        assert r.returncode == 0, r.stderr[-1500:]
        assert "a marmoset ballot needs five votes" in r.stdout, r.stdout[-1500:]
        return
    if call == "context":
        r = h.run_rmx(["context", "b325_plain_old"], root=supersede_store)
        assert r.returncode == 0, r.stderr[-1500:]
        assert "anchor: b325_plain_old  [" in r.stdout, r.stdout[-1500:]
        assert "superseded by" not in r.stdout, r.stdout[-1500:]
        return
    import refmatrix.mcp as mcp
    out = mcp._t_memory_recall({"query": _SUP["plain"], "k": 12, "scope": "project",
                                "root": str(supersede_store)})
    names = [m["name"] for m in out.get("memories") or []]
    assert "b325_plain_old" in names, out
    assert not any(m.get("superseded") for m in out["memories"]), out
