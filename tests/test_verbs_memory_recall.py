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


# ---- bug-325: the per-prompt recall hook delivers the live successor, not the superseded --------
#
# M4 (2026-11-25): 4.7% of memory deliveries were superseded when delivered, 19.4% of queries that
# delivered memories carried one. Q88 = a (L254): on the hook channels a superseded memory is
# replaced by its live successor (chains to the head), deduplicated against the payload; an
# amended memory carries one `amended by:` line; a cycle is loud, once, and delivers the original;
# each substitution is in the call's `recall-events.jsonl` delivered row (`superseded`). Pull
# calls are unchanged. The store is GMD files with real `rel:` lines through the real bridge,
# served by a real sandbox daemon, and the call is the GENERATED UserPromptSubmit command.

from tests import task21_1_support as h  # noqa: E402

_B325 = h.B325_PROMPTS
h.mark_token(*_B325.values())                      # live-log guard (bug-134)


@pytest.fixture(scope="module")
def b325():
    import rmx_sandbox
    root, d = h.build_b325_store(embed=True)
    try:
        yield root
    finally:
        d.stop()
        rmx_sandbox.remove_tree(root.parent)


@pytest.fixture
def _b325_live_logs_untouched():
    snap = h.live_snapshot()
    yield
    h.assert_live_logs_unchanged(snap)


def _b325_prompt_recall(root, case: str):
    """The generated per-prompt recall on case `case`'s prompt: (pack text, stderr, the call's
    `prompt_recall` delivered events)."""
    cmd = h.generated_cmd(root, "UserPromptSubmit", "memory recall --stdin-json")
    before = h.line_count(root / "recall-events.jsonl")
    r = h.run_hook_bytes(cmd, root=root, envelope={
        "session_id": "sess-b325", "prompt": _B325[case],
        "hook_event_name": "UserPromptSubmit", "cwd": "", "transcript_path": ""})
    err = r.stderr.decode("utf-8", "replace")
    assert r.returncode == 0, (r.returncode, err[-2000:])
    text = r.stdout.decode("utf-8")
    assert h.pack_rows(text), f"{case}: the hook delivered no memory: {text!r} {err[-1500:]}"
    evs = [e for e in h.events(root)[before:]
           if e.get("channel") == "prompt_recall" and e.get("stage") == "delivered"]
    return text, err, evs


# (case, the memory retrieved, the memory that must be delivered in its place or None when
# the original stays, superseded memories that must not be delivered)
_B325_RECALL_CASES = [
    ("plain", "b325_plain_old", "b325_plain_new", ["b325_plain_old"]),
    ("chain", "b325_chain_1", "b325_chain_3", ["b325_chain_1", "b325_chain_2"]),
    ("dup", "b325_dup_old", "b325_dup_new", ["b325_dup_old"]),
]


@pytest.mark.parametrize("case,retrieved,head,gone", _B325_RECALL_CASES,
                         ids=[c[0] for c in _B325_RECALL_CASES])
def test_b325_prompt_recall_delivers_the_live_successor(b325, _b325_live_logs_untouched,
                                                        case, retrieved, head, gone):
    """bug-325 #fix 1, 2, 4: the superseded memory the recall found is not in the pack; its live
    head is, ONCE (a chain is followed to C; a head already in the pack is not repeated); the
    call's delivered event for the head carries `superseded` = the memory retrieved (except in
    `dup`, where the head was delivered on its own merit and the superseded one is only
    dropped)."""
    text, _err, evs = _b325_prompt_recall(b325, case)
    names = [r["name"] for r in h.pack_rows(text)]
    for g in gone:
        assert g not in names, f"{case}: superseded {g} delivered: {names}"
    assert names.count(head) == 1, f"{case}: head {head} delivered {names.count(head)}x: {names}"
    sub = [e for e in evs if e.get("name") == head]
    assert len(sub) == 1, f"{case}: delivered events for {head}: {sub}"
    if case == "dup":
        assert sub[0].get("superseded") is None, sub[0]
    else:
        assert sub[0].get("superseded") == retrieved, sub[0]


def test_b325_prompt_recall_names_an_amendment_on_one_line(b325, _b325_live_logs_untouched):
    """bug-325 #fix 3: an amended memory is still delivered, followed by ONE line naming its
    amendment by id."""
    text, _err, _evs = _b325_prompt_recall(b325, "amend")
    lines = text.splitlines()
    hook = [i for i, ln in enumerate(lines) if ln.startswith("- b325_amend_base ")]
    assert len(hook) == 1, f"amended memory not delivered once: {text!r}"
    assert lines[hook[0] + 1:hook[0] + 2] == ["  amended by: b325_amend_note"], \
        lines[hook[0]:hook[0] + 2]


def test_b325_prompt_recall_cycle_is_loud_once_and_delivers_the_originals(
        b325, _b325_live_logs_untouched):
    """bug-325 #fix 1: A supersedes B supersedes A. Both originals are delivered (never
    nothing), and the cycle is ONE stderr line however many of its members were retrieved."""
    text, err, _evs = _b325_prompt_recall(b325, "cycle")
    names = [r["name"] for r in h.pack_rows(text)]
    assert {"b325_cycle_a", "b325_cycle_b"} <= set(names), names
    said = [ln for ln in err.splitlines() if "supersedes cycle among" in ln]
    assert said == [f"# rmx: warning: supersedes cycle among b325_cycle_a, b325_cycle_b; "
                    f"delivered the original (bug-325)"], err[-2000:]


@pytest.mark.parametrize("call", ["memory_get", "context", "mcp_recall"])
def test_b325_pull_calls_return_the_memory_asked_for(b325, _b325_live_logs_untouched, call):
    """bug-325 #fix 5: an agent that asks for a superseded memory by name (or recalls it
    through MCP) gets that memory, not its successor."""
    if call == "memory_get":
        r = h.run_rmx(["memory", "get", "b325_plain_old"], root=b325)
        assert r.returncode == 0, r.stderr[-1500:]
        assert "a marmoset ballot needs five votes" in r.stdout, r.stdout[-1500:]
        return
    if call == "context":
        r = h.run_rmx(["context", "b325_plain_old"], root=b325)
        assert r.returncode == 0, r.stderr[-1500:]
        assert "anchor: b325_plain_old  [memory]" in r.stdout, r.stdout[-1500:]
        return
    import refmatrix.mcp as mcp
    out = mcp._t_memory_recall({"query": _B325["plain"], "k": 12, "scope": "project",
                                "root": str(b325)})
    names = [m["name"] for m in out.get("memories") or []]
    assert "b325_plain_old" in names, out
    assert not any(m.get("superseded") for m in out["memories"]), out
