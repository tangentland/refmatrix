"""Tests for incremental sync, weighted links, semantic ingest, hooks."""
from __future__ import annotations

import json
import os
import subprocess
import time
from pathlib import Path

import pytest

from refmatrix.hooks import install
from refmatrix.ingest import _ingest_python_semantics, ingest_path
from refmatrix.query import QueryEngine
from refmatrix.store import Store
from refmatrix.sync import enqueue, flush_queue, sync_files, sync_since


@pytest.fixture
def store(tmp_path):
    s = Store(tmp_path / ".refmatrix")
    s.init()
    yield s
    s.close()


# --- weighted ---------------------------------------------------------------


def test_weighted_link_and_top(store):
    parser = store.add_concept("parser")
    a = store.upsert_entity(kind="code", name="a.py")
    b = store.upsert_entity(kind="code", name="b.py")
    c = store.upsert_entity(kind="code", name="c.py")
    store.weighted_link("mentions", parser, a, weight=1.0)
    store.weighted_link("mentions", parser, b, weight=5.0)
    store.weighted_link("mentions", parser, c, weight=3.0)
    rows = store.top_weighted("mentions", parser, k=2)
    assert [eid for eid, _ in rows] == [b, c]
    assert store.get_weight("mentions", parser, b) == 5.0


# --- purge / forward index --------------------------------------------------


def test_purge_entity_clears_all_bitmaps(store):
    parser = store.add_concept("parser")
    tokenizer = store.add_concept("tokenizer")
    foo = store.upsert_entity(kind="code", name="foo.py", path="/x/foo.py")
    store.link("defines", parser, foo)
    store.link("mentions", tokenizer, foo)
    n = store.purge_entity(foo)
    assert n >= 2
    qe = QueryEngine(store)
    assert len(qe.run("defines:parser")) == 0
    assert len(qe.run("mentions:tokenizer")) == 0


def test_purge_path_removes_file_and_function_entities(store):
    foo_file = store.upsert_entity(kind="code", name="foo.py", path="/x/foo.py")
    foo_run = store.upsert_entity(kind="code", name="foo.py::run", path="/x/foo.py")
    other = store.upsert_entity(kind="code", name="bar.py", path="/x/bar.py")
    parser = store.add_concept("parser")
    store.link("defines", parser, foo_file)
    store.link("defines", parser, foo_run)
    store.link("defines", parser, other)
    store.purge_path("/x/foo.py")
    qe = QueryEngine(store)
    remaining = qe.run("defines:parser")
    assert other in remaining
    assert foo_file not in remaining
    assert foo_run not in remaining


# --- sync -------------------------------------------------------------------


def test_sync_files_handles_create_and_delete(tmp_path):
    proj = tmp_path / "proj"
    proj.mkdir()
    f = proj / "foo.py"
    f.write_text("x = 1\n")
    s = Store(tmp_path / ".refmatrix")
    s.init()
    report = sync_files(s, [str(f)], project_root=proj)
    assert report["added"] == 1
    rel = "foo.py"
    assert s.get_entity("code", rel) is not None
    f.unlink()
    report = sync_files(s, [str(f)], project_root=proj)
    assert report["purged"] == 1
    assert s.get_entity("code", rel) is None
    s.close()


def test_sync_files_skips_unsupported_ext(tmp_path):
    proj = tmp_path / "proj"
    proj.mkdir()
    f = proj / "thing.bin"
    f.write_text("xxx")
    s = Store(tmp_path / ".refmatrix")
    s.init()
    report = sync_files(s, [str(f)], project_root=proj)
    assert report["added"] == 0
    assert report["purged"] == 0
    s.close()


def test_queue_enqueue_and_flush(tmp_path):
    proj = tmp_path / "proj"
    proj.mkdir()
    a = proj / "a.py"; a.write_text("# a")
    b = proj / "b.py"; b.write_text("# b")
    s = Store(tmp_path / ".refmatrix")
    s.init()
    enqueue(s.root, [str(a), str(b), str(a)])  # dedup
    report = flush_queue(s, project_root=proj)
    assert report["added"] == 2
    assert not (s.root / "dirty.queue").exists()
    s.close()


def test_queue_clear_discards_without_ingesting(tmp_path):
    """`rmx queue clear` (default) drops dirty.queue without opening the
    catalog — abandons the pending backlog."""
    from click.testing import CliRunner
    from refmatrix.cli import main as cli_main

    root = tmp_path / ".refmatrix"
    s = Store(root)
    s.init()
    s.close()
    a = tmp_path / "a.py"; a.write_text("# a")
    b = tmp_path / "b.py"; b.write_text("# b")
    enqueue(root, [str(a), str(b)])
    monkeypatch_env = {"REFMATRIX_ROOT": str(root)}
    old = os.environ.get("REFMATRIX_ROOT")
    os.environ.update(monkeypatch_env)
    try:
        r = CliRunner().invoke(cli_main, ["queue", "clear", "-y"])
    finally:
        if old is None:
            os.environ.pop("REFMATRIX_ROOT", None)
        else:
            os.environ["REFMATRIX_ROOT"] = old
    assert r.exit_code == 0, r.output
    assert "cleared 2 pending path" in r.output
    assert not (root / "dirty.queue").exists()


def test_vacuum_batch_drains_missing_tracked_files(tmp_path):
    """A relocated tree leaves tracked_files rows pointing at vanished paths
    (status='missing'); vacuum must batch-purge them so stale_files drains,
    while surviving files keep their entities."""
    proj = tmp_path / "proj"
    proj.mkdir()
    keep = proj / "keep.py"; keep.write_text("def foo():\n    return 1\n")
    gone = proj / "gone.py"; gone.write_text("def bar():\n    return 2\n")
    s = Store(tmp_path / ".refmatrix")
    s.init()
    sync_files(s, [str(keep), str(gone)], project_root=proj)
    assert s.stale_files() == []
    gone.unlink()
    stale = s.stale_files()
    assert len(stale) == 1 and stale[0]["status"] == "missing"
    rep = s.vacuum()
    assert rep["files_purged"] == 1
    assert s.stale_files() == []
    # keep.py's entity survives the vacuum.
    assert s.stats()["entities"].get("code", 0) >= 1
    s.close()


def test_sync_enqueues_when_daemon_down_on_managed_store(tmp_path, monkeypatch):
    """A daemon-managed store with the daemon unreachable must NOT open the
    catalog on `rmx sync` — it enqueues for the daemon instead. This breaks
    the deadlock where a post-commit `rmx sync` grabbed catalog.duckdb and
    blocked the daemon from (re)starting."""
    from click.testing import CliRunner
    from refmatrix.cli import main as cli_main
    import refmatrix.daemon as daemon_mod
    import refmatrix.launchctl as lc

    root = tmp_path / ".refmatrix"
    s = Store(root)
    s.init()
    s.close()
    f = tmp_path / "foo.py"
    f.write_text("# x\n")

    # Daemon down, but the store is daemon-managed.
    monkeypatch.setattr(daemon_mod, "ping", lambda *a, **k: False)
    monkeypatch.setattr(lc, "is_installed", lambda *a, **k: True)
    monkeypatch.setenv("REFMATRIX_ROOT", str(root))

    r = CliRunner().invoke(cli_main, ["sync", "--files", str(f)])
    assert r.exit_code == 0, r.output
    assert "enqueued" in r.output and "daemon down" in r.output
    # Path landed in the queue; the catalog was never opened for the sync.
    queued = (root / "dirty.queue").read_text()
    assert str(f.resolve()) in queued


# bug-677 (bsd-350, 2026-12-08): the edit enqueue takes only the store's own paths. The cases:
# where the edited file lives, and whether the session's store owns it.
# bsd-677 S1: `dotdot-escape` and `symlink-out` pin the predicate's `.resolve()` (a path is judged
# where it lands); M1: `case-variant` is the project's own dir in another letter case (APFS).
_ENQUEUE_CASES = [("project", True), ("own-memory-dir", True), ("sibling-clone", False),
                  ("private-tmp", False), ("other-project", False), ("other-memory-dir", False),
                  ("dotdot-escape", False), ("symlink-out", False), ("case-variant", False)]


@pytest.mark.parametrize("entry", ["cli", "hook"])
@pytest.mark.parametrize("where, owned", _ENQUEUE_CASES, ids=[w for w, _ in _ENQUEUE_CASES])
def test_edit_enqueue_takes_only_the_stores_own_paths(entry, where, owned):
    """bug-677: `rmx sync --enqueue-only -f <path>`, run as the PostToolUse edit hook runs it
    (`cli`: the command from the project dir with no `REFMATRIX_ROOT`; `hook`: the GENERATED
    `Edit|Write|...` entry under `/bin/bash -c`, the envelope on stdin), enqueues a path in the
    store's project tree or its project's memory dir, and refuses a path in a sibling clone, under
    `/private/tmp`, in another project's tree (its own `.refmatrix`) or another project's memory
    dir: not on `dirty.queue`, ONE `hook` row of `hook_failures.jsonl` naming it (the verb's;
    `_counted` adds none, the command exits 0), and the SessionStart report says it. Before the
    fix every path was queued and the next flush indexed it (809 clone and 44 `/private/tmp`
    entities in the dev store)."""
    import shutil
    import tempfile
    from refmatrix import discovery, instructions, jsonl_ledger
    from tests import task21_1_support as h
    root = Path(os.environ["REFMATRIX_ROOT"])
    proj = root.parent
    outside = Path(tempfile.mkdtemp(prefix="r677-", dir="/private/tmp"))
    projects = Path.home() / ".claude" / "projects"
    # (the edited path, the dir removed after the test besides `outside`)
    files = {
        "project": (proj / "src677.py", None),
        "own-memory-dir": (projects / discovery.projects_slug(proj) / "memory" / "m677.md",
                           projects / discovery.projects_slug(proj)),
        "sibling-clone": (proj.parent / f"{proj.name}-clone677" / "src" / "x.py",
                          proj.parent / f"{proj.name}-clone677"),
        "private-tmp": (outside / "scratchpad" / "probe.py", None),
        "other-project": (outside / "other" / "src" / "x.py", None),
        "other-memory-dir": (projects / "-Users-someone-other677" / "memory" / "m677.md",
                             projects / "-Users-someone-other677"),
        "dotdot-escape": (proj / "docs677" / ".." / ".." / f"{proj.name}-dd677" / "x.py",
                          proj.parent / f"{proj.name}-dd677"),
        "symlink-out": (proj / "link677" / "x.py", None),
        "case-variant": (Path(str(proj).swapcase()) / "src677c.py", None),
    }
    (outside / "other" / ".refmatrix").mkdir(parents=True)
    (proj / "docs677").mkdir()
    (outside / "linked").mkdir()
    (proj / "link677").symlink_to(outside / "linked", target_is_directory=True)
    target, extra = files[where]
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("# bug-677\n", encoding="utf-8")
    assert target.exists(), f"fixture: {target} not written (a case-sensitive volume?)"
    # As Claude Code runs the hook: cwd = the project, no `REFMATRIX_ROOT` (the store is found
    # from the cwd), the sandbox `HOME`.
    child_env = h.clean_env(HOME=os.environ["HOME"], REFMATRIX_ROOT=None)
    try:
        if entry == "cli":
            r = subprocess.run([h.rmx_bin(), "sync", "--enqueue-only", "-f", str(target)],
                               cwd=str(proj), env=child_env, capture_output=True, text=True,
                               timeout=120)
        else:
            cmds = [c for _ev, m, c in h.hook_entries(root, "PostToolUse")
                    if "--enqueue-only" in c and m and "Write" in m]
            assert len(cmds) == 1, f"fixture: the edit enqueue entry: {cmds}"
            env = {"session_id": "s677", "hook_event_name": "PostToolUse", "tool_name": "Write",
                   "tool_input": {"file_path": str(target)}}
            # The entry backgrounds its work (`( ... ) & disown`) but keeps the pipes, so the
            # run returns when the enqueue has finished.
            r = subprocess.run(["/bin/bash", "-c", cmds[0]], input=json.dumps(env),
                               cwd=str(proj), env=child_env, capture_output=True, text=True,
                               timeout=120)
        assert r.returncode == 0, (r.stdout, r.stderr)
        q = root / "dirty.queue"
        queued = {str(Path(x).resolve()) for x in
                  (q.read_text().splitlines() if q.exists() else []) if x}
        rows, _bad = jsonl_ledger.read(root / instructions.HOOK_FAILURES_REL)
        hook_rows = [x for x in rows if x.get("kind") == "hook"]
        if owned:
            assert str(target.resolve()) in queued, f"{where}: not enqueued: {queued} {r.stderr}"
            assert hook_rows == [], f"{where}: a refusal row for an owned path: {hook_rows}"
            return
        assert str(target.resolve()) not in queued, f"{where}: enqueued into the store: {queued}"
        assert len(hook_rows) == 1, f"{where}: one row expected: {hook_rows}"
        row = hook_rows[0]
        assert row["hook"] == "sync enqueue" and str(target) in row["stderr"], row
        why = ("in another letter case" if where == "case-variant"
               else "outside the store's project")
        assert why in row["stderr"], f"{where}: the reason is not said: {row}"
        if entry == "cli":
            assert str(target) in r.stderr, f"{where}: the refusal is not said: {r.stderr}"
        lines, problems = instructions.failure_report(root)
        said = [ln for ln in lines if ln.startswith("rmx hooks: 1 hook command failure ")]
        assert len(said) == 1 and str(target) in said[0], (lines, problems)
    finally:
        shutil.rmtree(outside, ignore_errors=True)
        if extra is not None:
            shutil.rmtree(extra, ignore_errors=True)


def test_flush_drops_a_line_queued_outside_the_project_before_the_check():
    """bsd-677 S2: a line an older `rmx` queued before the enqueue's check (a raw `enqueue`, as
    the deployed hook route and the mod wrote them) is not indexed by `rmx sync --flush-queue`
    (the Stop hook's flush, run in-process with no daemon): the project's line is synced, the
    clone's is dropped from the queue, ONE `sync flush` `hook` row names it, and the SessionStart
    report says it. Before the fold the flush indexed every queued line."""
    import shutil
    import tempfile
    from refmatrix import instructions, jsonl_ledger
    from tests import task21_1_support as h
    root = Path(os.environ["REFMATRIX_ROOT"])
    proj = root.parent
    outside = Path(tempfile.mkdtemp(prefix="r677f-", dir="/private/tmp"))
    inside, clone = proj / "in677.py", outside / "clone" / "src" / "out677.py"
    clone.parent.mkdir(parents=True)
    for f in (inside, clone):
        f.write_text("def f677():\n    return 1\n", encoding="utf-8")
    enqueue(root, [str(inside), str(clone)])
    try:
        r = subprocess.run([h.rmx_bin(), "sync", "--flush-queue", "--project-root", str(proj)],
                           cwd=str(proj), env=h.clean_env(HOME=os.environ["HOME"],
                                                          REFMATRIX_ROOT=None),
                           capture_output=True, text=True, timeout=180)
        assert r.returncode == 0, (r.stdout, r.stderr)
        assert not (root / "dirty.queue").exists(), (root / "dirty.queue").read_text()
        s = Store(root)
        try:
            assert s.get_tracked_mtime(str(inside.resolve())) is not None, "the project's line"
            assert s.get_tracked_mtime(str(clone.resolve())) is None, "the clone's line synced"
        finally:
            s.close()
        rows, _bad = jsonl_ledger.read(root / instructions.HOOK_FAILURES_REL)
        hook_rows = [x for x in rows if x.get("kind") == "hook"]
        assert len(hook_rows) == 1 and hook_rows[0]["hook"] == "sync flush", hook_rows
        assert str(clone) in hook_rows[0]["stderr"], hook_rows
        lines, problems = instructions.failure_report(root)
        assert any(ln.startswith("rmx hooks: 1 hook command failure ") and str(clone) in ln
                   for ln in lines), (lines, problems)
    finally:
        shutil.rmtree(outside, ignore_errors=True)


def test_sync_since_via_real_git(tmp_path):
    if subprocess.run(["git", "--version"], capture_output=True).returncode != 0:
        pytest.skip("git not available")
    proj = tmp_path / "proj"
    proj.mkdir()
    env = {**os.environ,
           "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
    def run(*args):
        subprocess.run(["git", "-C", str(proj), *args], env=env, check=True,
                       capture_output=True)
    run("init", "-q", "-b", "main")
    (proj / "a.py").write_text("# a")
    run("add", "a.py")
    run("commit", "-q", "-m", "init")
    (proj / "b.py").write_text("# b")
    run("add", "b.py")
    run("commit", "-q", "-m", "add b")
    s = Store(proj / ".refmatrix")
    s.init()
    report = sync_since(s, "HEAD~1", project_root=proj)
    assert report["added"] == 1  # only b.py changed in HEAD~1..HEAD
    s.close()


# --- semantic ---------------------------------------------------------------


def test_python_semantic_ingest(tmp_path, store):
    proj = tmp_path
    f = proj / "mod.py"
    f.write_text(
        'import json\n'
        'from collections import Counter\n'
        '\n'
        'def parse(text):\n'
        '    """Parse the input text into tokens via the tokenizer."""\n'
        '    return Counter(text)\n'
    )
    n = _ingest_python_semantics(store, f, proj)
    assert n > 0
    qe = QueryEngine(store)
    # imports get namespaced under 'import/'
    json_concept = store.get_entity("concept", "import/json")
    coll_concept = store.get_entity("concept", "import/collections")
    assert json_concept is not None and coll_concept is not None
    # the bare 'json' must NOT exist — that's the whole point of namespacing,
    # so user-added json concepts don't collide with auto-imported ones.
    assert store.get_entity("concept", "json") is None
    file_e = store.get_entity("code", "mod.py")
    assert file_e is not None
    imports_json = qe.run("imports:import/json")
    assert file_e.id in imports_json
    # docstring keyword 'tokenizer' becomes a 'keyword/' namespaced concept
    tok = store.get_entity("concept", "keyword/tokenizer")
    assert tok is not None
    assert store.get_entity("concept", "tokenizer") is None
    func_e = store.get_entity("code", "mod.py::parse")
    assert func_e is not None
    mentions_tok = qe.run("mentions:keyword/tokenizer")
    assert func_e.id in mentions_tok
    # evidence was recorded
    ev = store.get_evidence(file_e.id, linkage="imports", concept_id=json_concept.id)
    assert ev and ev[0]["line"] is not None


# --- hooks ------------------------------------------------------------------


def test_install_hooks_dry_run_lists_targets(tmp_path):
    proj = tmp_path / "proj"
    (proj / ".git").mkdir(parents=True)
    rmx = proj / ".refmatrix"
    rmx.mkdir()
    out = install(project_root=proj, refmatrix_root=rmx, apply=False)
    txt = "\n".join(out)
    assert "post-commit" in txt
    assert "post-merge" in txt
    assert "settings.local.json" in txt or "user scope" in txt
    assert "dry-run" in txt
    # no actual files written
    assert not (proj / ".git" / "hooks" / "post-commit").exists()
    assert not (proj / ".claude" / "settings.local.json").exists()


def test_install_hooks_apply_writes_executable_scripts(tmp_path):
    proj = tmp_path / "proj"
    (proj / ".git").mkdir(parents=True)
    rmx = proj / ".refmatrix"
    rmx.mkdir()
    install(project_root=proj, refmatrix_root=rmx, apply=True)
    pc = proj / ".git" / "hooks" / "post-commit"
    assert pc.exists()
    assert os.access(pc, os.X_OK)
    # 0.67: the rmx hook block is written to the committed settings.json;
    # settings.local.json keeps only per-machine keys (env).
    settings = proj / ".claude" / "settings.json"
    assert settings.exists()
    data = json.loads(settings.read_text())
    assert "PostToolUse" in data["hooks"]
    assert "Stop" in data["hooks"]


def test_tldr_warm_invokes_binary_and_ingests(tmp_path, monkeypatch):
    """tldr-warm shells out to `tldr warm`, then ingests the resulting cache."""
    import json
    import subprocess
    from click.testing import CliRunner

    from refmatrix.cli import main as cli_main

    proj = tmp_path / "proj"
    proj.mkdir()
    rmx_root = proj / ".refmatrix"
    rmx_root.mkdir()
    Store(rmx_root).init()

    fake_bin = tmp_path / "fake-tldr"
    fake_bin.write_text("# placeholder")
    fake_bin.chmod(0o755)

    invoked: list[list[str]] = []
    real_run = subprocess.run

    def fake_run(cmd, *args, **kwargs):
        # Scoped to the tldr binary (bug-212 r2, 2026-11-13): `_store_rw()` now asks git
        # whether the catalog is tracked (`store.git_tracked_catalogs`) before it opens, and a
        # global fake answered that probe with an object lacking `stdout`. Every other argv
        # runs for real, so the store's own git probe is not faked.
        if not cmd or str(cmd[0]) != str(fake_bin):
            return real_run(cmd, *args, **kwargs)
        invoked.append(cmd)
        # simulate tldr warm: drop a call_graph.json into the project
        cache = proj / ".tldr" / "cache"
        cache.mkdir(parents=True, exist_ok=True)
        (cache / "call_graph.json").write_text(json.dumps({
            "edges": [{"from_file": "a.py", "from_func": "f",
                       "to_file": "b.py", "to_func": "g"}],
            "languages": ["python"],
        }))
        class R:
            returncode = 0
        return R()

    monkeypatch.setattr(subprocess, "run", fake_run)
    monkeypatch.setenv("REFMATRIX_ROOT", str(rmx_root))

    runner = CliRunner()
    result = runner.invoke(
        cli_main,
        ["tldr-warm", str(proj), "--tldr-bin", str(fake_bin), "--lang", "python"],
    )
    assert result.exit_code == 0, result.output
    assert invoked, "the tldr binary was never invoked"
    assert len(invoked) == 1, f"the tldr binary ran {len(invoked)} times: {invoked}"
    cmd = invoked[0]
    assert cmd[0] == str(fake_bin)
    assert cmd[1] == "warm"
    assert "--lang" in cmd and "python" in cmd
    # ingest happened: a.py and b.py exist as code entities, plus f and g concepts
    s = Store(rmx_root)
    s._connect()
    assert s.get_entity("code", "a.py") is not None
    assert s.get_entity("concept", "f") is not None
    assert s.get_entity("concept", "g") is not None
    s.close()


def test_tldr_warm_errors_when_binary_missing(tmp_path, monkeypatch):
    import shutil
    from click.testing import CliRunner
    from refmatrix.cli import main as cli_main

    proj = tmp_path / "proj"
    proj.mkdir()
    rmx_root = proj / ".refmatrix"
    rmx_root.mkdir()
    Store(rmx_root).init()

    monkeypatch.setattr(shutil, "which", lambda _: None)
    monkeypatch.delenv("REFMATRIX_TLDR_BIN", raising=False)
    monkeypatch.setenv("REFMATRIX_ROOT", str(rmx_root))

    runner = CliRunner()
    result = runner.invoke(cli_main, ["tldr-warm", str(proj)])
    assert result.exit_code != 0
    assert "tldr" in result.output.lower()


def test_install_hooks_writes_claude_briefing(tmp_path):
    proj = tmp_path / "proj"
    (proj / ".git").mkdir(parents=True)
    rmx = proj / ".refmatrix"
    rmx.mkdir()
    out = install(project_root=proj, refmatrix_root=rmx, apply=True)
    briefing = rmx / "CLAUDE.md"
    assert briefing.exists()
    text = briefing.read_text()
    # core triggers should be present
    assert "rmx context" in text
    assert "rmx neighbors" in text
    assert "rmx sync --flush-queue" in text
    assert "DSL" in text and "PQL" in text
    # the suggestion to import is printed but the project CLAUDE.md is NOT written
    assert not (proj / "CLAUDE.md").exists()
    flat = "\n".join(out)
    assert "@.refmatrix/CLAUDE.md" in flat


def test_install_hooks_briefing_respects_force(tmp_path):
    proj = tmp_path / "proj"
    (proj / ".git").mkdir(parents=True)
    rmx = proj / ".refmatrix"
    rmx.mkdir()
    briefing = rmx / "CLAUDE.md"
    briefing.write_text("# my own notes")
    install(project_root=proj, refmatrix_root=rmx, apply=True)
    assert briefing.read_text() == "# my own notes"
    install(project_root=proj, refmatrix_root=rmx, apply=True, force=True)
    assert "rmx context" in briefing.read_text()


def test_install_hooks_no_briefing_flag(tmp_path):
    proj = tmp_path / "proj"
    (proj / ".git").mkdir(parents=True)
    rmx = proj / ".refmatrix"
    rmx.mkdir()
    install(project_root=proj, refmatrix_root=rmx, apply=True, briefing=False)
    assert not (rmx / "CLAUDE.md").exists()


def test_install_hooks_no_overwrite_without_force(tmp_path):
    proj = tmp_path / "proj"
    (proj / ".git" / "hooks").mkdir(parents=True)
    pc = proj / ".git" / "hooks" / "post-commit"
    pc.write_text("# user's own hook")
    rmx = proj / ".refmatrix"
    rmx.mkdir()
    install(project_root=proj, refmatrix_root=rmx, apply=True)
    assert pc.read_text() == "# user's own hook"
    install(project_root=proj, refmatrix_root=rmx, apply=True, force=True)
    assert "rmx sync" in pc.read_text()


# --- llm-tldr semantic metadata ingester -----------------------------------


def _write_metadata(proj: Path, units: list[dict]) -> None:
    cache = proj / ".tldr" / "cache" / "semantic"
    cache.mkdir(parents=True)
    (cache / "metadata.json").write_text(json.dumps({
        "units": units, "model": "test", "dimension": 0, "count": len(units),
    }))


def test_ingest_metadata_creates_units_concepts_and_kind(tmp_path):
    proj = tmp_path / "proj"
    proj.mkdir()
    (proj / "a.py").write_text("def foo():\n    bar()\n")
    (proj / "b.py").write_text("def bar(): pass\n")
    _write_metadata(proj, [
        {
            "name": "foo",
            "qualified_name": "a.py.foo",
            "file": "a.py",
            "line": 1,
            "language": "python",
            "unit_type": "function",
            "signature": "def foo() -> None",
            "docstring": "",
            "calls": ["bar"],
            "called_by": [],
            "dependencies": "",
        },
        {
            "name": "bar",
            "qualified_name": "b.py.bar",
            "file": "b.py",
            "line": 1,
            "language": "python",
            "unit_type": "function",
            "signature": "def bar() -> None",
            "docstring": "",
            "calls": [],
            "called_by": ["foo"],
            "dependencies": "",
        },
    ])
    s = Store(proj / ".refmatrix")
    s.init()
    n = ingest_path(s, proj)
    assert n == 2

    # qualified-name unit entities
    foo_unit = s.get_entity("code", "a.py.foo")
    bar_unit = s.get_entity("code", "b.py.bar")
    assert foo_unit is not None and foo_unit.tldr == "def foo() -> None"
    assert foo_unit.meta.get("unit_type") == "function"
    assert bar_unit is not None

    # bare-name concepts collide with what user concepts would use
    foo_concept = s.get_entity("concept", "foo")
    bar_concept = s.get_entity("concept", "bar")
    assert foo_concept is not None and bar_concept is not None

    # kind/function categorical concept exists and links to both units
    qe = QueryEngine(s)
    is_a_function = qe.run("is_a:kind/function")
    assert foo_unit.id in is_a_function
    assert bar_unit.id in is_a_function

    # calls linkage: bar concept's `calls` bitmap holds foo (the caller)
    calls_bar = s.load_bitmap("calls", bar_concept.id)
    assert foo_unit.id in calls_bar


def test_ingest_metadata_aggregates_dependencies_per_file(tmp_path):
    proj = tmp_path / "proj"
    proj.mkdir()
    (proj / "x.py").write_text("import os\nimport sys\n")
    _write_metadata(proj, [
        {
            "name": "alpha",
            "qualified_name": "x.py.alpha",
            "file": "x.py",
            "line": 1,
            "language": "python",
            "unit_type": "function",
            "signature": "def alpha()",
            "docstring": "",
            "calls": [],
            "called_by": [],
            "dependencies": "os, sys",
        },
        {
            "name": "beta",
            "qualified_name": "x.py.beta",
            "file": "x.py",
            "line": 5,
            "language": "python",
            "unit_type": "function",
            "signature": "def beta()",
            "docstring": "",
            "calls": [],
            "called_by": [],
            "dependencies": "os, json",  # 'os' duplicated, 'json' new
        },
    ])
    s = Store(proj / ".refmatrix")
    s.init()
    ingest_path(s, proj)

    file_e = s.get_entity("code", "x.py")
    assert file_e is not None

    # Aggregated to file-level: os, sys, json all link the file once
    for mod in ("os", "sys", "json"):
        cid = s.get_entity("concept", f"import/{mod}")
        assert cid is not None, f"missing import/{mod}"
        bm = s.load_bitmap("imports", cid.id)
        assert file_e.id in bm

    # Dedup check: 'os' appears in two units but only once on the file
    os_concept = s.get_entity("concept", "import/os")
    bm = s.load_bitmap("imports", os_concept.id)
    assert len(bm) == 1


def test_ingest_metadata_skips_blocklisted_callees(tmp_path):
    proj = tmp_path / "proj"
    proj.mkdir()
    (proj / "x.py").write_text("class Foo: ...\n")
    _write_metadata(proj, [
        {
            "name": "Foo",
            "qualified_name": "x.py.Foo",
            "file": "x.py",
            "line": 1,
            "language": "python",
            "unit_type": "class",
            "signature": "class Foo",
            "docstring": "",
            "calls": ["__init__", "real_helper"],
            "called_by": [],
            "dependencies": "",
        },
    ])
    s = Store(proj / ".refmatrix")
    s.init()
    ingest_path(s, proj)
    # __init__ should NOT have created a concept
    assert s.get_entity("concept", "__init__") is None
    # real_helper should
    assert s.get_entity("concept", "real_helper") is not None


def test_ingest_auto_prefers_metadata_over_call_graph(tmp_path):
    """When both metadata.json and call_graph.json exist, metadata wins."""
    proj = tmp_path / "proj"
    proj.mkdir()
    # Sentinel call_graph.json with a unique entity name we can detect.
    cache = proj / ".tldr" / "cache"
    cache.mkdir(parents=True)
    (cache / "call_graph.json").write_text(json.dumps({
        "edges": [{
            "from_file": "legacy.py", "from_func": "from_callgraph",
            "to_file": "legacy.py", "to_func": "to_callgraph",
        }],
    }))
    # Metadata with a different sentinel
    _write_metadata(proj, [{
        "name": "from_metadata",
        "qualified_name": "new.py.from_metadata",
        "file": "new.py",
        "line": 1,
        "language": "python",
        "unit_type": "function",
        "signature": "def from_metadata()",
        "docstring": "",
        "calls": [],
        "called_by": [],
        "dependencies": "",
    }])
    s = Store(proj / ".refmatrix")
    s.init()
    ingest_path(s, proj, source="auto")
    assert s.get_entity("code", "new.py.from_metadata") is not None
    # Old call_graph entity must NOT have been created (auto stops at metadata)
    assert s.get_entity("code", "legacy.py::from_callgraph") is None


# --- cooperative shutdown ---------------------------------------------------


@pytest.mark.parametrize("where", ["in-the-walk", "in-the-markdown-batch"])
def test_sync_files_cooperative_cancel(tmp_path, where):
    """A cancel bounds a sync's work and loses no path (bug-669, bsd-331 pass 2 P2-S1; the
    contract restated for 33.1 fix round 331b, where every markdown file takes the GMD batch).
    Through `flush_queue` (the watch flush's route) over 8 plain markdown files:

    - in-the-walk: the cancel fires during the per-file walk, after 3 files were gathered for
      the batch. Nothing is ingested; all 8 are unstarted;
    - in-the-markdown-batch: the walk gathers all 8, and the cancel fires inside the batch
      after it began 2 docs. Those 2 are GMD-ingested and touched; the other 6 are unstarted;
      the cancel also stops the semantic pass that stamps the 2, so they are unfinished.

    Either way the report says `cancelled` and lists the unstarted and unfinished paths, the
    transaction commits what was done (no rollback), no such file is stamped (`mark_tracked`),
    and every one of them is back on the dirty queue for the next flush: no path is lost."""
    from refmatrix.sync import drain_queue, enqueue, flush_queue
    proj = tmp_path / "proj"
    proj.mkdir()
    files = []
    for i in range(8):
        p = proj / f"f{i}.md"
        p.write_text(f"# title {i}\n\nbody {i}\n")
        files.append(p.resolve())

    s = Store(proj / ".refmatrix")
    s.init()
    enqueue(s.root, [str(p) for p in files])

    # The walk asks once per file before it; the batch asks once per doc before it.
    limit = 3 if where == "in-the-walk" else 8 + 2
    seen = {"n": 0}

    def cancel_check() -> bool:
        seen["n"] += 1
        return seen["n"] > limit

    report = flush_queue(s, project_root=proj, cancel_check=cancel_check)
    begun = [] if where == "in-the-walk" else files[:2]
    left = [p for p in files if p not in begun]
    stamped = {str(p): s.get_tracked_mtime(str(p)) for p in files}
    requeued = sorted(drain_queue(s.root))
    s.close()

    assert report["cancelled"] is True
    assert report["added"] == len(begun) and report["touched"] == len(begun), report
    assert sorted(report["unstarted"]) == sorted(str(p) for p in left), report["unstarted"]
    assert sorted(report["unfinished"]) == sorted(str(p) for p in begun), report["unfinished"]
    assert not [p for p, m in stamped.items() if m is not None], f"stamped: {stamped}"
    assert requeued == sorted(str(p) for p in files), f"re-queued: {requeued}"
    assert report["requeued"] == len(files)


def test_sync_files_no_cancel_completes_full_batch(tmp_path):
    """Default path (cancel_check=None) processes every file and reports
    cancelled=False."""
    proj = tmp_path / "proj"
    proj.mkdir()
    files = []
    for i in range(4):
        p = proj / f"g{i}.md"
        p.write_text(f"# g {i}\n")
        files.append(p)

    s = Store(proj / ".refmatrix")
    s.init()
    report = sync_files(s, [str(p) for p in files], project_root=proj)
    s.close()
    assert report["cancelled"] is False
    assert report["added"] == 4


# --- the stale report after a sync (bug-541) --------------------------------

_GMD_DOC = '---\ngmd: "0.1"\nid: {id}\ntitle: "{title}"\ntags: [t]\n---\n\n# {title} {{#root}}\n\n{body}\n'


@pytest.mark.parametrize("route", ["sync -f", "flush-queue"])
@pytest.mark.parametrize("doc", ["gmd-md", "gmd-ext", "superseded-adr", "refused"])
def test_stats_stale_lists_an_edited_doc_until_its_sync(tmp_path, route, doc):
    """`rmx stats --stale` lists an edited doc until a sync takes it, then no longer (bug-541):
    `rmx sync -f` re-indexed ADR 0007 (its new `#amend-16` resolved) and left its
    `last_synced` at 2026-12-02, because a GMD doc was stamped only by its semantic pass's
    record and no record was built for it. On master the same holds for a `.gmd` file (no
    semantic pass) and an ADR whose status weighs 0 (`_build_adr_record` returns None).

    Through the CLI in a child process, as a user or hook runs it (one process per command: an
    in-process `sync` leaves its writer attached, and the next `stats` cannot attach the file
    read-only), both routes that take a path (`sync -f`, and `sync --flush-queue`, the queue
    flush; the watcher's flush calls the same `sync_files`), daemon absent so both run
    in-process. The doc is tracked first (the row an earlier sync left, as ADR 0007's was),
    then edited. A doc whose sync is refused (a list `id`, `frontmatter_refusal`) stays
    listed: the report names what is really behind."""
    import sys
    from tests.test_bridge_move_safety import absolute_pythonpath

    proj = tmp_path / "p"
    (proj / "docs" / "adr").mkdir(parents=True)
    path = {"gmd-md": proj / "docs" / "guide.md", "gmd-ext": proj / "docs" / "note.gmd",
            "superseded-adr": proj / "docs" / "adr" / "0003-old.md",
            "refused": proj / "docs" / "bad.md"}[doc].resolve()
    body = "**Status:** Superseded by ADR-0004\n\nOld." if doc == "superseded-adr" else "Text."
    path.write_text(_GMD_DOC.format(id=f"d-{doc}", title=f"Doc {doc}", body=body))
    root = proj / ".refmatrix"
    s = Store(root)
    s.init()
    s.close()
    env = {**os.environ, "REFMATRIX_ROOT": str(root), "COLUMNS": "1000",
           "PYTHONPATH": absolute_pythonpath(os.environ.get("PYTHONPATH"))}

    def rmx(*args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, "-m", "refmatrix.cli", *args], cwd=str(proj),
                              env=env, capture_output=True, text=True, timeout=120)

    def sync() -> subprocess.CompletedProcess:
        if route == "sync -f":
            return rmx("sync", "-f", str(path))
        enqueue(root, [str(path)])
        return rmx("sync", "--flush-queue")

    def stale_listing() -> str:
        r = rmx("stats", "--stale")
        assert r.returncode == 0, r.stdout + r.stderr
        return r.stdout

    first = sync()
    assert first.returncode == 0, first.stdout + first.stderr
    s = Store(root)
    s.mark_tracked(str(path), path.stat().st_mtime)   # a no-op where the sync stamped it
    s.close()
    time.sleep(0.05)
    text = path.read_text() + "\nEdited.\n"
    if doc == "refused":
        text = text.replace(f"id: d-{doc}", "id: [a, b]")
    path.write_text(text)
    assert path.name in stale_listing()

    second = sync()
    listing = stale_listing()
    if doc == "refused":
        assert path.name in listing, listing
    else:
        assert second.returncode == 0, second.stdout + second.stderr
        assert "no stale files" in listing, listing
