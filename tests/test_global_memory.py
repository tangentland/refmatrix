"""Phase 4: global behavior store (daemon-routed) + scope merge; bug-584's store-less
memory-write refusal (only `--global` or the home dir's own memory dir writes global)."""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

from refmatrix import hub
from refmatrix.cli import _merge_scope
import rmx_sandbox  # task-29.4 #r5: test roots live under the sandbox root (short_root)
from tests.task21_1_support import clean_env


@pytest.fixture
def short_home(monkeypatch):
    d = rmx_sandbox.short_root("rh")
    monkeypatch.setenv("RMX_HOME", d)
    yield Path(d)
    shutil.rmtree(d, ignore_errors=True)


def test_merge_scope_project_only():
    p = [{"name": "a"}, {"name": "b"}]
    g = [{"name": "x"}]
    assert [r["name"] for r in _merge_scope(p, g, 10, "project")] == ["a", "b"]


def test_merge_scope_global_only():
    p = [{"name": "a"}]
    g = [{"name": "x"}, {"name": "y"}]
    assert [r["name"] for r in _merge_scope(p, g, 10, "global")] == ["x", "y"]


def test_merge_scope_both_round_robins():
    p = [{"name": "p1"}, {"name": "p2"}, {"name": "p3"}]
    g = [{"name": "g1"}, {"name": "g2"}]
    out = [r["name"] for r in _merge_scope(p, g, 10, "both")]
    assert out == ["p1", "g1", "p2", "g2", "p3"]  # interleaved, global guaranteed
    assert all(r.get("scope") for r in _merge_scope(p, g, 10, "both"))


def test_merge_scope_both_dedupes():
    p = [{"name": "shared"}, {"name": "p"}]
    g = [{"name": "shared"}, {"name": "g"}]
    out = [r["name"] for r in _merge_scope(p, g, 10, "both")]
    assert out.count("shared") == 1


def test_merge_scope_caps_at_k():
    p = [{"name": f"p{i}"} for i in range(10)]
    g = [{"name": f"g{i}"} for i in range(10)]
    assert len(_merge_scope(p, g, 5, "both")) == 5


def test_global_daemon_roundtrip(short_home):
    """Global add + recall route through the global store's OWN daemon — no
    direct Store opens (the store-calls-via-daemon rule)."""
    import time
    root = hub.global_store_root()
    try:
        assert hub.ensure_global_daemon() is True
        add = hub.global_call("memory_add", {
            "name": "be-terse", "content": "respond tersely",
            "mtype": "feedback", "tags": ["tone"]})
        assert add["ok"] and add["result"]["id"] > 0
        # the daemon's read mirror refreshes shortly after a write — poll
        names = []
        for _ in range(20):
            found = hub.global_call("memory_search", {"query": "tersely", "limit": 5})
            names = [r["name"] for r in found.get("result", {}).get("rows", [])]
            if "be-terse" in names:
                break
            time.sleep(0.2)
        assert "be-terse" in names
    finally:
        from refmatrix import daemon as daemon_mod
        daemon_mod.stop_daemon(root)


# ---- bug-584 (ruling L516): a memory write from a dir with no store is refused, loudly -------
#
# Through the CLI users call (`python -m refmatrix.cli`, a child process), under a scratch HOME
# whose `~/.refmatrix` is the global store, with no `REFMATRIX_ROOT`: before the fix every write
# below fell back to that global store from a dir with no `.refmatrix` (leak audit L1: 211 of
# the live global store's 232 memory rows came from other projects' memory dirs). No daemon
# runs: a refusal must come before any dial or write, and an allowed write lands in process.

REFUSAL = "Error: no store here: run rmx init, or pass --global"

_MEMORY_FILE = """---
gmd: "0.1"
id: {id}
title: "bug-584 probe {id}"
tags: [feedback, probe]
metadata:
  node_type: memory
  type: feedback
---

# bug-584 probe {id} {{#root}}

A probe body for the store-less memory-write refusal (bug-584).
"""


def _slug(p: Path) -> str:
    """Claude Code's projects-dir encoding of a dir (`/` and `_` -> `-`), written out here."""
    return str(p.resolve()).replace("/", "-").replace("_", "-")


def _memdir(home: Path, project: Path, mem_id: str) -> Path:
    d = home / ".claude" / "projects" / _slug(project) / "memory"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{mem_id}.md").write_text(_MEMORY_FILE.format(id=mem_id), encoding="utf-8")
    return d


def _init(root: Path, *, partition: "str | None" = None, seed: "str | None" = None) -> Path:
    from refmatrix.store import Store
    root.mkdir(parents=True, exist_ok=True)
    s = Store(root, partition=partition) if partition else Store(root)
    try:
        s.init()
        if seed:
            s.add_memory(name=seed, content="a seed row", mtype="feedback")
    finally:
        s.close()
    return root


def _memory_rows(root: Path) -> int:
    """The store's memory rows, read after the child exited (no daemon holds it)."""
    from refmatrix.store import Store
    s = Store(root)
    try:
        return int(s._connect().execute(
            "SELECT count(*) FROM entities WHERE kind = 'memory'").fetchone()[0])
    finally:
        s.close()


@pytest.fixture
def storeless():
    """A scratch HOME (its `.refmatrix` the global store, one seed row), a dir with no store,
    a project with a store, the home dir's own memory dir and another project's memory dir."""
    base = Path(rmx_sandbox.short_root("b584")).resolve()
    home = base / "h"
    groot = _init(home / ".refmatrix", partition="global", seed="global_seed")
    nostore = base / "w"
    nostore.mkdir()
    proj = base / "p"
    proot = _init(proj / ".refmatrix")
    ns = {
        "base": base, "home": home, "global": groot, "nostore": nostore, "proj": proj,
        "project": proot,
        "home_memdir": _memdir(home, home, "feedback_b584_home"),
        "foreign_memdir": _memdir(home, base / "other_project", "feedback_b584_foreign"),
    }
    yield ns
    shutil.rmtree(base, ignore_errors=True)


def _rmx(ns: dict, argv: "list[str]", *, cwd: Path, stdin: str = "") -> subprocess.CompletedProcess:
    env = clean_env(HOME=str(ns["home"]), RMX_HOME=str(ns["global"]),
                    REFMATRIX_ROOT=None, RMX_PARTITION=None)
    return subprocess.run([sys.executable, "-m", "refmatrix.cli", *argv], cwd=str(cwd),
                          env=env, input=stdin, capture_output=True, text=True, timeout=240)


# Every CLI memory-write path (the census in workflow/implementation_summaries/fix-584.md).
# `{foreign}` / `{home_memdir}` are filled from the fixture.
_REFUSED = {
    "memory-add": ["memory", "add", "b584_probe", "-c", "a probe body"],
    "ingest-gmd": ["ingest-gmd", "--as-memory", "{foreign}"],
    "ingest-gmd-detach": ["ingest-gmd", "--as-memory", "--detach", "{foreign}"],
    "ingest-gmd-prestage": ["ingest-gmd", "--as-memory", "--prestage", "{foreign}"],
    "sync-disk": ["memory", "sync-disk", "{foreign}"],
    "sync-disk-default": ["memory", "sync-disk"],
    "save-state": ["save-state", "-m", "probe"],
    "save-state-precompact": ["save-state", "--precompact"],
    "focus-summarize-promote": ["focus", "summarize", "--promote"],
    "session-ingest": ["session", "ingest"],
}


def _argv(ns: dict, argv: "list[str]") -> "list[str]":
    return [a.format(foreign=ns["foreign_memdir"], home_memdir=ns["home_memdir"]) for a in argv]


@pytest.mark.timeout(300)
@pytest.mark.parametrize("cwd_kind,path", [
    *[("nostore", p) for p in _REFUSED],
    # the home dir is not store-less, but another project's memory dir is not its own
    ("home", "ingest-gmd"), ("home", "sync-disk"),
])
def test_storeless_memory_write_is_refused_loudly(storeless, cwd_kind, path):
    """L516: from a dir with no store, each memory-write path writes nothing, exits non-zero,
    and says `no store here: run rmx init, or pass --global` on its `Error:` line; the scratch
    global store's memory rows are unchanged, and no store is created in the dir."""
    ns = storeless
    cwd = ns["nostore"] if cwd_kind == "nostore" else ns["home"]
    before = _memory_rows(ns["global"])
    r = _rmx(ns, _argv(ns, _REFUSED[path]), cwd=cwd,
             stdin='{"session_id": "b584-sess", "trigger": "auto"}'
             if path == "save-state-precompact" else "")
    text = f"exit {r.returncode}\nstdout:\n{r.stdout}\nstderr:\n{r.stderr}"
    assert "Traceback" not in r.stderr, f"[{path}] crashed\n{text}"
    assert r.returncode != 0, f"[{path}] a store-less memory write exited 0\n{text}"
    assert REFUSAL in r.stderr.splitlines(), f"[{path}] no refusal line\n{text}"
    assert _memory_rows(ns["global"]) == before, \
        f"[{path}] the global store took a store-less memory write\n{text}"
    assert not (ns["nostore"] / ".refmatrix").exists(), f"[{path}] created a store\n{text}"


# The allowed routes: an explicit `--global`, the home dir's own memory dir, and a dir with a
# store (that store, as before). (store, delta) per leg: the store that takes the row.
_ALLOWED = {
    "ingest-gmd --global": ("nostore", ["ingest-gmd", "--as-memory", "--global", "{foreign}"],
                            "global"),
    "sync-disk --global": ("nostore", ["memory", "sync-disk", "--global", "{foreign}"],
                           "global"),
    "ingest-gmd home memdir": ("home", ["ingest-gmd", "--as-memory", "{home_memdir}"],
                               "global"),
    "sync-disk home memdir": ("home_memdir", ["memory", "sync-disk"], "global"),
    "memory-add home": ("home", ["memory", "add", "b584_probe", "-c", "a probe body"],
                        "global"),
    "ingest-gmd project": ("proj", ["ingest-gmd", "--as-memory", "{foreign}"], "project"),
    "memory-add project": ("proj", ["memory", "add", "b584_probe", "-c", "a probe body"],
                           "project"),
}


@pytest.mark.timeout(300)
@pytest.mark.parametrize("leg", list(_ALLOWED))
def test_memory_write_with_a_store_or_global_route_still_writes(storeless, leg):
    """L516's allowed routes write one row where they always did: `--global` and the home
    dir's own memory dir to the global store, a dir with a store to that store; the other
    store is unchanged."""
    ns = storeless
    cwd_kind, argv, target = _ALLOWED[leg]
    other = "project" if target == "global" else "global"
    before = {k: _memory_rows(ns[k]) for k in ("global", "project")}
    r = _rmx(ns, _argv(ns, argv), cwd=ns[cwd_kind])
    text = f"exit {r.returncode}\nstdout:\n{r.stdout}\nstderr:\n{r.stderr}"
    assert r.returncode == 0, f"[{leg}] failed\n{text}"
    assert REFUSAL not in r.stderr, f"[{leg}] refused an allowed write\n{text}"
    assert _memory_rows(ns[target]) == before[target] + 1, f"[{leg}] no row in {target}\n{text}"
    assert _memory_rows(ns[other]) == before[other], f"[{leg}] wrote {other}\n{text}"
