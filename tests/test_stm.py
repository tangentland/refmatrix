"""Phase 5b: short-term focus graph — scored eviction, in-place update, decay,
admission, frontier stubs, task stack, isolation."""
from __future__ import annotations

from refmatrix.stm import Stm, _extract_refs


def _turn(s, *refs):
    """Open a new turn (input, no extracted refs) + touch refs via a tool event."""
    s.record("input", "go", refs=[])  # refs=[] so the turn marker admits nothing
    if refs:
        s.record("tool", "work", refs=list(refs))


# ---- event ring ----


def test_record_and_tail(tmp_path):
    s = Stm(tmp_path / ".refmatrix", "sess")
    s.record("input", "look at build_context in context.py")
    s.record("rmx", "context build_context", refs=["build_context"])
    rows = s.tail(10)
    assert len(rows) == 2
    assert rows[1]["refs"] == ["build_context"]


def test_full_log_retained_tail_bounded(tmp_path):
    """The on-disk log is the FULL session (never trimmed); tail() stays
    bounded for cheap reads."""
    s = Stm(tmp_path / ".refmatrix", "sess", size=10)
    for i in range(200):
        s.record("tool", f"edit f_{i}.py", refs=[f"f_{i}.py"])
    assert len(s.all_events()) == 200          # full log kept
    assert s.all_events()[-1]["refs"] == ["f_199.py"]
    assert len(s.tail(10)) == 10               # tail window bounded


# ---- focus graph ----


def test_in_place_update_no_duplicates(tmp_path):
    s = Stm(tmp_path / ".refmatrix", "sess")
    s.record("tool", "x", refs=["thing"])
    s.record("tool", "x", refs=["thing"])
    g = s._load_graph()
    assert list(g["nodes"]).count("thing") == 1
    assert g["nodes"]["thing"]["freq"] == 2  # in-place bump, not append


def test_decay_lowers_recency(tmp_path):
    s = Stm(tmp_path / ".refmatrix", "sess")
    s.record("tool", "x", refs=["old"])
    r0 = s._load_graph()["nodes"]["old"]["recency"]
    for _ in range(4):
        _turn(s, "other")  # turns decay 'old' without touching it
    r1 = s._load_graph()["nodes"]["old"]["recency"]
    assert r1 < r0


def test_focus_ranks_recent_over_decayed(tmp_path):
    s = Stm(tmp_path / ".refmatrix", "sess")
    s.record("tool", "x", refs=["old_thing"])
    for _ in range(5):
        _turn(s)  # decay old_thing
    _turn(s, "hot_thing")
    names = [n["name"] for n in s.focus_graph(top=10)["nodes"]]
    assert names.index("hot_thing") < names.index("old_thing")


def test_focus_edges_cooccur(tmp_path):
    s = Stm(tmp_path / ".refmatrix", "sess")
    s.record("tool", "x", refs=["a.py", "b.py"])
    pairs = {(e["source"], e["target"]) for e in s.focus_graph()["edges"]}
    assert ("a.py", "b.py") in pairs


def test_admission_cap_per_turn(tmp_path):
    s = Stm(tmp_path / ".refmatrix", "sess")
    # one event with 50 refs — capped at MAX_ADMIT_PER_TURN (12)
    s.record("tool", "x", refs=[f"r{i}" for i in range(50)])
    real = [n for n, nd in s._load_graph()["nodes"].items() if not nd.get("frontier")]
    assert len(real) <= 12


def test_eviction_respects_budget_and_pin(tmp_path):
    s = Stm(tmp_path / ".refmatrix", "sess", node_budget=10)
    s.record("tool", "x", refs=["KEEPME"])
    assert s.pin("KEEPME") is True
    for i in range(60):
        _turn(s, f"n{i}")  # churn well past budget
    g = s._load_graph()
    real = [n for n, nd in g["nodes"].items() if not nd.get("frontier")]
    assert len(real) <= 10
    assert "KEEPME" in g["nodes"]  # pinned survived eviction
    assert g["nodes"]["KEEPME"]["pin"] == 1


def test_frontier_stub_on_eviction_with_live_neighbor(tmp_path):
    s = Stm(tmp_path / ".refmatrix", "sess", node_budget=3)
    # hub co-occurs with many; spokes get evicted but hub stays → stubs
    for i in range(20):
        s.record("tool", "x", refs=["hub", f"spoke{i}"])
        _turn(s)
    g = s._load_graph()
    has_frontier = any(nd.get("frontier") for nd in g["nodes"].values())
    real = [n for n, nd in g["nodes"].items() if not nd.get("frontier")]
    assert len(real) <= 3
    assert has_frontier  # some evicted spokes left breadcrumbs


def test_rehydrate_frontier_on_retouch(tmp_path):
    s = Stm(tmp_path / ".refmatrix", "sess", node_budget=3)
    for i in range(20):
        s.record("tool", "x", refs=["hub", f"spoke{i}"])
        _turn(s)
    g = s._load_graph()
    front = [n for n, nd in g["nodes"].items() if nd.get("frontier")]
    if front:
        target = front[0]
        # re-touch across several turns so it out-scores and reclaims a seat
        for _ in range(4):
            _turn(s, target)
        assert s._load_graph()["nodes"][target]["frontier"] is False


# ---- task stack ----


def test_task_pop_restores_popped_stash_focus(tmp_path):
    """git-stash semantics: pop restores the POPPED stash's own focus (you
    resume exactly where you stashed)."""
    s = Stm(tmp_path / ".refmatrix", "sess")
    s.record("tool", "x", refs=["refactor_target"])
    s.task_push("refactor X")          # snapshot includes refactor_target
    r = s.task_pop()
    assert r["popped"] == "refactor X" and r["restored"] == "refactor X"
    assert "refactor_target" in r["restored_focus"]


def test_task_pop_out_of_order(tmp_path):
    s = Stm(tmp_path / ".refmatrix", "sess")
    for d, ref in [("A", "a_work"), ("B", "b_work"), ("C", "c_work")]:
        s.record("tool", "x", refs=[ref])
        s.task_push(d)
    # pop the bottom (out of order) by desc
    r = s.task_pop("A")
    assert r["popped"] == "A" and "a_work" in r["restored_focus"]
    assert [t["desc"] for t in s.task_list()] == ["B", "C"]
    # pop by 1-based index (top = 1): index 2 == "B"
    assert s.task_pop("2")["popped"] == "B"
    # unknown selector → no-op with error
    assert s.task_pop("nope")["popped"] is None


def test_task_pop_empty(tmp_path):
    s = Stm(tmp_path / ".refmatrix", "sess")
    assert s.task_pop()["popped"] is None


def test_task_swap_clear(tmp_path):
    s = Stm(tmp_path / ".refmatrix", "sess")
    s.task_push("a"); s.task_push("b")
    assert s.task_swap()["current"] == "a"
    s.clear()
    assert s.task_list() == [] and s.tail() == []


def test_isolation_between_projects(tmp_path):
    a = Stm(tmp_path / "A" / ".refmatrix", "s")
    b = Stm(tmp_path / "B" / ".refmatrix", "s")
    a.record("tool", "x", refs=["only_in_a"])
    assert "only_in_a" in a._load_graph()["nodes"]
    assert b._load_graph()["nodes"] == {}


def test_extract_refs():
    refs = _extract_refs("edited context.py and called build_context for the parser")
    assert "context.py" in refs and "build_context" in refs and "the" not in refs


# ---- latest_session resolution (read surfaces default to the active session) ----


def test_latest_session_none_when_empty(tmp_path):
    from refmatrix.stm import latest_session
    assert latest_session(tmp_path / ".refmatrix") is None


def test_latest_session_picks_most_recent_ring(tmp_path):
    import os
    from refmatrix.stm import latest_session
    root = tmp_path / ".refmatrix"
    a = Stm(root, "sess-a")
    a.record("tool", "old work", refs=["a.py"])
    b = Stm(root, "sess-b")
    b.record("tool", "new work", refs=["b.py"])
    # Force b's ring to be newer regardless of filesystem mtime granularity.
    os.utime(root / "stm" / "sess-a.jsonl", (1, 1))
    os.utime(root / "stm" / "sess-b.jsonl", (2, 2))
    assert latest_session(root) == "sess-b"


def test_latest_session_ignores_tmp(tmp_path):
    from refmatrix.stm import latest_session
    root = tmp_path / ".refmatrix"
    s = Stm(root, "real")
    s.record("tool", "work", refs=["x.py"])
    (root / "stm" / "scratch.jsonl.tmp").write_text("{}\n")
    assert latest_session(root) == "real"


# ---- ref extraction noise filtering (clean focus graph) ----


def test_extract_refs_drops_shell_words():
    refs = _extract_refs("Bash echo hi && grep -n foo src/refmatrix/stm.py")
    assert "src/refmatrix/stm.py" in refs        # real path kept
    for noise in ("Bash", "echo", "grep"):       # stoplisted shell words
        assert noise not in refs


def test_extract_refs_drops_home_path_segments():
    refs = _extract_refs("cat /Users/tholley/claude_tools/refmatrix/notes.md")
    assert any(r.endswith("notes.md") for r in refs)
    for seg in ("Users", "tholley", "claude_tools"):
        assert seg not in refs


# ---- full session log on disk (never trimmed) ----


def test_log_is_not_trimmed(tmp_path):
    s = Stm(tmp_path / ".refmatrix", "sess", size=50)
    for i in range(300):
        s.record("tool", f"e{i}", refs=[])
    assert s.event_count() == 300            # full log retained, not capped at 50
    assert len(s.all_events()) == 300
    assert len(s.tail(20)) == 20             # tail still bounded
    assert s.tail(1)[0]["terse"] == "e299"   # newest last




# ---- topic clustering (session evolution by topic) ----


def test_cluster_focus_separates_components():
    from refmatrix.stm import cluster_focus
    # two disconnected triangles → two topics
    g = {"nodes": [{"name": n} for n in ("a", "b", "c", "x", "y", "z")],
         "edges": [{"source": "a", "target": "b", "weight": 3},
                   {"source": "b", "target": "c", "weight": 3},
                   {"source": "a", "target": "c", "weight": 3},
                   {"source": "x", "target": "y", "weight": 3},
                   {"source": "y", "target": "z", "weight": 3},
                   {"source": "x", "target": "z", "weight": 3}]}
    clusters = cluster_focus(g)
    assert len(clusters) == 2
    sets = [set(c) for c in clusters]
    assert {"a", "b", "c"} in sets and {"x", "y", "z"} in sets


def test_cluster_focus_deterministic():
    from refmatrix.stm import cluster_focus
    g = {"nodes": [{"name": n} for n in ("a", "b", "c", "x", "y")],
         "edges": [{"source": "a", "target": "b", "weight": 2},
                   {"source": "b", "target": "c", "weight": 2},
                   {"source": "x", "target": "y", "weight": 2}]}
    assert cluster_focus(g) == cluster_focus(g)  # stable


# ---- soft branch detours (focus rewind points) ----


def test_detour_mark_and_return(tmp_path):
    s = Stm(tmp_path / ".refmatrix", "sess")
    s.record("tool", "x", refs=["main_fn"])
    m = s.focus_mark("chase tangent")
    assert m["label"] == "chase tangent"
    for i in range(5):
        s.record("tool", "x", refs=[f"tangent_{i}"])
    r = s.focus_return()
    assert r["returned"] == "chase tangent"
    assert any("main_fn" == f for f in r["focus"])   # pre-detour focus re-warmed
    assert r["remaining"] == 0


def test_detour_return_out_of_order(tmp_path):
    s = Stm(tmp_path / ".refmatrix", "sess")
    for d, ref in [("A", "a"), ("B", "b"), ("C", "c")]:
        s.record("tool", "x", refs=[ref])
        s.focus_mark(d)
    assert [m["label"] for m in s.focus_marks()] == ["A", "B", "C"]
    assert s.focus_return("A")["returned"] == "A"        # by label, out of order
    assert s.focus_return("2")["returned"] == "B"        # 1-based from top → B
    assert s.focus_return("nope")["returned"] is None


def test_detour_logs_mark_events(tmp_path):
    s = Stm(tmp_path / ".refmatrix", "sess")
    s.focus_mark("d1")
    kinds = [e["kind"] for e in s.all_events()]
    assert "mark" in kinds


def test_reason_event_recorded(tmp_path):
    """Deliberate reasoning notes land as `reason` events with refs extracted."""
    s = Stm(tmp_path / ".refmatrix", "sess")
    ev = s.record("reason", "chose duckdb over lance because of vector_search")
    assert ev["kind"] == "reason"
    assert "vector_search" in ev["refs"]
    assert any(e["kind"] == "reason" for e in s.all_events())


# ---- task U1 AC-7c (D2c, bug-326): the ring sees spawns and messages, textless ------------------

def _spawn_input(tool: str, secret: str) -> dict:
    if tool == "Agent":
        return {"description": "survey", "prompt": secret, "subagent_type": "general-purpose"}
    if tool.startswith("mcp__"):
        return {"ref": secret, "expand": 3}
    return {"to": "peer-agent", "message": secret, "summary": "status"}


# The D2b bucket each captured tool lands in.
_SPAWN_BUCKET = {"Agent": "agent", "SendMessage": "agent", "mcp__rmx__context": "search"}


import pytest  # noqa: E402


@pytest.mark.parametrize("tool", ["Agent", "SendMessage", "mcp__rmx__context"])
def test_capture_records_spawns_textless(tool):
    """Task U1 AC-7c (`workflow/plans/task-U1-use-observations.md` D2c, bug-326): through the
    GENERATED focus hooks (PreToolUse then PostToolUse, each entry whose matcher matches the
    tool, the envelope on stdin), an `Agent` / `SendMessage` call adds ONE ring event that
    carries the tool name; the spawn prompt / message text appears in no file under the store's
    `stm/`; and the next scan-prompt row's `agent` bucket counts it. RED at HEAD: the capture
    matcher (`Edit|Write|MultiEdit|NotebookEdit|Read|Bash|Grep|Glob`) matches neither tool.
    Task 24.8 R7 (red-list row 9): the MCP case is the mod's `mcp__rmx__context` (L364), a
    `search` (fix-bucket); RED at 24.8's base: the matcher's `mcp__refmatrix__.*` misses it."""
    import json
    import os
    import uuid
    from pathlib import Path

    from tests import instruction_units_support as iu
    from tests import task21_1_support as h
    root = Path(os.environ["REFMATRIX_ROOT"])
    proj = root.parent
    sess = f"u1-7c-{tool}-{uuid.uuid4().hex[:8]}"
    secret = f"SECRET-{tool}-TEXT-{uuid.uuid4().hex[:8]}"
    h.mark_token(sess, secret)
    hooks = h.hook_block(root)["hooks"]
    ring = root / "stm" / f"{sess}.jsonl"
    n0 = h.line_count(ring)
    base = {"session_id": sess, "cwd": str(proj), "transcript_path": "", "tool_name": tool,
            "tool_input": _spawn_input(tool, secret), "tool_use_id": f"toolu_{sess}"}
    pre = iu.fire(root, hooks, "PreToolUse", tool, {**base, "hook_event_name": "PreToolUse"},
                  only="focus hook --event tool-pre")
    post = iu.fire(root, hooks, "PostToolUse", tool,
                   {**base, "hook_event_name": "PostToolUse", "tool_response": {"ok": True}},
                   only="focus hook --event tool 2")
    assert pre and post, (f"D2c: no generated focus capture entry matches {tool} "
                          f"(pre={len(pre)}, post={len(post)})")
    added = h.jsonl(ring)[n0:]
    assert len(added) == 1, f"D2c: {tool} added {len(added)} ring events: {added}"
    ev = added[0]
    assert ev.get("tool") == tool or str(ev.get("terse") or "").split()[:1] == [tool], ev
    for p in (root / "stm").rglob("*"):
        if p.is_file():
            assert secret not in p.read_text(encoding="utf-8", errors="replace"), (
                f"D2c: the {tool} text was written into {p.name}")
    # The next scan-prompt row of the session counts the call in its `agent` bucket (D2b).
    corpus = proj / "corpus"
    corpus.mkdir()
    (corpus / "burrow_notes.md").write_text(
        "# Burrow notes\n\nburrowize: how the burrowize survey maps a warren.\n")
    r = h.run_rmx(["ingest", str(corpus)], root=root, timeout=600)
    assert r.returncode == 0, r.stderr[-800:]
    from refmatrix import daemon as dm
    with h.SandboxDaemon(root, RMX_NO_EMBED_WARMUP="1", RMX_RERANK="0"):
        assert dm.call(root, "snapshot", {"force": True}, timeout=300).get("ok")
        ev_path = root / "recall-events.jsonl"
        e0 = h.line_count(ev_path)
        cmd = h.generated_cmd(root, "UserPromptSubmit", "scan-prompt")
        h.run_hook_bytes(cmd, root=root, RMX_RERANK="0", envelope={
            "session_id": sess, "prompt": "how does burrowize work",
            "hook_event_name": "UserPromptSubmit", "cwd": str(proj), "transcript_path": ""})
        rows = [e for e in h.jsonl(ev_path)[e0:]
                if e.get("session") == sess and e.get("stage") == "delivered"]
    assert rows, "fixture: the scan-prompt call delivered nothing"
    bucket = _SPAWN_BUCKET[tool]       # L291 (5) G1: the MCP read is a `search`, textless (Y12)
    for e in rows:
        assert isinstance(e.get("mode"), dict) and e["mode"].get(bucket) == 1, (
            f"D2b: the {tool} call is not in the next row's {bucket} bucket: {e.get('mode')}")
    assert secret not in json.dumps(rows)


# ---- task 24.2a AC-2 (R3): `rmx_focus_observe`, the capture hook's body as a verb -----------------
#
# `focus hook`'s body moves behind `verbs.VERBS["rmx_focus_observe"]` (engine surface, a write),
# `session` REQUIRED, the tool's name, input AND result as data. The golden: the CLI twin and the
# verb run the same pre/post pair against two fixture stores and one real git repository, and
# leave the same ring (timestamps aside). The registry entry is the interface (the Python
# function's name is GREEN's; the twin wiring in tests/test_verb_parity.py names `focus_observe`).

_OBS_TIME_KEYS = ("ts", "t", "wall")


def _obs_store():
    import os
    from pathlib import Path

    import rmx_sandbox

    from refmatrix.store import Store
    root = rmx_sandbox.new_store_root(Path(os.environ["RMX_SANDBOX_ROOT"]))
    s = Store(root)
    s.init()
    s.close()
    return root


def _obs_git(repo, *args) -> str:
    import subprocess

    from tests import task21_1_support as h
    when = "2026-01-01T00:00:00 +0000"       # fixed dates: the same commit has the same sha twice
    env = h.clean_env(GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1",
                      HOME=__import__("os").environ["HOME"], GIT_AUTHOR_NAME="t",
                      GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t",
                      GIT_COMMITTER_EMAIL="t@t", GIT_AUTHOR_DATE=when, GIT_COMMITTER_DATE=when)
    r = subprocess.run(["git", *args], cwd=str(repo), env=env, capture_output=True, text=True,
                       timeout=60)
    assert r.returncode == 0, f"git {args}: {r.stderr}"
    return r.stdout.strip()


def _obs_ring(root, session):
    """The ring's events with their clocks removed."""
    return [{k: v for k, v in e.items() if k not in _OBS_TIME_KEYS}
            for e in Stm(root, session).all_events()]


def _observe(root, **args):
    from refmatrix import verbs
    return verbs.VERBS["rmx_focus_observe"].run(root, args)


def test_observe_leaves_the_ring_the_shell_hook_leaves_and_drops_a_duplicate_tool_event():
    """AC-2 (R3, 24.6 d6). `tool-pre` then `tool` for one `tool_use_id` (a Bash `git commit` and
    its result), once through `rmx focus hook` and once through the verb, leave the SAME ring
    (the git milestone, the harvested why: the in-flight park keyed by `tool_use_id`, the sig
    taken before the commit). The two runs share ONE repository: the commit is made, undone
    with `reset --hard`, and made again with fixed dates, so both runs see the same sha. A
    second `tool` for that id records nothing and answers `{"recorded": false}`, also from a
    fresh process (a daemon restart: the answer is read from the ring, never kept in memory).
    HEAD: no such verb (the shell half, which runs first, passes)."""
    import json
    import subprocess
    import sys

    import rmx_sandbox

    from tests import task21_1_support as h
    sid, tuid = "sess-obs-24-2a", "toolu_obs24"
    shell_root, verb_root = _obs_store(), _obs_store()
    repo = shell_root.parent / "repo"
    repo.mkdir()
    try:
        _obs_git(repo, "init", "-q")
        (repo / "a.txt").write_text("a\n")
        _obs_git(repo, "add", "-A")
        _obs_git(repo, "commit", "-q", "-m", "first")
        first = _obs_git(repo, "rev-parse", "HEAD")
        cmd = "git commit -q --allow-empty -m milestone-24-2a-x"
        ti = {"command": cmd}
        pre_env = {"session_id": sid, "hook_event_name": "PreToolUse", "tool_name": "Bash",
                   "tool_input": ti, "tool_use_id": tuid, "cwd": str(repo)}
        result = {"stdout": "[main abc] milestone-24-2a-x", "stderr": "", "interrupted": False}
        post_env = dict(pre_env, hook_event_name="PostToolUse", tool_response=result)

        # the shell hook's pair
        for ev, env_in in (("tool-pre", pre_env), ("tool", post_env)):
            if ev == "tool":
                _obs_git(repo, "commit", "-q", "--allow-empty", "-m", "milestone-24-2a-x")
            r = h.run_rmx(["focus", "hook", "--event", ev], root=shell_root, cwd=repo,
                          input=json.dumps(env_in), RMX_INVOCATION_SOURCE="hook")
            assert r.returncode == 0, r.stderr[-800:]
        shell = _obs_ring(shell_root, sid)
        assert any(e.get("kind") == "git" for e in shell), f"fixture: no git milestone: {shell}"

        # the verb's pair, on the same repository state and the same commit
        sha = _obs_git(repo, "rev-parse", "HEAD")
        _obs_git(repo, "reset", "-q", "--hard", first)
        pre = _observe(verb_root, event="tool-pre", session=sid, tool="Bash", input=ti,
                       tool_use_id=tuid, cwd=str(repo))
        assert isinstance(pre, dict), pre
        _obs_git(repo, "commit", "-q", "--allow-empty", "-m", "milestone-24-2a-x")
        assert _obs_git(repo, "rev-parse", "HEAD") == sha, "fixture: the commit sha moved"
        _observe(verb_root, event="tool", session=sid, tool="Bash", input=ti, result=result,
                 tool_use_id=tuid, cwd=str(repo))
        verb = _obs_ring(verb_root, sid)
        assert verb == shell, "the verb's ring differs from the shell hook's for one envelope pair"

        dup = _observe(verb_root, event="tool", session=sid, tool="Bash", input=ti,
                       result=result, tool_use_id=tuid, cwd=str(repo))
        assert dup.get("recorded") is False, dup
        assert _obs_ring(verb_root, sid) == verb, "a duplicate `tool` event was recorded"
        # A restart: a NEW process, so only the ring can say the id was recorded.
        code = ("import json, sys\nfrom pathlib import Path\nfrom refmatrix import verbs\n"
                "print(json.dumps(verbs.VERBS['rmx_focus_observe'].run("
                "Path(sys.argv[1]), json.loads(sys.argv[2]))))")
        args = {"event": "tool", "session": sid, "tool": "Bash", "input": ti, "result": result,
                "tool_use_id": tuid, "cwd": str(repo)}
        p = subprocess.run([sys.executable, "-c", code, str(verb_root), json.dumps(args)],
                           env=h.rmx_env(verb_root), capture_output=True, text=True,
                           cwd=str(repo), timeout=120)
        assert p.returncode == 0, p.stderr[-800:]
        assert json.loads(p.stdout.strip().splitlines()[-1]).get("recorded") is False, p.stdout
        assert _obs_ring(verb_root, sid) == verb, "a restarted process recorded the duplicate"
    finally:
        rmx_sandbox.remove_tree(shell_root.parent)
        rmx_sandbox.remove_tree(verb_root.parent)


def test_observe_say_records_the_turns_answer_and_session_is_required():
    """AC-2 (R3): `say` with `text` records one `say` event (d3: the mod has the turn's answer,
    the verb reads no transcript); `session` is REQUIRED (an absent one is a refused call that
    writes no ring: the verb never resolves it by the pid ladder)."""
    import os
    from pathlib import Path

    import rmx_sandbox

    from refmatrix import verbs
    root = _obs_store()
    try:
        _observe(root, event="say", session="sess-say-24-2a", text="the answer, in full")
        ev = Stm(root, "sess-say-24-2a").all_events()
        assert [(e["kind"], e["terse"]) for e in ev] == [("say", "the answer, in full")], ev
        v = verbs.VERBS["rmx_focus_observe"]
        assert "session" in v.schema["required"] and "event" in v.schema["required"], v.schema
        before = sorted(p.name for p in (root / "stm").glob("*")) if (root / "stm").exists() else []
        with __import__("pytest").raises(verbs.VerbArgsError):
            v.run(root, {"event": "say", "text": "no session"})
        after = sorted(p.name for p in (root / "stm").glob("*")) if (root / "stm").exists() else []
        assert after == before, "a call without a session wrote a ring"
    finally:
        rmx_sandbox.remove_tree(root.parent)


# ---- task 24.6 R4, R9 (red-246): the one tool-event builder, `origin`, the call log ---------------
from pathlib import Path  # noqa: E402
#
# `stm_capture.tool_event_fields(tool_name, tool_input, *, cwd, tool_use_id, agent_id)` is the
# public builder (R4; no shim: `_tool_event_fields` goes). Pinned where the spec leaves a form open
# (red-246's notes): it returns a DICT with `terse`, `refs`, `detail`, `tool`, `cwd`,
# `tool_use_id` and `origin`; a refused call's tool event carries `refused` (the refusal's text);
# the call log's reader is `stm.call_log_get(root, session, tool_use_id)` and answers
# `{"text", "truncated", "length"}` (`length` = the full UTF-8 byte length), its writer
# `stm.call_log_append(root, session, tool_use_id, text)`.

_BUILDER_KEYS = ("tool", "cwd", "tool_use_id", "origin")


def _drive(transport, root, repo, session, *, tool, ti, tuid, agent_id=None, between=None,
           result=None, post=True):
    """One tool call as `transport` ("shell": the generated `focus hook` pair; "verb": two
    `rmx_focus_observe` calls) reports it: `tool-pre`, then `between()` (the call's effect), then
    `tool` with the result (`post=False`: a call that never completed)."""
    import json

    from tests import task21_1_support as h
    result = result if result is not None else {"stdout": "ok", "stderr": "", "interrupted": False}
    who = {"agent_id": agent_id} if agent_id else {}
    pre = {"session_id": session, "hook_event_name": "PreToolUse", "tool_name": tool,
           "tool_input": ti, "tool_use_id": tuid, "cwd": str(repo), **who}
    post_env = dict(pre, hook_event_name="PostToolUse", tool_response=result)
    for ev, env_in in (("tool-pre", pre), ("tool", post_env)):
        if ev == "tool":
            if not post:
                break
            if between:
                between()
        if transport == "shell":
            r = h.run_rmx(["focus", "hook", "--event", ev], root=root, cwd=repo,
                          input=json.dumps(env_in), RMX_INVOCATION_SOURCE="hook")
            assert r.returncode == 0, r.stderr[-800:]
        else:
            args = dict(event=ev, session=session, tool=tool, input=ti, tool_use_id=tuid,
                        cwd=str(repo), **who)
            if ev == "tool":
                args["result"] = result
            _observe(root, **args)


def _repo_in(root):
    repo = root.parent / "repo"
    repo.mkdir()
    _obs_git(repo, "init", "-q")
    (repo / "a.txt").write_text("a\n")
    _obs_git(repo, "add", "-A")
    _obs_git(repo, "commit", "-q", "-m", "first")
    return repo


def _kind(root, session, kind):
    return [e for e in Stm(root, session).all_events() if e.get("kind") == kind]


@pytest.mark.parametrize("transport,call", [("shell", "read"), ("verb", "read"),
                                            ("shell", "git"), ("verb", "git")],
                         ids=["shell-read", "verb-read", "shell-git", "verb-git"])
def test_a_ring_tool_event_carries_the_builders_fields(transport, call):
    """R4, AC-2: the ring's `tool` line AND its git-milestone line carry the builder's `tool`,
    `cwd`, `tool_use_id` and `origin` (`parent` with no agent), whichever transport recorded them.
    HEAD: the tool line keeps only `tool_use_id`; no event has `tool`, `cwd` or `origin`."""
    import rmx_sandbox
    root = _obs_store()
    try:
        repo = _repo_in(root)
        sid, tuid = f"sess-fields-{transport}-{call}", f"toolu_fields_{call}"
        if call == "read":
            _drive(transport, root, repo, sid, tool="Read", ti={"file_path": str(repo / "a.txt")},
                   tuid=tuid)
            ev = _kind(root, sid, "tool")[0]
            want_tool = "Read"
        else:
            _drive(transport, root, repo, sid, tool="Bash",
                   ti={"command": "git commit -q --allow-empty -m milestone-24-6"}, tuid=tuid,
                   between=lambda: _obs_git(repo, "commit", "-q", "--allow-empty", "-m",
                                            "milestone-24-6"))
            git = _kind(root, sid, "git")
            assert git, f"fixture: no git milestone: {Stm(root, sid).all_events()}"
            ev = git[0]
            want_tool = "Bash"
        missing = [k for k in _BUILDER_KEYS if k not in ev]
        assert not missing, f"ring event has no {missing}: {ev}"
        assert (ev["tool"], ev["cwd"], ev["tool_use_id"], ev["origin"]) == (
            want_tool, str(repo), tuid, "parent"), ev
    finally:
        rmx_sandbox.remove_tree(root.parent)


@pytest.mark.parametrize("transport", ["shell", "verb"])
def test_a_subagents_call_carries_origin_agent_on_both_transports(transport):
    """R4, AC-2: a call made by agent `a1` carries `origin: agent:a1` and the parent's own call
    `origin: parent`; `Stm.events_n` (the `composite_every` count) counts the parent's alone (the
    regime mark R4 names). HEAD: no event carries `origin`, so both are counted."""
    import rmx_sandbox
    root = _obs_store()
    try:
        repo = _repo_in(root)
        sid = f"sess-origin-{transport}"
        f = str(repo / "a.txt")
        _drive(transport, root, repo, sid, tool="Read", ti={"file_path": f}, tuid="toolu_sub",
               agent_id="a1")
        _drive(transport, root, repo, sid, tool="Read", ti={"file_path": f}, tuid="toolu_main")
        by_id = {e["tool_use_id"]: e for e in _kind(root, sid, "tool")}
        assert set(by_id) == {"toolu_sub", "toolu_main"}, by_id
        assert by_id["toolu_sub"].get("origin") == "agent:a1", (
            f"origin: expected 'agent:a1', received {by_id['toolu_sub'].get('origin')!r}")
        assert by_id["toolu_main"].get("origin") == "parent", by_id["toolu_main"]
        assert Stm(root, sid).events_n() == 1, "a subagent's event moved the parent's count"
    finally:
        rmx_sandbox.remove_tree(root.parent)


def _agent_line(transport, root, repo, session, kind, agent_id, text):
    """An agent's `input` (UserPromptSubmit) or `say` (Stop) line, as `transport` reports it:
    the shell hook reads the prompt from the envelope and the answer from the transcript."""
    import json

    from tests import task21_1_support as h
    if transport == "verb":
        arg = {"prompt": text} if kind == "input" else {"text": text}
        _observe(root, event=kind, session=session, agent_id=agent_id, **arg)
        return
    env = {"session_id": session, "agent_id": agent_id, "cwd": str(repo)}
    if kind == "input":
        env.update(hook_event_name="UserPromptSubmit", prompt=text)
    else:
        tp = root.parent / f"transcript-{agent_id}.jsonl"
        tp.write_text(json.dumps({"type": "assistant", "message": {
            "role": "assistant", "content": [{"type": "text", "text": text}]}}) + "\n")
        env.update(hook_event_name="Stop", transcript_path=str(tp))
    r = h.run_rmx(["focus", "hook", "--event", kind], root=root, cwd=repo,
                  input=json.dumps(env), RMX_INVOCATION_SOURCE="hook")
    assert r.returncode == 0, r.stderr[-800:]


# bug-103: the field is the envelope's `agent_id`, read from real payloads (the lead's ring of
# 2026-12-08: green-350's commit `0b8b0dc` in its gmd clone is `origin: agent:agreen-350-
# 796466370da30bbb`; a subagent's id is `a` + 16 hex). The lead's digest still listed it.
@pytest.mark.parametrize("transport", ["shell", "verb"])
@pytest.mark.parametrize("agent_id", ["agreen-350-796466370da30bbb", "a2f0c41d9e8b7a6c5"],
                         ids=["teammate", "subagent"])
@pytest.mark.parametrize("agent_line", ["input", "say"])
def test_an_agents_events_stay_out_of_the_leads_focus_and_digest(transport, agent_id,
                                                                 agent_line):
    """bug-103: a teammate's or subagent's Reads (one of the lead's own files among them), its
    commit in its own clone and its `input` or `say` line are recorded under that agent
    (`origin: agent:<id>`), and the lead's focus graph, its rebuild, its digest (`rmx focus
    summarize`), `rmx focus context`'s milestones and dialogue, and `rmx focus topics` (its
    members and its line range) take none of them; the lead's own calls are in all of them.
    A1 (bsd-g4-68628c1e #b2): topics, and the `input` / `say` tags, were unpinned."""
    import rmx_sandbox

    from refmatrix import verbs
    root = _obs_store()
    try:
        repo = _repo_in(root)
        clone = root.parent / "clone"
        clone.mkdir()
        _obs_git(clone, "init", "-q")
        (clone / "base.txt").write_text("b\n")
        _obs_git(clone, "add", "-A")
        _obs_git(clone, "commit", "-q", "-m", "first")
        sid = f"sess-b103-{transport}"
        lead_file, lead_two = "src/lead_file.py", "src/lead_two.py"   # relative: an absolute
        # tmp path is junk to rebuild
        _drive(transport, root, repo, sid, tool="Read",
               ti={"file_path": "src/agent_only.py"}, tuid="toolu_ag1",
               agent_id=agent_id)
        _drive(transport, root, repo, sid, tool="Read", ti={"file_path": lead_file},
               tuid="toolu_ag0", agent_id=agent_id)       # the agent reads a lead file first

        def commit():
            (clone / "agent_change.py").write_text("x = 1\n")
            _obs_git(clone, "add", "-A")
            _obs_git(clone, "commit", "-q", "-m", "agent work in its clone")
        _drive(transport, root, repo, sid, tool="Bash",
               ti={"command": f"cd {clone} && git add -A && git commit -q -m 'agent work'"},
               tuid="toolu_ag2", agent_id=agent_id, between=commit)
        _drive(transport, root, repo, sid, tool="Bash",
               ti={"command": f"cat {lead_file} {lead_two}"}, tuid="toolu_lead")
        _drive(transport, root, repo, sid, tool="Read", ti={"file_path": lead_two},
               tuid="toolu_ag3", agent_id=agent_id)       # ... and another one last
        agent_text = f"agent {agent_line} names src/agent_{agent_line}.py"
        _agent_line(transport, root, repo, sid, agent_line, agent_id, agent_text)

        s = Stm(root, sid)
        events = s.all_events()
        mine = [e for e in events if e.get("origin") == f"agent:{agent_id}"]
        assert sorted(e["kind"] for e in mine) == sorted(
            ["git", "tool", "tool", "tool", agent_line]), events
        agent_names = ("src/agent_only.py", "agent_change.py", f"src/agent_{agent_line}.py")

        def names():
            return {n["name"] for n in Stm(root, sid).focus_graph(top=60)["nodes"]}
        for when in ("recorded", "rebuilt"):
            if when == "rebuilt":
                s.rebuild_focus()
            got = names()
            assert {lead_file, lead_two} <= got and not got & set(agent_names), (when, got)
        digest = verbs.VERBS["rmx_focus"].run(root, {"action": "summarize",
                                                     "session": sid})["digest"]
        assert "agent work" not in digest and "agent_" not in digest, digest
        assert "lead_file.py" in digest, digest
        ctx = verbs.VERBS["rmx_focus"].run(root, {"action": "context", "session": sid})
        assert ctx["milestones"] == [], ctx["milestones"]
        assert not [d for d in ctx["dialogue"] if "agent" in d["terse"]], ctx["dialogue"]
        topics = verbs.VERBS["rmx_focus"].run(root, {"action": "topics",
                                                     "session": sid})["topics"]
        lead_line = 1 + next(i for i, e in enumerate(events)
                             if e.get("tool_use_id") == "toolu_lead")
        assert [(sorted(t["members"]), t["first_line"], t["last_line"]) for t in topics] == [
            (sorted([lead_file, lead_two]), lead_line, lead_line)], topics
    finally:
        rmx_sandbox.remove_tree(root.parent)


def _age_parked(root, session, seconds=1000.0):
    """A call parked `seconds` ago (a hang the next prompt finds): the in-flight sidecar's own
    clock, which is the state a real hang leaves."""
    import json
    p = Stm(root, session)._inflight_path
    d = json.loads(p.read_text())
    for rec in d.values():
        rec["t"] = float(rec["t"]) - seconds
    p.write_text(json.dumps(d))


def test_an_abandoned_line_carries_the_park_records_fields():
    """R4, AC-2: the sweep's `abandoned` line is rebuilt from the park record, which now keeps the
    builder's `tool`, `cwd`, `tool_use_id` and `origin` (`Stm.inflight_begin`). HEAD: the park
    record keeps `terse, refs, detail, sig` only."""
    import rmx_sandbox
    root = _obs_store()
    try:
        repo = _repo_in(root)
        sid = "sess-abandoned-24-6"
        _drive("verb", root, repo, sid, tool="Read", ti={"file_path": str(repo / "a.txt")},
               tuid="toolu_hung", agent_id="a1", post=False)
        _age_parked(root, sid)
        _observe(root, event="input", session=sid, prompt="what happened to the read")
        ab = [e for e in _kind(root, sid, "tool") if e.get("abandoned")]
        assert len(ab) == 1, f"fixture: {len(ab)} abandoned events: {Stm(root, sid).all_events()}"
        missing = [k for k in _BUILDER_KEYS if k not in ab[0]]
        assert not missing, f"abandoned event has no {missing}: {ab[0]}"
        assert (ab[0]["tool"], ab[0]["cwd"], ab[0]["tool_use_id"], ab[0]["origin"]) == (
            "Read", str(repo), "toolu_hung", "agent:a1"), ab[0]
    finally:
        rmx_sandbox.remove_tree(root.parent)


def test_tool_event_fields_is_one_public_builder_with_no_shim():
    """R4: `stm_capture.tool_event_fields(tool_name, tool_input, *, cwd, tool_use_id, agent_id)`
    is the one builder (a dict: `terse`, `refs`, `detail` as today, plus `tool`, `cwd`,
    `tool_use_id`, `origin`); the old private name is gone from `stm_capture`, `cli` and
    `cli.focus_cmds` (no shim); `RING_DROPPED_KEYS` is one constant in `stm_capture` that
    `instructions` imports; `instructions._ring_call` reads the event's `tool` before `terse`.
    HEAD: `stm_capture` has no `tool_event_fields`."""
    import json

    from refmatrix import cli as cli_mod, instructions, stm_capture
    from refmatrix.cli import focus_cmds
    fields = stm_capture.tool_event_fields(
        "Read", {"file_path": "/p/a.py", "offset": 2}, cwd="/p", tool_use_id="t1", agent_id=None)
    assert fields["terse"] == "Read /p/a.py" and fields["refs"] == ["/p/a.py"], fields
    assert json.loads(fields["detail"]) == {"file_path": "/p/a.py", "offset": 2}, fields
    assert (fields["tool"], fields["cwd"], fields["tool_use_id"], fields["origin"]) == (
        "Read", "/p", "t1", "parent"), fields
    sub = stm_capture.tool_event_fields("Edit", {"file_path": "/p/a.py", "new_string": "x" * 50},
                                        cwd="/p", tool_use_id="t2", agent_id="a9")
    assert sub["origin"] == "agent:a9" and "x" * 50 not in (sub["detail"] or ""), sub
    spawn = stm_capture.tool_event_fields("Agent", {"prompt": "SECRET"}, cwd="/p",
                                          tool_use_id="t3", agent_id=None)
    assert (spawn["terse"], spawn["refs"], spawn["detail"]) == ("Agent", [], None), spawn
    for mod in (stm_capture, cli_mod, focus_cmds):
        assert not hasattr(mod, "_tool_event_fields"), (
            f"{mod.__name__} still has `_tool_event_fields` (a shim)")
    assert instructions.RING_DROPPED_KEYS is stm_capture.RING_DROPPED_KEYS
    assert stm_capture.RING_DROPPED_KEYS >= {"content", "new_string", "old_string", "edits"}
    ev = {"kind": "tool", "tool": "Edit", "terse": "/p/a.py", "detail": json.dumps({"k": 1})}
    assert instructions._ring_call(ev)[0] == "Edit", instructions._ring_call(ev)


def test_a_refused_call_is_compared_on_both_transports():
    """AC-2, R2: a call the permission check refused. The mod path sees `next` answer `isError`
    with the refusal and records it as a `tool` event HOLDING the refusal (`refused`); the shell
    path never gets a PostToolUse for it, so the same call is left parked and the next prompt's
    sweep records an `abandoned` line with no refusal. The difference is asserted, not hidden.
    HEAD: the verb's tool event holds no refusal."""
    import rmx_sandbox
    refusal = {"isError": True, "result": "Permission to use Bash denied by plugins rmx: NO-RM-24-6"}
    ti = {"command": "rm -rf /tmp/never"}
    roots = {t: _obs_store() for t in ("shell", "verb")}
    try:
        for t, root in roots.items():
            repo = _repo_in(root)
            sid = f"sess-refused-{t}"
            if t == "verb":
                _drive("verb", root, repo, sid, tool="Bash", ti=ti, tuid="toolu_no", result=refusal)
            else:
                _drive("shell", root, repo, sid, tool="Bash", ti=ti, tuid="toolu_no", post=False)
                _age_parked(root, sid)
                _observe(root, event="input", session=sid, prompt="why was the rm refused")
        verb_ev = [e for e in _kind(roots["verb"], "sess-refused-verb", "tool")
                   if e.get("tool_use_id") == "toolu_no"]
        shell_ev = [e for e in _kind(roots["shell"], "sess-refused-shell", "tool")
                    if e.get("tool_use_id") == "toolu_no"]
        assert len(verb_ev) == 1, verb_ev
        assert "NO-RM-24-6" in str(verb_ev[0].get("refused", "")), (
            f"the verb's tool event does not hold the refusal: {verb_ev[0]}")
        assert not verb_ev[0].get("abandoned"), verb_ev[0]
        # the listed difference: the shell's one event is the abandoned park (matched by the
        # park's `tool_use_id`, R4), with no refusal
        assert len(shell_ev) == 1, f"the shell path left no event for the id: {shell_ev}"
        assert shell_ev[0].get("abandoned") is True and "refused" not in shell_ev[0], shell_ev[0]
    finally:
        for root in roots.values():
            rmx_sandbox.remove_tree(root.parent)


# ---- R9 (AC-10): the call log -------------------------------------------------------------------

def _mod_observe(root, sid, **args):
    """`rmx_focus_observe` as the verb host runs it for the mod: under a caller whose invocation
    is `mod`."""
    from refmatrix import verbs
    with verbs.caller(session=sid, invocation="mod", in_host=True):
        return verbs.VERBS["rmx_focus_observe"].run(root, {"session": sid, **args})


def _agent_input(tool: str, text: str) -> dict:
    if tool == "Agent":
        return {"description": "survey", "prompt": text, "subagent_type": "general-purpose"}
    if tool == "SendMessage":
        return {"to": "peer-agent", "message": text, "summary": "status"}
    return {"ref": text, "expand": 3}


def _log_pair(root, sid):
    d = Path(root) / "stm"
    return d / f"{sid}.calls.log", d / f"{sid}.calls.idx"


def _other_files_holding(root, sid, word: str) -> "list[str]":
    """The files under the store's `stm/` (and the rest of the store, but the log pair) holding `word`."""
    pair = {p.name for p in _log_pair(root, sid)}
    out = []
    for p in Path(root).rglob("*"):
        if p.is_file() and p.name not in pair and p.suffix not in (".duckdb", ".lance"):
            try:
                if word in p.read_text(encoding="utf-8", errors="replace"):
                    out.append(str(p.relative_to(root)))
            except OSError:
                continue
    return out


@pytest.mark.parametrize("tool", ["Agent", "SendMessage", "mcp__rmx__context"])
def test_an_agent_call_under_a_mod_caller_keeps_its_text_in_the_call_log_only(tool):
    """R9, AC-10, d5: the `tool-pre` observe of an Agent, SendMessage or `mcp__*` call under a mod
    caller leaves a ring event with the tool name and `tool_use_id` and NO text, and the text sits
    in the session's call log, read back by `stm.call_log_get`. HEAD: no call log."""
    import uuid

    import rmx_sandbox

    from refmatrix import stm as stm_mod
    from tests import task21_1_support as h
    root = _obs_store()
    secret = f"CALLLOG-{tool}-{uuid.uuid4().hex[:10]}"
    h.mark_token(secret)
    sid, tuid = "sess-calllog-24-6", f"toolu_calllog_{tool}"
    try:
        ti = _agent_input(tool, secret)
        _mod_observe(root, sid, event="tool-pre", tool=tool, input=ti, tool_use_id=tuid,
                     cwd=str(root.parent))
        _mod_observe(root, sid, event="tool", tool=tool, input=ti, tool_use_id=tuid,
                     cwd=str(root.parent), result={"ok": True})
        got = stm_mod.call_log_get(root, sid, tuid)
        ev = [e for e in Stm(root, sid).all_events() if e.get("tool_use_id") == tuid]
        assert len(ev) == 1 and ev[0].get("tool") == tool and ev[0]["terse"] == tool, ev
        if tool == "mcp__rmx__context":
            assert secret in got["text"], got
        else:
            assert got["text"] == secret, got
        assert got["truncated"] is False and got["length"] == len(secret.encode()), got
        assert _other_files_holding(root, sid, secret) == [], "the text is in a file besides the log"
    finally:
        rmx_sandbox.remove_tree(root.parent)


def test_a_70000_byte_prompt_is_cut_to_65536_with_truncated_and_its_length():
    """R9, AC-10: a 70,000-byte Agent prompt comes back as 65,536 bytes with `truncated` true and
    its full length recorded. HEAD: no call log."""
    import rmx_sandbox

    from refmatrix import stm as stm_mod
    root = _obs_store()
    sid, tuid = "sess-cut-24-6", "toolu_cut"
    try:
        _mod_observe(root, sid, event="tool-pre", tool="Agent", tool_use_id=tuid,
                     input=_agent_input("Agent", "x" * 70_000), cwd=str(root.parent))
        got = stm_mod.call_log_get(root, sid, tuid)
        assert len(got["text"].encode("utf-8")) == 65_536, len(got["text"].encode("utf-8"))
        assert got["truncated"] is True and got["length"] == 70_000, {**got, "text": "…"}
    finally:
        rmx_sandbox.remove_tree(root.parent)


def test_a_second_tool_pre_for_the_id_appends_nothing():
    """R9, AC-10: the writer appends once per `tool_use_id` (a retried `tool-pre`, a replay): the
    log and its index keep their bytes. HEAD: no call log."""
    import rmx_sandbox

    from refmatrix import stm as stm_mod
    root = _obs_store()
    sid, tuid = "sess-twice-24-6", "toolu_twice"
    try:
        def pre():
            _mod_observe(root, sid, event="tool-pre", tool="Agent", tool_use_id=tuid,
                         input=_agent_input("Agent", "the brief"), cwd=str(root.parent))
        pre()
        assert stm_mod.call_log_get(root, sid, tuid)["text"] == "the brief"
        log, idx = _log_pair(root, sid)
        first = (log.read_bytes(), idx.read_bytes())
        pre()
        assert (log.read_bytes(), idx.read_bytes()) == first, "a second tool-pre appended"
        assert len(idx.read_text().splitlines()) == 1, idx.read_text()
    finally:
        rmx_sandbox.remove_tree(root.parent)


def test_the_get_seeks_by_the_index_past_overwritten_records():
    """R9, AC-10: `call_log_get` reads the index and seeks to the record; it never scans the log.
    Every byte of the log before the third record is overwritten with junk, and the get for the
    third id still answers (a scan from the top would not). The index line is
    `tool_use_id offset length`. HEAD: no call log."""
    import rmx_sandbox

    from refmatrix import stm as stm_mod
    root = _obs_store()
    sid = "sess-seek-24-6"
    try:
        for i in range(3):
            _mod_observe(root, sid, event="tool-pre", tool="Agent", tool_use_id=f"toolu_s{i}",
                         input=_agent_input("Agent", f"brief number {i} " + "y" * 200),
                         cwd=str(root.parent))
        assert stm_mod.call_log_get(root, sid, "toolu_s2")["text"].startswith("brief number 2")
        log, idx = _log_pair(root, sid)
        rows = {ln.split()[0]: (int(ln.split()[1]), int(ln.split()[2]))
                for ln in idx.read_text().splitlines() if ln.strip()}
        assert set(rows) == {"toolu_s0", "toolu_s1", "toolu_s2"}, rows
        off = rows["toolu_s2"][0]
        raw = bytearray(log.read_bytes())
        raw[:off] = b"\xff" * off
        log.write_bytes(bytes(raw))
        assert stm_mod.call_log_get(root, sid, "toolu_s2")["text"].startswith("brief number 2")
    finally:
        rmx_sandbox.remove_tree(root.parent)


def test_parallel_call_log_appends_each_read_back_their_own_record():
    """bug-565 (bsd-0920 S2): several Agent calls in one message fire their `tool-pre` observes at
    once, each ending in `call_log_append`. Unlocked, two appends took the same end of file, so the
    index named a record that held another call (`the record at 0 is 'toolu_0_0', not
    'toolu_0_1'`; 45 of 80 unreadable). 4 threads released together by a barrier, 25 trials, each
    its own session: every id reads back its own text, the index holds one line per id, and a
    repeated id is still answered False."""
    import threading

    import rmx_sandbox

    from refmatrix import stm as stm_mod
    root = _obs_store()
    n_threads, trials = 4, 25
    errors: "list[BaseException]" = []
    try:
        for t in range(trials):
            sid = f"sess-parallel-{t}"
            gate = threading.Barrier(n_threads)

            def one(i, sid=sid, t=t, gate=gate):
                try:
                    gate.wait()
                    assert stm_mod.call_log_append(root, sid, f"toolu_{t}_{i}",
                                                   f"brief {t}/{i} " + "z" * (50 * (i + 1)))
                except BaseException as e:      # noqa: BLE001 -- reported by the test below
                    errors.append(e)

            threads = [threading.Thread(target=one, args=(i,)) for i in range(n_threads)]
            for th in threads:
                th.start()
            for th in threads:
                th.join()
            assert not errors, errors
            for i in range(n_threads):
                got = stm_mod.call_log_get(root, sid, f"toolu_{t}_{i}")
                assert got and got["text"].startswith(f"brief {t}/{i} "), (t, i, got)
            _log, idx = _log_pair(root, sid)
            assert len(idx.read_text().splitlines()) == n_threads, idx.read_text()
            assert stm_mod.call_log_append(root, sid, f"toolu_{t}_0", "again") is False
    finally:
        rmx_sandbox.remove_tree(root.parent)


def test_call_text_answers_through_the_verb_and_the_cli():
    """R9, AC-10: the only read is `rmx_focus(action="call_text", tool_use_id=…)` and its CLI
    twin `rmx focus call-text` (a `CLI_ACTIONS` row); both answer the logged text. HEAD:
    `VerbArgsError: unknown focus action 'call_text'`."""
    import rmx_sandbox

    from refmatrix import verbs
    from tests import task21_1_support as h
    root = _obs_store()
    sid, tuid = "sess-calltext-24-6", "toolu_ct"
    try:
        _mod_observe(root, sid, event="tool-pre", tool="Agent", tool_use_id=tuid,
                     input=_agent_input("Agent", "the call text, whole"), cwd=str(root.parent))
        res = verbs.VERBS["rmx_focus"].run(root, {"action": "call_text", "session": sid,
                                                  "tool_use_id": tuid})
        assert res["text"] == "the call text, whole" and res["truncated"] is False, res
        assert verbs.CLI_ACTIONS.get(("focus", "call-text")) == ("rmx_focus", "call_text")
        r = h.run_rmx(["focus", "call-text", "--session", sid, tuid], root=root)
        assert r.returncode == 0 and "the call text, whole" in r.stdout, (r.stdout, r.stderr[-600:])
    finally:
        rmx_sandbox.remove_tree(root.parent)


# the one reader's callers: the guard counts the call sites of `call_log_get` in `src/`
_CALL_LOG_SRC = Path(__file__).resolve().parents[1] / "src" / "refmatrix"


def _call_log_get_callers(src_dir: Path) -> "list[str]":
    """`file:line` of every CALL of a function named `call_log_get` under `src_dir` (its
    definition and mentions in comments or strings are not calls)."""
    import ast
    out = []
    for p in sorted(Path(src_dir).rglob("*.py")):
        try:
            tree = ast.parse(p.read_text(encoding="utf-8"))
        except SyntaxError as e:                     # a planted file must still parse
            raise AssertionError(f"{p}: {e}") from None
        for n in ast.walk(tree):
            if isinstance(n, ast.Call):
                f = n.func
                name = f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else None
                if name == "call_log_get":
                    out.append(f"{p.relative_to(src_dir)}:{n.lineno}")
    return out


def _assert_one_reader_caller(src_dir: Path) -> None:
    got = _call_log_get_callers(src_dir)
    assert len(got) == 1, f"stm.call_log_get: {len(got)} callers in src/, expected 1: {got}"


@pytest.mark.repo_guard("code")
def test_the_call_log_reader_has_one_caller_and_a_planted_second_fails(tmp_path):
    """R9 ("read on demand only"): scan, recall, the composite, topics, `summarize`, digests,
    save-state and the handoff do not open the log, so `call_log_get` has ONE caller in `src/`
    (the `call_text` action). The guard fires on a planted second one: a copy of `src/refmatrix`
    plus a module calling it. HEAD: no caller yet."""
    _assert_one_reader_caller(_CALL_LOG_SRC)
    import shutil
    plant = tmp_path / "refmatrix"
    shutil.copytree(_CALL_LOG_SRC, plant, ignore=shutil.ignore_patterns("__pycache__", "templates"))
    (plant / "planted_reader.py").write_text(
        "from refmatrix import stm\n\n\ndef leak(root, s, t):\n    return stm.call_log_get(root, s, t)\n")
    with pytest.raises(AssertionError, match="2 callers"):
        _assert_one_reader_caller(plant)


def test_the_shell_twin_writes_no_call_log_and_a_prompt_only_word_reaches_no_digest_or_context():
    """R9, AC-10, U1 D2c: the shell twin (`rmx focus hook`, no mod caller) writes NO call log and
    keeps the spawn's text out of the whole store; and a code word that is only in the prompt of a
    mod-observed call is absent from the digest and from the next prompt's topic composite.
    GUARD: green at HEAD by design (the ring is textless today); it pairs with the call-log tests
    above, and its must-fail case plants the word in a ring line and in a log-pair-less file,
    which the checker must report."""
    import uuid

    import rmx_sandbox

    from refmatrix.composite import build_topic_composite
    from refmatrix.handoff import _focus_digest
    from tests import task21_1_support as h
    root = _obs_store()
    word = f"PROMPTONLY-{uuid.uuid4().hex[:10]}"
    h.mark_token(word)
    sid = "sess-guard-24-6"
    try:
        repo = _repo_in(root)
        ti = _agent_input("Agent", f"please {word} the burrows")
        _drive("shell", root, repo, sid, tool="Agent", ti=ti, tuid="toolu_shell")
        stm_dir = Path(root) / "stm"
        logs = [p.name for p in stm_dir.glob("*.calls.*")] if stm_dir.is_dir() else []
        assert logs == [], f"the shell twin wrote a call log: {logs}"
        assert _other_files_holding(root, sid, word) == [], "the shell twin kept the text"
        # a mod-observed call: the word is in the log pair only, and in no digest or composite
        _mod_observe(root, sid, event="tool-pre", tool="Agent", tool_use_id="toolu_mod", input=ti,
                     cwd=str(repo))
        assert _other_files_holding(root, sid, word) == []
        s = Stm(root, sid)
        s.record("input", "work on build_context in context.py", refs=["build_context"])
        assert word not in _focus_digest(s)
        assert word not in (build_topic_composite(None, root, expand=False, session=sid) or "")
        # the must-fail case: a word that IS in the ring is reported by the same checker
        s.record("say", f"leaked {word}", refs=[])
        assert _other_files_holding(root, sid, word) == [f"stm/{sid}.jsonl"], (
            _other_files_holding(root, sid, word))
    finally:
        rmx_sandbox.remove_tree(root.parent)


@pytest.mark.parametrize("tool", ["Agent", "SendMessage", "mcp__rmx__context"])
def test_capture_records_spawns_textless_through_the_verb(tool):
    """U1 AC-7c / 24.6 d5, the verb's half of `test_capture_records_spawns_textless` (red-246's
    add; GUARD, green at HEAD by design): the pair of `rmx_focus_observe` calls for a spawn, a
    message or an MCP call adds ONE ring event that carries the tool name, and the text appears in
    no file of the store (no mod caller: no call log either). Its must-fail case is the checker
    `_other_files_holding` seen to report a ring line that does hold the word."""
    import uuid

    import rmx_sandbox

    from tests import task21_1_support as h
    root = _obs_store()
    secret = f"SECRET-VERB-{tool}-{uuid.uuid4().hex[:8]}"
    h.mark_token(secret)
    sid = "sess-textless-verb"
    try:
        repo = _repo_in(root)
        _drive("verb", root, repo, sid, tool=tool, ti=_spawn_input(tool, secret),
               tuid=f"toolu_{tool}")
        ev = _kind(root, sid, "tool")
        assert len(ev) == 1 and str(ev[0]["terse"]).split()[:1] == [tool], ev
        assert _other_files_holding(root, sid, secret) == [], "the text was written into the store"
        Stm(root, sid).record("say", f"leak {secret}", refs=[])
        assert _other_files_holding(root, sid, secret) == [f"stm/{sid}.jsonl"], \
            "the checker cannot see a ring line that holds the word"
    finally:
        rmx_sandbox.remove_tree(root.parent)


# ---- bug-601 (bug-474 recurring under the mod, with bug-332): parallel STM writes of one session --
#
# Live 2026-12-06 (session 14886357, the mod, four teammates): `observe tool-pre of Edit not
# recorded: VerbError: STM not written: FileNotFoundError: ... .<session>.inflight.json.35117.tmp
# -> ... <session>.inflight.json`, 35117 the daemon. 24.6 moved capture into the daemon, so the
# verb host's write lanes run observes of one session as threads of one process: they shared
# bug-474's per-process temp name, and the in-flight file's unlocked read-modify-write lost parks
# (bug-332: 11 of 12). The fix names each temp per writer (pid, thread, random) and holds a
# per-file lock (in-process and `flock`) over every STM read-modify-write.

_PAR_N = 12


def _no_temps(root) -> "list[str]":
    d = Path(root) / "stm"
    return sorted(p.name for p in d.rglob("*") if p.name.endswith(".tmp"))


def _barrier_run(n: int, fn) -> "list[BaseException]":
    """`fn(i)` on `n` threads released together by a barrier; the exceptions they raised."""
    import threading

    from tests.timing import HANG_GUARD_S
    gate = threading.Barrier(n)
    errors: "list[BaseException]" = []

    def one(i):
        try:
            gate.wait(HANG_GUARD_S)
            fn(i)
        except BaseException as e:      # noqa: BLE001 -- reported by the caller's assert
            errors.append(e)

    threads = [threading.Thread(target=one, args=(i,)) for i in range(n)]
    for th in threads:
        th.start()
    for th in threads:
        th.join(HANG_GUARD_S)
    assert not any(th.is_alive() for th in threads), "a writer thread hung"
    return errors


def test_parallel_observes_of_one_session_through_the_daemon_park_and_clear_every_call():
    """bug-601 through the daemon op the mod calls: `rmx_focus_observe` over a real test daemon's
    `rmxd-http.sock`, its write lane sized to hold all `_PAR_N` calls at once. Three rounds of
    `_PAR_N` `tool-pre` calls for ONE session (distinct `tool_use_id`s), released together: every
    call answers 200 ok, all `_PAR_N` are parked in `<session>.inflight.json`, and no temp file is
    left; then `_PAR_N` `tool` (post) calls, released together, clear them all."""
    import json

    from tests.http_unix_support import HostStore
    st = HostStore("f601-")
    try:
        d = st.start(RMX_VERB_WRITE_WORKERS=str(_PAR_N))
        c = d.client()
        sid = "sess-f601-daemon"
        inflight = st.root / "stm" / f"{sid}.inflight.json"
        for rnd in range(3):
            ids = [f"toolu_f601_{rnd}_{i}" for i in range(_PAR_N)]
            answers: dict = {}

            def call(i, event, ids=ids, rnd=rnd, answers=answers):
                args = {"event": event, "session": sid, "tool": "Read",
                        "input": {"file_path": f"/tmp/f601/r{rnd}_{i}.py"},
                        "tool_use_id": ids[i], "cwd": str(st.root.parent)}
                if event == "tool":
                    args["result"] = "ok"
                answers[(event, i)] = c.verb("rmx_focus_observe", args, session=sid)

            for event in ("tool-pre", "tool"):
                errors = _barrier_run(_PAR_N, lambda i, event=event: call(i, event))
                assert not errors, errors
                bad = {k: (r.status, r.raw[:300]) for k, r in answers.items()
                       if k[0] == event and (r.status != 200 or r.json.get("ok") is not True)}
                assert not bad, f"round {rnd}: {len(bad)} {event} call(s) failed: {bad}"
                parked = json.loads(inflight.read_text()) if inflight.exists() else {}
                want = set(ids) if event == "tool-pre" else set()
                assert set(parked) & set(ids) == want, (
                    f"round {rnd} after {event}: parked {sorted(set(parked) & set(ids))}, "
                    f"want {sorted(want)}")
                assert _no_temps(st.root) == [], f"temp files left: {_no_temps(st.root)}"
    finally:
        st.close()


def _par_inflight(root, sid, i):
    Stm(root, sid).inflight_begin(f"k{i}", terse=f"Read f{i}.py", refs=[f"f601_{i}.py"])


def _par_graph(root, sid, i):
    Stm(root, sid).record("tool", f"Read f601_{i}.py", refs=[f"f601_{i}.py"])


def _par_tasks(root, sid, i):
    Stm(root, sid).task_push(f"task {i}")


def _par_marks(root, sid, i):
    Stm(root, sid).focus_mark(f"mark {i}")


def _got_inflight(s):
    return set(s._read_inflight())


def _got_graph(s):
    return {n for n in s._load_graph()["nodes"] if n.startswith("f601_")}


def _got_tasks(s):
    return {t["desc"] for t in s.task_list()}


def _got_marks(s):
    return {m["label"] for m in s.focus_marks()}


_PAR_FILES = {
    "inflight": (_par_inflight, _got_inflight, lambda i: f"k{i}"),
    "graph": (_par_graph, _got_graph, lambda i: f"f601_{i}.py"),
    "tasks": (_par_tasks, _got_tasks, lambda i: f"task {i}"),
    "marks": (_par_marks, _got_marks, lambda i: f"mark {i}"),
}


@pytest.mark.parametrize("kind", list(_PAR_FILES))
def test_parallel_threads_of_one_process_keep_every_write_to_one_session_file(kind):
    """bug-601 in the daemon's shape: `_PAR_N` threads of ONE process, each its own `Stm` for one
    session (as each observe builds one), released together by a barrier, each writing its own
    entry into one STM file through the public method: the in-flight park, the focus graph (a
    tool record), the task stack, the detour marks. Ten trials, a fresh session each: no write
    raises, every entry is in the file, no temp file is left. For the in-flight file the
    trial also ends all parks from `_PAR_N` threads and the file is left empty."""
    import rmx_sandbox
    write, got, want = _PAR_FILES[kind]
    root = _obs_store()
    try:
        for t in range(10):
            sid = f"sess-f601-{kind}-{t}"
            errors = _barrier_run(_PAR_N, lambda i: write(root, sid, i))
            assert not errors, f"trial {t}: {errors[:3]}"
            have = got(Stm(root, sid))
            missing = {want(i) for i in range(_PAR_N)} - have
            assert not missing, f"trial {t}: {kind} lost {len(missing)} of {_PAR_N}: {missing}"
            if kind == "inflight":
                errors = _barrier_run(_PAR_N, lambda i: Stm(root, sid).inflight_end(f"k{i}"))
                assert not errors, f"trial {t}: {errors[:3]}"
                assert got(Stm(root, sid)) == set(), got(Stm(root, sid))
            assert _no_temps(root) == [], f"temp files left: {_no_temps(root)}"
    finally:
        rmx_sandbox.remove_tree(root.parent)


@pytest.mark.parametrize("save", ["_write_inflight", "_save_graph", "_save_tasks", "_save_marks"])
def test_a_read_modify_write_save_outside_its_lock_raises(save, tmp_path):
    """bug-601's guard, its must-fail case planted: each read-modify-write save checks that its
    caller holds `stm._rmw_locked` on the file, so a site that bypasses the lock raises instead of
    racing; under the lock the same save writes."""
    from refmatrix import stm as stm_mod
    s = Stm(tmp_path, "sess-f601-guard")
    path = {"_write_inflight": s._inflight_path, "_save_graph": s._graph_path,
            "_save_tasks": s._tasks_path, "_save_marks": s._marks_path}[save]
    value = {"turn": 0, "nodes": {}, "edges": {}} if save == "_save_graph" else (
        {} if save == "_write_inflight" else [])
    with pytest.raises(RuntimeError, match="outside its lock"):
        getattr(s, save)(value)
    assert not path.exists()
    with stm_mod._rmw_locked(path):
        getattr(s, save)(value)
    assert path.exists()
