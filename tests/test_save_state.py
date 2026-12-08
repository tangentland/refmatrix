"""rmx save-state: the session-handoff compiler (STM + git + memory → one
stable-id GMD memory). Unit-level checks on the pure helpers + render."""
from __future__ import annotations

import pytest

from refmatrix import cli, handoff


def test_clean_focus_drops_shell_noise_keeps_code():
    nodes = [
        {"name": "Bash", "kind": "concept", "count": 50, "weight": 2.3},
        {"name": "echo", "kind": "concept", "count": 20, "weight": 1.6},
        {"name": "src/refmatrix/cli.py", "kind": "code", "count": 13, "weight": 1.3},
        {"name": "daemon", "kind": "concept", "count": 5, "weight": 1.1},
        {"name": "tholley", "kind": "concept", "count": 23, "weight": 1.5},
    ]
    out = [n["name"] for n in handoff._ss_clean_focus(nodes)]
    assert "Bash" not in out and "echo" not in out and "tholley" not in out
    assert "src/refmatrix/cli.py" in out  # code always kept
    assert "daemon" in out                # real concept kept


def test_frozen_created_preserves_existing(tmp_path):
    p = tmp_path / "savestate_abc.md"
    p.write_text("---\nid: savestate_abc\n  created: 2026-01-01\n---\n")
    assert handoff._ss_frozen_created(p, "2026-06-20") == "2026-01-01"


def test_frozen_created_defaults_today_when_absent(tmp_path):
    assert handoff._ss_frozen_created(tmp_path / "nope.md", "2026-06-20") == "2026-06-20"


def test_render_has_gmd_frontmatter_and_sections():
    doc = handoff._ss_render(
        mem_id="savestate_x", session="sess-x", repo=__import__("pathlib").Path("/r/proj"),
        message="headline", git={"branch": "master", "head": "abc123 msg",
                                  "dirty": "M f.py", "ahead_base": "origin/main",
                                  "ahead": "abc123 msg", "session_commits": "abc123 msg"},
        focus={"events": 9, "nodes": [{"name": "f.py", "kind": "code",
                                       "count": 3, "weight": 1.2}]},
        tasks=[{"desc": "do the thing", "ts": "2026-06-20T10:00:00"}],
        recents=[("other_mem", "Other Memory")],
        created="2026-06-20", today="2026-06-20")
    assert 'gmd: "0.1"' in doc
    assert "id: savestate_x" in doc
    assert "originSessionId: sess-x" in doc
    assert "# Save-state 2026-06-20: headline {#root}" in doc
    assert "## Session {#session}" in doc
    assert "## Focus {#focus}" in doc
    assert "## Tasks {#tasks}" in doc
    assert "[[other_mem]]" in doc
    assert "rel: realizes -> [[feedback_save_state_means_handoff]]" in doc


def test_update_index_replaces_not_duplicates(tmp_path):
    idx = tmp_path / "MEMORY.md"
    idx.write_text("- [Old](savestate_x.md) — old hook\n- [Keep](other.md) — keep\n")
    handoff._ss_update_index(tmp_path, "savestate_x", "New Title", "new hook")
    body = idx.read_text()
    assert body.count("savestate_x.md") == 1
    assert "New Title" in body and "old hook" not in body
    assert "other.md" in body  # untouched


# ---- say capture: assistant transcript → STM (full-dialogue STM) ----


def test_last_assistant_text_extracts_latest(tmp_path):
    import json as _j
    tp = tmp_path / "t.jsonl"
    tp.write_text("\n".join([
        _j.dumps({"type": "user", "message": {"role": "user", "content": "hi"}}),
        _j.dumps({"type": "assistant", "message": {"role": "assistant",
                  "content": [{"type": "text", "text": "first reply"}]}}),
        _j.dumps({"type": "assistant", "message": {"role": "assistant",
                  "content": [{"type": "tool_use", "name": "Bash"}]}}),  # no text
        _j.dumps({"type": "assistant", "message": {"role": "assistant",
                  "content": [{"type": "text", "text": "latest  reply\nline2"}]}}),
    ]))
    assert cli._last_assistant_text(str(tp)) == "latest reply line2"


def test_last_assistant_text_missing_file():
    assert cli._last_assistant_text("/no/such/transcript.jsonl") == ""


def test_stop_hook_template_records_say():
    from refmatrix import hooks
    from pathlib import Path
    block = hooks._claude_hook_block(Path("/proj/.refmatrix"))
    stop_cmds = [h["command"] for blk in block["hooks"]["Stop"]
                 for h in blk["hooks"]]
    assert any("focus hook --event say" in c for c in stop_cmds)


# ---- git milestone capture ----


def test_git_milestone_detects_mutating_ops():
    assert cli._git_milestone_subcmd("git commit -m x") == "commit"
    assert cli._git_milestone_subcmd("git -C /r push origin master") == "push"
    assert cli._git_milestone_subcmd("git merge --ff-only origin/master") == "merge"
    # read-only ops are NOT milestones
    assert cli._git_milestone_subcmd("git status --short") is None
    assert cli._git_milestone_subcmd("git log --oneline") is None
    assert cli._git_milestone_subcmd("echo git commit") is None  # not a git cmd


def test_tool_output_text_flattens():
    assert cli._tool_output_text({"stdout": "a", "stderr": "b"}) == "a\nb"
    assert cli._tool_output_text("plain") == "plain"
    assert cli._tool_output_text(None) == ""


# ---- focus summarize (STM → LTM digest) ----


def test_focus_digest_has_sections(tmp_path):
    from refmatrix.stm import Stm
    s = Stm(tmp_path / ".refmatrix", "sess")
    s.record("input", "build the thing")
    s.record("tool", "x", refs=["a.py", "b.py"])
    s.record("git", "git commit: [m abc] done", refs=["a.py"])
    s.record("input", "ship it")
    digest = cli._focus_digest(s)
    assert "# Session summary" in digest
    assert "## Top (by strength)" in digest      # strength-ranked top-N
    assert "1. `" in digest and "w=" in digest
    assert "## Milestones" in digest and "git commit" in digest
    assert "## Arc" in digest
    assert "build the thing" in digest and "ship it" in digest


# ---- compose: the shared CLI+MCP save/recall core ----


def test_compose_save_state_writes_handoff_and_index(tmp_path):
    from refmatrix.stm import Stm
    root = tmp_path / ".refmatrix"
    repo = tmp_path
    s = Stm(root, "sess-compose")
    s.record("input", "do work")
    s.record("tool", "x", refs=["a.py"])
    memdir = tmp_path / "memory"
    res = handoff.compose_save_state(
        s, root, repo=repo, memdir=memdir, today="2026-06-23",
        message="hand off", promote=False, dry_run=False)
    target = memdir / f"{res['mem_id']}.md"
    assert res["mem_id"] == "savestate_sesscompose"
    assert target.exists()
    assert "hand off" in target.read_text()
    assert (memdir / "MEMORY.md").read_text().count(f"{res['mem_id']}.md") == 1
    assert res["promoted"] is None  # promote=False


def test_compose_save_state_writes_updated_with_time_of_day(tmp_path):
    """Task 26.3 AC-1 (r2 s3): `updated:` is a full ISO datetime going forward, so two saves on
    one day are ordered by it; `created:` stays a frozen date. At HEAD both were `today`."""
    import re
    from refmatrix.stm import Stm
    root = tmp_path / ".refmatrix"
    s = Stm(root, "sess-upd")
    s.record("input", "work")
    res = handoff.compose_save_state(
        s, root, repo=tmp_path, memdir=tmp_path / "memory", today="2026-06-23",
        promote=False, dry_run=False)
    text = __import__("pathlib").Path(res["target"]).read_text()
    upd = re.search(r"^  updated: (\S+)$", text, re.M).group(1)
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}([+-]\d{2}:?\d{2}|Z)?", upd), upd
    assert re.search(r"^  created: 2026-06-23$", text, re.M), text


def test_compose_save_state_dry_run_writes_nothing(tmp_path):
    from refmatrix.stm import Stm
    root = tmp_path / ".refmatrix"
    s = Stm(root, "sess-dry")
    s.record("input", "peek")
    memdir = tmp_path / "memory"
    res = handoff.compose_save_state(
        s, root, repo=tmp_path, memdir=memdir, today="2026-06-23",
        promote=False, dry_run=True)
    assert res["dry_run"] is True
    assert 'gmd: "0.1"' in res["doc"]
    assert not memdir.exists()  # nothing written


def test_compose_recall_state_pulls_latest_handoff(tmp_path):
    from refmatrix.stm import Stm
    root = tmp_path / ".refmatrix"
    s = Stm(root, "sess-recall")
    s.record("input", "resume")
    memdir = tmp_path / "memory"
    memdir.mkdir()
    (memdir / "savestate_old.md").write_text(
        "---\nid: savestate_old\n---\n\n# Old handoff {#root}\n\nbody here\n")
    rep = handoff.compose_recall_state(s, root, repo=tmp_path, memdir=memdir)
    assert rep["session"] == "sess-recall"
    assert rep["savestate"]["id"] == "savestate_old"
    assert "body here" in rep["savestate"]["body"]
    assert "Old handoff" in rep["savestate"]["body"]
    assert rep["stm_digest"] is not None  # session has events
    assert isinstance(rep["anomalies"], list)
    assert rep["daemon"]["running"] is False  # no daemon for tmp root


def test_latest_savestate_head_caps_long_body(tmp_path):
    """A multi-KB handoff is capped to a head + a `memory get` pointer so
    recall-state stays a thin resume signal (cliquedb UX report 2026-07-09).
    Short handoffs pass through untouched."""
    memdir = tmp_path / "memory"
    memdir.mkdir()
    long_body = "# Save-state {#root}\n\n" + ("resume detail line\n" * 400)
    (memdir / "savestate_big.md").write_text(
        "---\nid: savestate_big\n---\n\n" + long_body)
    r = handoff._latest_savestate(memdir, head_chars=1800)
    assert r["truncated"] is True
    assert len(r["body"]) < 1800 + 120           # head + short pointer only
    assert "rmx memory get savestate_big" in r["body"]
    assert r["body"].startswith("# Save-state")   # current-state header kept


def test_latest_savestate_short_body_untouched(tmp_path):
    memdir = tmp_path / "memory"
    memdir.mkdir()
    (memdir / "savestate_s.md").write_text(
        "---\nid: savestate_s\n---\n\n# handoff {#root}\n\ntiny body\n")
    r = handoff._latest_savestate(memdir)
    assert r["truncated"] is False
    assert "tiny body" in r["body"]
    assert "truncated" not in r["body"]


def test_compose_recall_state_no_handoff(tmp_path):
    from refmatrix.stm import Stm
    root = tmp_path / ".refmatrix"
    s = Stm(root, "sess-empty")
    rep = handoff.compose_recall_state(
        s, root, repo=tmp_path, memdir=tmp_path / "memory")
    assert rep["savestate"] is None
    assert rep["stm_digest"] is None  # no events
    assert rep["recent_memories"] == []


# `test_finalize_runs_memory_bridge_over_the_handoff_dir` (a lambda in place
# of the bridge) graduated in plan-5 task 5.3 to
# tests/test_memory_bridge.py::test_finalize_save_state_bridges_the_handoff_dir_for_real
# (real spawned daemon, real ingest) and ::test_finalize_skips_the_bridge_on_sync_false_and_dry_run.


def test_sync_memory_dir_reports_missing_dir_not_raises(tmp_path):
    from refmatrix.cli import _sync_memory_dir
    out = _sync_memory_dir(tmp_path / "nope")
    assert out["error"] and "not found" in out["error"]
    assert out["report"] is None


def test_save_state_templates_never_install_the_dev_tree_into_deploy():
    """2026-09-14: the save-state feedback memory literally instructed
    `pip install -e /Users/tholley/claude_tools/refmatrix` into ~/refmatrix/.venv.
    The shipped command templates must describe deploy as ff + relaunch."""
    from pathlib import Path
    for f in (Path("src/refmatrix/templates/commands/save-state.md"),
              Path("src/refmatrix/templates/commands/commit-state.md")):
        text = f.read_text()
        assert "pip install -e /Users" not in text
        assert "claude_tools/refmatrix" not in text.replace("~/claude_tools", "")
    assert "rmx version -v" in Path("src/refmatrix/templates/commands/save-state.md").read_text()


def test_save_state_on_a_held_writer_queues_the_promote_and_exits_0():
    """task-hook-writes-queue AC-8 (L212, 2026-11-24; R11.4-R11.5). `rmx save-state` with the
    daemon's REAL writer held: the handoff file is written first (L203), then the promote
    queues instead of failing. The command exits 0 while the writer is still held, prints the
    queued note (`QUEUED_WRITE_MSG`) in place of `promoted … (id=…)`, and leaves one spool entry
    (`origin` "save-state", the digest's authoring time in `args.updated_at`). After the
    release the daemon's flush tick drains it and `rmx memory get` shows the digest. At the base
    the held writer fails the promote and the command exits 1 (`promote FAILED`).
    `--timeout 3` is the test-sized budget (the command's own knob)."""
    import json
    import os
    import re
    import uuid
    from pathlib import Path

    from refmatrix import stm as stm_mod
    from refmatrix import verbs
    from tests.held_writer import HeldWriterDaemon, flat, spool_files
    from tests.task21_1_support import run_rmx
    from tests.timing import wait_for

    root = Path(os.environ["REFMATRIX_ROOT"])
    sess = f"hwqac8{uuid.uuid4().hex[:6]}"
    name = "focus_summary_" + re.sub(r"[^A-Za-z0-9]+", "", sess)[:12]
    stm_mod.Stm(root, sess).record("input", "save the session with the writer held")
    memdir = root.parent / "mem"
    memdir.mkdir()
    with HeldWriterDaemon(root, flush_s=1.0) as hd:
        hd.hold()
        r = run_rmx(["save-state", "-s", sess, "--memory-dir", str(memdir), "--no-sync",
                     "--no-lint", "--timeout", "3"], root=root, RMX_SESSION=sess)
        out = flat(r.stdout + r.stderr)
        assert r.returncode == 0, f"save-state must queue the promote and exit 0: {out}"
        assert hd.is_held(), "save-state returned only after the writer was released"
        assert flat(verbs.QUEUED_WRITE_MSG.format(name=name)) in out, out
        assert "promote FAILED" not in out and not re.search(r"promoted \S+ \(id=", out), out
        assert list(memdir.rglob("savestate_*.md")), "the handoff file was not written"
        files = spool_files(root)
        assert len(files) == 1, files
        e = json.loads(files[0].read_text(encoding="utf-8"))
        assert (e["op"], e["name"], e["origin"]) == ("memory_add", name, "save-state"), e
        assert e["args"]["updated_at"] == e["ts"], e
        hd.release()
        wait_for(lambda: not spool_files(root), timeout=30.0,
                 what="the daemon's flush tick to drain the save-state promote")
        wait_for(lambda: (lambda p: p.returncode == 0
                          and f"Session summary — {sess}" in p.stdout)(
            run_rmx(["memory", "get", name], root=root)), timeout=30.0,
            what=f"`rmx memory get {name}` to show the digest")


# ---- task 26.5 (`rmx memory organise`): the bridge's root, and the organise line ----
# `workflow/plans/plan-26-memory-organisation-tasks/task-26.5-memory-organise-verb.md` `#red`
# R4, R16, on `tests/memory_organise_support.py`'s sandbox (a per-test HOME, throwaway stores,
# real daemons registered with `register_spawn`, the real CLI and MCP dispatcher).


def _mcp_save_state(args: dict) -> dict:
    import json
    from refmatrix import mcp as mcp_mod
    rep = mcp_mod.handle_message({"jsonrpc": "2.0", "id": 265, "method": "tools/call",
                                  "params": {"name": "rmx_save_state", "arguments": args}})
    res = rep.get("result") or {}
    text = " ".join(c.get("text", "") for c in res.get("content", []))
    assert res and res.get("isError") is not True, f"MCP rmx_save_state failed: {rep}"
    return json.loads(text)


def test_save_state_bridges_the_root_it_was_given(monkeypatch):
    """R4 (r2 m8, AC-1 `#d2-bridge`). MCP `rmx_save_state` with `root=beta`, from a process whose
    store is alpha (`REFMATRIX_ROOT`): the save-state's row and the memdir's other memory land in
    beta, none in alpha. At base `finalize_save_state` passes no root, so the bridge takes
    `cli._root()` and the rows land in alpha."""
    from refmatrix import stm
    from tests.memory_organise_support import gmd, make_org
    o = make_org(monkeypatch)
    try:
        o.start("alpha")
        o.start("beta")
        beta, sess = o.roots["beta"], "r4-265-bridge-root"
        stm.Stm(beta, sess).record("input", "save the session into beta")
        mem = o.memdir("beta")
        gmd(mem, "feedback_r4.md", mtype="feedback")
        body = _mcp_save_state({"root": str(beta), "session": sess, "memory_dir": str(mem),
                                "promote": False, "lint": False})
        mem_id = body["mem_id"]
        rows_b, rows_a = o.rows("beta"), o.rows("alpha")
        assert not ({mem_id, "feedback_r4"} & set(rows_a)), \
            f"the bridge wrote the caller's store alpha: {sorted(rows_a)}"
        assert {mem_id, "feedback_r4"} <= set(rows_b), \
            f"the bridge did not write the given root beta: {sorted(rows_b)}"
    finally:
        o.stop_all()


def _has_organise_line(stream: str) -> bool:
    return any(ln.startswith("organise:") for ln in stream.splitlines())



@pytest.mark.timeout(900)
@pytest.mark.parametrize("case", ["plain", "incomplete", "precompact", "no-sync", "flat-dir",
                                  "mcp-verb"])
def test_save_state_prints_the_organise_line_on_stderr_only(monkeypatch, case):
    """R16 (AC-6 `#d7-body`, Q318). In a marked dir, `rmx save-state` prints the check's
    one-line `organise:` summary on stderr, never stdout, also when it ends in
    `SaveStateIncompleteError`; never on `--precompact` (its stdout becomes summary text), not
    under `--no-sync`, not in a flat dir; the MCP verb's result carries `organise`. Each
    absence case first runs a control save in the marked dir that must print the line, so the
    absence is the case's and not a missing feature. At base there is no line."""
    import json
    import subprocess
    from refmatrix import stm
    from tests.memory_organise_support import MARKER, make_org, organised_memdir, said
    o = make_org(monkeypatch)
    try:
        beta, sess = o.roots["beta"], f"r16-265-{case}"
        if case != "incomplete":
            o.start("beta")
        stm.Stm(beta, sess).record("input", "save the session in a marked memory dir")
        mem = organised_memdir(o.memdir("beta"))
        o.bridge("beta", mem)

        def save(*extra, **env):
            return o.rmx("save-state", "-s", sess, "--memory-dir", str(mem), "--no-lint",
                         *extra, caller="beta", **env)

        if case in ("precompact", "no-sync", "flat-dir"):
            ctl = save("--no-promote")
            assert ctl.returncode == 0 and _has_organise_line(ctl.stderr), \
                f"control: a plain save in a marked dir printed no organise line\n{said(ctl)}"
        if case == "plain":
            cp = save("--no-promote")
            assert cp.returncode == 0, said(cp)
            assert _has_organise_line(cp.stderr), f"no organise line on stderr\n{said(cp)}"
            assert not _has_organise_line(cp.stdout), f"an organise line on stdout\n{said(cp)}"
        elif case == "incomplete":
            # The memory bridge is REFUSED (a real state: beta's catalog is committed to git,
            # as in `test_git_hooks_and_store_guard.py`'s `tracked_repo`; no daemon), so the
            # save ends in `SaveStateIncompleteError` after the handoff file is written.
            def git(*args):
                subprocess.run(["git", "-C", str(beta.parent), "-c", "user.name=t", "-c",
                                "user.email=t@t", "-c", "commit.gpgsign=false", *args],
                               check=True, capture_output=True, timeout=60)
            git("init", "-q", "--template=")
            git("add", "-A")
            git("commit", "-q", "-m", "the store committed")
            cp = save("--no-promote")
            assert cp.returncode != 0 and "Error:" in cp.stderr, \
                f"fixture: the save did not end incomplete\n{said(cp)}"
            assert _has_organise_line(cp.stderr), f"no organise line on stderr\n{said(cp)}"
            assert not _has_organise_line(cp.stdout), f"an organise line on stdout\n{said(cp)}"
        elif case == "precompact":
            env = json.dumps({"session_id": sess, "hook_event_name": "PreCompact",
                              "trigger": "manual"})
            cp = o.rmx("save-state", "--precompact", "--memory-dir", str(mem), caller="beta",
                       input=env)
            assert not _has_organise_line(cp.stdout) and not _has_organise_line(cp.stderr), \
                f"--precompact printed an organise line\n{said(cp)}"
        elif case == "no-sync":
            cp = save("--no-promote", "--no-sync")
            assert cp.returncode == 0, said(cp)
            assert not _has_organise_line(cp.stdout + cp.stderr), \
                f"--no-sync printed an organise line\n{said(cp)}"
        elif case == "flat-dir":
            (mem / MARKER).unlink()
            cp = save("--no-promote")
            assert cp.returncode == 0, said(cp)
            assert not _has_organise_line(cp.stdout + cp.stderr), \
                f"a flat dir printed an organise line\n{said(cp)}"
        else:
            body = _mcp_save_state({"root": str(beta), "session": sess,
                                    "memory_dir": str(mem), "promote": False, "lint": False})
            line = body.get("organise")
            assert isinstance(line, str) and line.strip(), \
                f"the verb's result carries no organise line: {sorted(body)}"
    finally:
        o.stop_all()
