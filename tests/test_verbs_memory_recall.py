"""plan-3 task 3.1 — recall semantics live in ONE verb, exercised on a real
store behind a real daemon (no monkeypatching the function under test).

2026-09-14: `--session-start` widening and the session/* exclusion existed
only in cli.py, so the MCP tool answered differently from the hook."""
from __future__ import annotations

import json
import os
import re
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
# amended memory carries one `amended by:` line (task 34.2 R3 drops it: no push line names an
# amendment); a cycle is loud, once, and delivers the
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


def _mod_push(root, prompt: str) -> str:
    """The mod's push: `rmx_memory_recall` with `trigger="prompt"` under a UserPromptSubmit
    caller (`mod/src/context.ts`), as `test_use_observations.py::
    test_prompt_recall_under_a_mod_caller_writes_the_rows_the_cli_writes` calls it. Its pack."""
    with verbs.caller(session="sess-b325-mod", invocation="mod", in_host=True,
                      hook_event="UserPromptSubmit"):
        res = verbs.VERBS["rmx_memory_recall"].run(root, {
            "query": prompt, "k": 12, "scope": "project", "pack": True, "trigger": "prompt",
            "session": "sess-b325-mod"})
    return str(res.get("text") or "")


@pytest.mark.parametrize("via", ["hook", "mod"])
def test_prompt_recall_delivers_an_amended_memory_with_no_amended_by_line(
        supersede_store, _live_logs_untouched_here, monkeypatch, via):
    """bug-325 #fix 3 delivered an amended memory with ONE `amended by:` line. Task 34.2 R3 (D2
    `#d2-amended`) inverts it: the amended memory is still delivered, once, and no line names
    its amendment, through the generated hook and through the mod's push call."""
    if via == "hook":
        text, _err, _evs, _row = _hook_recall(supersede_store, "UserPromptSubmit", _SUP["amend"])
    else:
        monkeypatch.setenv("RMX_RERANK", "0")
        text = _mod_push(supersede_store, _SUP["amend"])
    lines = text.splitlines()
    hook = [i for i, ln in enumerate(lines) if ln.startswith("- b325_amend_base ")]
    assert len(hook) == 1, f"amended memory not delivered once: {text!r}"
    said = [ln.strip() for ln in lines if ln.strip().startswith("amended by:")]
    assert not said, f"{said[0]!r} delivered"


def _capture_record(root, query_id: str) -> dict:
    """The call's ONE injection-capture record (task 31.5), by its query id."""
    recs = []
    for f in sorted((root / "injection-capture").glob("capture-*.jsonl")):
        recs += [json.loads(x) for x in f.read_text(encoding="utf-8").splitlines() if x]
    mine = [c for c in recs if c.get("query_id") == query_id]
    assert len(mine) == 1, f"fixture: capture records for the call: {len(mine)}"
    return mine[0]


@pytest.mark.parametrize("via", ["hook", "mod"])
def test_prompt_recall_push_row_counts_the_edge_lines_it_strips(
        supersede_store, _live_logs_untouched_here, monkeypatch, via):
    """bug-705 (bsd-342 S5, probes A and B): the prompt_recall push's query.log row carries
    `edge_lines_removed`, through the generated hook (the CLI's verb path,
    `cli/memory_cmds.py`) and through the mod's push (the verb's own row, `verbs.py`). The count
    is the edge lines of the rows handed to the packer -- every recall hit of the call's capture
    record, delivered or not -- though the pack is a pointer list that delivers no body
    (`#d3-count`: an upper bound on the delivered lines)."""
    before = h.line_count(supersede_store / "query.log")
    if via == "hook":
        text, _err, _evs, row = _hook_recall(supersede_store, "UserPromptSubmit",
                                             _SUP["fenced_recall"])
    else:
        monkeypatch.setenv("RMX_RERANK", "0")
        text = _mod_push(supersede_store, _SUP["fenced_recall"])
        rows = [q for q in h.query_rows(supersede_store)[before:] if q.get("kind") == "recall"]
        assert len(rows) == 1, rows
        row = rows[0]
    assert "b325_fenced_note" in [r["name"] for r in h.pack_rows(text)], text
    assert "Check it with" not in text, "fixture: the pointer pack delivered a body"
    hits = [b["name"] for b in _capture_record(supersede_store, row["query_id"]).get("blocks")
            or [] if b.get("kind") == "recall_hit"]
    want = sum(len(h.gmd_edge_lines(_stored(n))) for n in hits if _stored(n))
    assert want > 0, f"fixture: the hits hold no edge line: {hits}"
    assert row.get("edge_lines_removed") == want, (via, want, row)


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


@pytest.mark.parametrize("served_by", ["daemon", "replica", "json"])
def test_session_start_hook_delivers_the_live_successors_and_no_amendment_line(
        supersede_store, supersede_replica, _live_logs_untouched_here, served_by):
    """bsd-325 r1 S1 (the lead's ruling: SessionStart is a hook entry point): the 7-day window
    holds `b325_plain_old`, `b325_chain_1`, `b325_fork_old` and `b325_amend_base`; the hook
    delivers their live heads and the amended memory, through the verb (daemon up) and through
    the CLI's replica fall-through (daemon down), and counts the three substitutions on its
    query.log row. Task 34.2 R3 (D2 `#d2-amended`, inverting bug-325's pin): the amended memory
    carries no `amended by:` line; the window also holds the fenced note (fresh, R2)."""
    if served_by == "json":
        # bug-706 (bsd-342 S6, probe D): `rmx memory recall --session-start --json` is a push
        # by its flags and prints its rows whole, so an `amended_by` key attached to a row and
        # never rendered (green-342's M5) is printed here; its bodies are stripped too.
        r = h.run_rmx(["memory", "recall", "--session-start", "--k", "12", "--json"],
                      root=supersede_store)
        assert r.returncode == 0, r.stderr[-1500:]
        rows = json.loads(r.stdout)
        base = [x for x in rows if x.get("name") == "b325_amend_base"]
        assert base, [x.get("name") for x in rows]
        assert "amended_by" not in base[0], f"amended_by printed: {base[0].get('amended_by')}"
        fen = [x for x in rows if x.get("name") == "b325_fenced_note"]
        assert fen and not h.edge_lines_in(fen[0]["content"]), fen
        return
    root = supersede_store if served_by == "daemon" else supersede_replica
    text, err, evs, row = _hook_recall(root, "SessionStart")
    if served_by == "replica":
        assert "reading the replica" in err, err[-1500:]
    names = [r["name"] for r in h.pack_rows(text)]
    assert sorted(names) == ["b325_amend_base", "b325_chain_3", "b325_fenced_note",
                             "b325_fork_a", "b325_fork_b", "b325_plain_new"], names
    said = [ln.strip() for ln in text.splitlines() if ln.strip().startswith("amended by:")]
    assert not said, f"{said[0]!r} delivered"
    sup = {e["name"]: e.get("superseded") for e in evs if e.get("channel") == "session_start"}
    assert sup.get("b325_plain_new") == "b325_plain_old", sup
    assert sup.get("b325_chain_3") == "b325_chain_1", sup
    assert sup.get("b325_fork_a") == sup.get("b325_fork_b") == "b325_fork_old", sup
    assert row.get("supersede_substituted") == 3, row
    # `b325_section_ref` supersedes a section: its `#root` edge and the root mirror, 2 skipped.
    assert row.get("supersede_skipped_endpoints") == 2, row


# ---- task 34.2: the push channels deliver bodies without their `rel:` lines ----------------
#
# D2 `#d2-rel`, D3: on a push channel the rows handed to the packer lose the lines the GMD parser
# reads as edges, after the supersede step whether it ran, was skipped or did not apply (a global
# row), before the pack and the capture; the call's query.log row counts them
# (`edge_lines_removed`, 0 included). A pull keeps every line (D1, R4).

_GLOBAL_ROW = "b325_global_rule"
_GLOBAL_BODY = ("# Zephyr ledger rule {#root}\n\nReconcile the zephyr ledger every Tuesday "
                "before noon.\n\nrel: related-to -> [[b325_plain_new]]\n"
                "rel: depends-on -> [[b325_chain_3]]\n\nThe zephyr ledger closes at five.")


@pytest.fixture
def b325_global_row():
    """A fresh GLOBAL memory whose body holds two `rel:` lines, in the SANDBOX global store
    (`$RMX_HOME`, never the live `~/.refmatrix`), served by its own real daemon for the case;
    forgotten after it, so no other case's session-start window holds it."""
    from refmatrix import hub
    groot = h.global_root()
    assert str(groot).startswith(os.environ["RMX_SANDBOX_ROOT"]), groot

    def _store(fn):
        s = Store(groot)
        try:
            s.init()
            with s.with_partition(hub.GLOBAL_PARTITION):
                fn(s)
        finally:
            s.close()

    _store(lambda s: s.add_memory(name=_GLOBAL_ROW, content=_GLOBAL_BODY, mtype="feedback"))
    d = h.SandboxDaemon(groot, RMX_PARTITION=hub.GLOBAL_PARTITION)
    try:
        yield groot
    finally:
        d.stop()
        _store(lambda s: s.forget_memory(_GLOBAL_ROW))


def _pack_bodies(text: str, names: "list[str]") -> "dict[str, str]":
    """Each named hit's body block in a `--pack` payload: the text after its `## <name>` line up
    to the next named hit's, the `+M more` trailer or the end (the packer's newline included)."""
    lines = text.splitlines(keepends=True)
    heads = {f"## {n}\n": n for n in names}
    out: dict = {}
    cur = None
    for ln in lines:
        if ln in heads:
            cur = heads[ln]
            out[cur] = ""
            continue
        if cur is not None and re.match(r"^\+\d+ more: ", ln):
            cur = None
            continue
        if cur is not None:
            out[cur] += ln
    return out


def _stored(name: str) -> "str | None":
    if name == _GLOBAL_ROW:
        return _GLOBAL_BODY
    return h.b325_stored_body(name) if name in h.B325_MEMORIES else None


@pytest.mark.parametrize("case", ["project-daemon", "project-replica", "global",
                                  "skipped-daemon", "skipped-replica"])
def test_session_start_hook_delivers_bodies_without_edge_lines(
        supersede_store, supersede_replica, _live_logs_untouched_here, request, case):
    """Task 34.2 R2 (AC-2, AC-6, D3 `#d3-step`, `#d3-count`, `#d3-recorded`): the SessionStart
    hook's bodies hold no edge line, for project rows (the verb with the daemon up, the CLI's
    replica fall-through with it down), for a GLOBAL row (which the supersede step never reads),
    and when the supersede step is skipped by a test-sized `--timeout 0.95` (under
    `supersede.MIN_BUDGET_S`); the real memory's fenced example stays. The capture's and the
    recall-event's `body_bytes` (and the capture's sha256) are the delivered body's, and the
    call's query.log row says `edge_lines_removed` = the edge lines the delivered bodies held."""
    import hashlib
    root = supersede_replica if case.endswith("replica") else supersede_store
    groot = request.getfixturevalue("b325_global_row") if case == "global" else None
    gev_path = groot / "recall-events.jsonl" if groot else None
    before_g = h.line_count(gev_path) if gev_path else 0
    text, err, evs, row = _hook_recall(
        root, "SessionStart", argv="--timeout 0.95" if case.startswith("skipped") else "")
    if case.startswith("skipped"):
        assert row.get("supersede_skipped") == 1, ("fixture: the step was not skipped", row)
    named = h.pack_rows(text)
    names = [r["name"] for r in named]
    assert not re.search(r"^\+\d+ more: ", text, re.M), f"fixture: hits left unnamed: {text!r}"
    if case == "global":
        g = [r for r in named if r["name"] == _GLOBAL_ROW]
        assert g and g[0]["scope"] == "global", \
            (f"fixture: the global row was not delivered: {named}", err[-1500:])
    bodies = _pack_bodies(text, names)
    held = [n for n in bodies if _stored(n) and h.gmd_edge_lines(_stored(n))]
    assert "b325_fenced_note" in held, f"fixture: no body with edge lines delivered: {names}"
    if case == "global":
        assert _GLOBAL_ROW in held, f"fixture: the global row's body was not delivered: {names}"
    # AC-6: the capture and the recall events record the body the model received.
    raw = text.encode("utf-8")
    base = raw.find("# rmx recall · session_start".encode("utf-8"))
    assert base >= 0, f"fixture: no session_start pack header: {text[:300]!r}"
    cap = []
    for f in sorted((root / "injection-capture").glob("capture-*.jsonl")):
        cap += [json.loads(x) for x in f.read_text(encoding="utf-8").splitlines() if x]
    cap = [c for c in cap if c.get("query_id") == row["query_id"]]
    assert len(cap) == 1, f"fixture: capture records for the call: {len(cap)}"
    hits = {b["name"]: b for b in cap[0].get("blocks") or [] if b.get("kind") == "recall_hit"}
    gevs = [e for e in h.jsonl(gev_path)[before_g:] if e.get("stage") == "delivered"] \
        if gev_path else []
    by_name = {e["name"]: e for e in evs + gevs if e.get("channel") == "session_start"}
    for n in held:
        ev = by_name.get(n)
        assert ev and ev.get("body_bytes"), (f"fixture: no delivered body event for {n}", ev)
        off = base + ev["body_offset_bytes"]
        got = raw[off:off + ev["body_bytes"]]
        assert got.decode("utf-8") in (bodies[n], bodies[n][:-1]), \
            (n, got, bodies[n], "the event's span is not the delivered body")
        assert n in hits, f"fixture: no capture hit for {n}: {sorted(hits)}"
        assert hits[n]["body_bytes"] == ev["body_bytes"], (n, hits[n], ev)
        assert hits[n]["body_sha256"] == hashlib.sha256(got).hexdigest(), (n, hits[n])
    for n in held:
        got = h.edge_lines_in(bodies[n])
        assert not got, f"edge line delivered on session_start: {got[0]!r} ({n}, {case})"
    assert h.B325_FENCED_EXAMPLE in bodies["b325_fenced_note"], bodies["b325_fenced_note"]
    want = sum(len(h.gmd_edge_lines(_stored(n))) for n in names if _stored(n))
    assert row.get("edge_lines_removed") == want, (want, row)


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


@pytest.mark.parametrize("call", ["memory_get", "context", "recall", "mcp_recall", "mcp_pack",
                                  "verb_session_start"])
def test_pull_calls_return_the_superseded_memory_asked_for(supersede_store,
                                                           _live_logs_untouched_here, call):
    """bug-325 #fix 5: an agent that asks for a superseded memory by name (or recalls it
    through MCP) gets that memory, not its successor.

    Task 34.2 R4 (AC-4, D1 `#d1-body`), a guard: every pull keeps a body's `rel:` lines --
    `rmx context`, `rmx memory get`, a CLI recall with no channel, an MCP recall with and without
    `pack` and no channel, and a verb call with `trigger="session_start"` (it resolves no
    channel). The fenced note's two edge lines and its fenced example are in what each returns.
    Passes at HEAD; a strip in the renderer or the packer fails it."""
    fenced = h.b325_stored_body("b325_fenced_note")
    edges = h.edge_lines_in(fenced)
    assert len(edges) == 2, f"fixture: the fenced note holds {edges}"
    if call == "memory_get":
        r = h.run_rmx(["memory", "get", "b325_plain_old"], root=supersede_store)
        assert r.returncode == 0, r.stderr[-1500:]
        assert "a marmoset ballot needs five votes" in r.stdout, r.stdout[-1500:]
        r = h.run_rmx(["memory", "get", "b325_fenced_note"], root=supersede_store)
        assert r.returncode == 0, r.stderr[-1500:]
        out = r.stdout
    elif call == "context":
        r = h.run_rmx(["context", "b325_plain_old"], root=supersede_store)
        assert r.returncode == 0, r.stderr[-1500:]
        assert "anchor: b325_plain_old  [" in r.stdout, r.stdout[-1500:]
        assert "superseded by" not in r.stdout, r.stdout[-1500:]
        r = h.run_rmx(["context", "b325_fenced_note"], root=supersede_store)
        assert r.returncode == 0, r.stderr[-1500:]
        out = r.stdout
    elif call == "recall":
        r = h.run_rmx(["memory", "recall", _SUP["fenced_recall"], "--k", "12", "--pack"],
                      root=supersede_store)
        assert r.returncode == 0, r.stderr[-1500:]
        out = r.stdout
    elif call == "verb_session_start":
        res = verbs.memory_recall(supersede_store, session_start=True, trigger="session_start",
                                  k=12, pack=True)
        assert "b325_plain_old" in [m["name"] for m in res.get("memories") or []], res
        out = str(res.get("text") or "")
    else:
        import refmatrix.mcp as mcp
        out_p = mcp._t_memory_recall({"query": _SUP["plain"], "k": 12, "scope": "project",
                                      "root": str(supersede_store)})
        names = [m["name"] for m in out_p.get("memories") or []]
        assert "b325_plain_old" in names, out_p
        assert not any(m.get("superseded") for m in out_p["memories"]), out_p
        args = {"query": _SUP["fenced_recall"], "k": 12, "scope": "project",
                "root": str(supersede_store)}
        if call == "mcp_pack":
            # A query-mode pack is labelled `prompt_recall`, a pointer list with no bodies
            # (task 25.1 d3); the session-start mode's label carries them. Either way the
            # label picks a budget, not a channel (Q-b): a pull.
            args = {"session_start": True, "pack": True, "k": 12, "scope": "project",
                    "root": str(supersede_store)}
        res = mcp._t_memory_recall(args)
        out = (str(res.get("text") or "") if call == "mcp_pack" else
               "\n".join(str(m.get("content") or "") for m in res.get("memories") or []))
    assert "Check it with" in out, f"fixture: no fenced note body in the answer: {out!r}"
    for ln in edges:
        assert ln in out, \
            f"{call}: a pull lost the body's edge line {ln!r}"
    assert "rel: solves -> [[#p1]]" in out, f"{call}: a pull lost the fenced example"
