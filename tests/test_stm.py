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
_SPAWN_BUCKET = {"Agent": "agent", "SendMessage": "agent", "mcp__refmatrix__rmx_context": "search"}


import pytest  # noqa: E402


@pytest.mark.parametrize("tool", ["Agent", "SendMessage", "mcp__refmatrix__rmx_context"])
def test_capture_records_spawns_textless(tool):
    """Task U1 AC-7c (`workflow/plans/task-U1-use-observations.md` D2c, bug-326): through the
    GENERATED focus hooks (PreToolUse then PostToolUse, each entry whose matcher matches the
    tool, the envelope on stdin), an `Agent` / `SendMessage` call adds ONE ring event that
    carries the tool name; the spawn prompt / message text appears in no file under the store's
    `stm/`; and the next scan-prompt row's `agent` bucket counts it. RED at HEAD: the capture
    matcher (`Edit|Write|MultiEdit|NotebookEdit|Read|Bash|Grep|Glob`) matches neither tool."""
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
