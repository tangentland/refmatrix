"""Phase 4: global behavior store (daemon-routed) + scope merge; bug-584's store-less
memory-write refusal (only `--global` or the home dir's own memory dir writes global)."""
from __future__ import annotations

import ast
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
    # L519 (fix-584 A1): the removal and curation writes, the subject write, and a compile or a
    # brief that writes
    "memory-forget": ["memory", "forget", "global_seed", "--yes"],
    "memory-bulk-forget": ["memory", "bulk-forget", "--name", "global_seed", "-y"],
    "memory-link": ["memory", "link", "global_seed", "mentions", "b584_concept"],
    "memory-retag": ["memory", "retag", "global_seed", "--add", "b584"],
    "memory-reclassify": ["memory", "reclassify", "--to", "note", "--name", "global_seed",
                          "-y"],
    "memory-dedup": ["memory", "dedup"],
    "memory-compile-apply": ["memory", "compile", "--apply"],
    "memory-brief-save": ["memory", "brief", "--save"],
    "focus-change-subject": ["focus", "change-subject", "b584 subject"],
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
    # L519: from the home dir a removal still acts on the global store (L1's cleanup runs there)
    "memory-forget home": ("home", ["memory", "forget", "global_seed", "--yes"], "global",
                           -1),
}


@pytest.mark.timeout(300)
@pytest.mark.parametrize("leg", list(_ALLOWED))
def test_memory_write_with_a_store_or_global_route_still_writes(storeless, leg):
    """L516's allowed routes write where they always did: `--global` and the home dir's own
    memory dir to the global store, a dir with a store to that store, one row each; from the
    home dir a removal still acts on the global store (L519). The other store is unchanged."""
    ns = storeless
    cwd_kind, argv, target, *rest = _ALLOWED[leg]
    delta = rest[0] if rest else 1
    other = "project" if target == "global" else "global"
    before = {k: _memory_rows(ns[k]) for k in ("global", "project")}
    r = _rmx(ns, _argv(ns, argv), cwd=ns[cwd_kind])
    text = f"exit {r.returncode}\nstdout:\n{r.stdout}\nstderr:\n{r.stderr}"
    assert r.returncode == 0, f"[{leg}] failed\n{text}"
    assert REFUSAL not in r.stderr, f"[{leg}] refused an allowed write\n{text}"
    assert _memory_rows(ns[target]) == before[target] + delta, \
        f"[{leg}] {target} did not change by {delta}\n{text}"
    assert _memory_rows(ns[other]) == before[other], f"[{leg}] wrote {other}\n{text}"


# ---- L519 (fix-584 A1): `rmx verb run` and the MCP server refuse a store-less memory write --


@pytest.mark.timeout(300)
@pytest.mark.parametrize("verb,args", [
    ("rmx_memory_add", {"name": "b584_probe", "content": "a probe body"}),
    ("rmx_memory", {"action": "forget", "name": "global_seed"}),
    ("rmx_change_subject", {"label": "b584 subject"}),
])
def test_verb_run_refuses_a_storeless_memory_write_as_an_envelope(storeless, verb, args):
    """`rmx verb run` (the mod's absent path) resolves `_root()`, which is the global store from
    a dir with no store: a memory-write verb is refused before it runs, as the twin's typed
    JSON envelope (`StorelessMemoryWrite`, its message the L516 line), non-zero exit, the
    global store's memory rows unchanged."""
    import json
    ns = storeless
    before = _memory_rows(ns["global"])
    r = _rmx(ns, ["verb", "run", verb, "--session", "b584-sess", "--json"], cwd=ns["nostore"],
             stdin=json.dumps({"args": args}))
    text = f"exit {r.returncode}\nstdout:\n{r.stdout}\nstderr:\n{r.stderr}"
    assert r.returncode != 0, f"[{verb}] exited 0\n{text}"
    out = json.loads(r.stdout.strip().splitlines()[-1])
    err = out.get("error") or {}
    assert out.get("ok") is False and err.get("type") == "StorelessMemoryWrite", text
    assert err.get("message", "").startswith("no store here: run rmx init, or pass --global"), \
        text
    assert _memory_rows(ns["global"]) == before, f"[{verb}] wrote the global store\n{text}"


def _mcp_call(monkeypatch, ns: dict, cwd: Path, name: str, args: dict) -> dict:
    """One `tools/call` through the MCP server's dispatcher (`mcp.handle_message`, what a client's
    request reaches), in this process with the scratch HOME, no REFMATRIX_ROOT and no daemon."""
    from refmatrix import mcp
    monkeypatch.setenv("HOME", str(ns["home"]))
    monkeypatch.setenv("RMX_HOME", str(ns["global"]))
    monkeypatch.delenv("REFMATRIX_ROOT", raising=False)
    monkeypatch.delenv("RMX_PARTITION", raising=False)
    monkeypatch.setenv("RMX_HUB_MODELS", "0")
    monkeypatch.chdir(cwd)
    resp = mcp.handle_message({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                               "params": {"name": name, "arguments": args}})
    return resp["result"]


@pytest.mark.timeout(300)
@pytest.mark.parametrize("verb,args", [
    ("rmx_memory_add", {"name": "b584_probe", "content": "a probe body"}),
    ("rmx_save_state", {"message": "probe", "session": "b584-sess"}),
    ("rmx_memory", {"action": "forget", "name": "global_seed"}),
    ("rmx_change_subject", {"label": "b584 subject", "session": "b584-sess"}),
])
def test_mcp_storeless_memory_write_is_refused_and_creates_no_store(storeless, monkeypatch,
                                                                     verb, args):
    """bug-594: an MCP memory write from a cwd with no store and no daemon is an isError reply
    carrying the L516 line; it creates no `<cwd>/.refmatrix` (before: `local_write(create=True)`
    made one) and leaves the global store's memory rows unchanged."""
    ns = storeless
    before = _memory_rows(ns["global"])
    res = _mcp_call(monkeypatch, ns, ns["nostore"], verb, args)
    text = res["content"][0]["text"]
    assert res["isError"] is True, f"[{verb}] not refused: {text}"
    assert "no store here: run rmx init, or pass --global" in text, f"[{verb}] {text}"
    assert not (ns["nostore"] / ".refmatrix").exists(), f"[{verb}] created a store: {text}"
    assert _memory_rows(ns["global"]) == before, f"[{verb}] wrote the global store: {text}"


def test_mcp_memory_write_in_a_project_still_writes_that_store(storeless, monkeypatch):
    """The refusal does not fire where the cwd has a store: MCP `rmx_memory_add` from the
    project, no daemon, lands one row in the project store (the bootstrap), none in global."""
    ns = storeless
    before = {k: _memory_rows(ns[k]) for k in ("global", "project")}
    res = _mcp_call(monkeypatch, ns, ns["proj"], "rmx_memory_add",
                    {"name": "b584_probe", "content": "a probe body"})
    assert res["isError"] is False, res["content"][0]["text"]
    assert _memory_rows(ns["project"]) == before["project"] + 1
    assert _memory_rows(ns["global"]) == before["global"]


# ---- L519 (fix-584 A1): the guard, every CLI memory-write command resolves its store through
# `cli._memory_write_root` (the rule `_memory_write_root`'s docstring states) ----------------
#
# A command is a memory writer when it reaches, through the functions of `src/refmatrix/cli/`,
# one of the sinks below: the bridge and ingest helpers, `_memory_write` (the `rmx memory` write
# funnel), a store's `add_memory`, the verbs that write memory rows, a `focus` call with
# `promote`, or an `rmx_memory` call with a write action. It must also reach the resolver.

_SINK_NAMES = {"_ingest_gmd_sync", "start_bridge_job", "_sync_memory_dir",
               "_session_ingest_locked", "_memory_write"}
_SINK_VERB_ATTRS = {"memory_add", "save_state", "change_subject", "memory_compile"}
_SINK_MEMORY_ACTIONS = {"add", "forget", "bulk_forget", "link", "retag", "reclassify", "dedup",
                        "brief"}
_RESOLVER = "_memory_write_root"
# Reaches a sink on a path it never takes, with the reason.
_NOT_WRITERS = {
    "handoff_precompact": "`_precompact_hook(save=False)`: no save, so no promote and no bridge "
                          "(the bridge runs only under `if save and bridge`)",
}


def _is_sink_call(n: ast.AST) -> bool:
    if not (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)):
        return False
    if n.func.attr == "focus" and any(k.arg == "promote" for k in n.keywords):
        return True
    if n.func.attr == "memory" and isinstance(n.func.value, ast.Name) \
            and n.func.value.id in ("_verbs", "verbs"):
        acts = [a.value for a in n.args[1:2] if isinstance(a, ast.Constant)]
        acts += [k.value.value for k in n.keywords
                 if k.arg == "action" and isinstance(k.value, ast.Constant)]
        return any(a in _SINK_MEMORY_ACTIONS for a in acts)
    return False


def memory_write_bypasses(sources: "dict[str, str]") -> "tuple[list[str], list[str]]":
    """(the memory-writer commands, those that never reach `_memory_write_root`) over the CLI
    modules' sources `{module name: text}`. A bare name or a `_cli.<name>` reference to a
    function of the package is an edge (a call, or a callback passed to `ctx.invoke`)."""
    defs: "dict[str, list[ast.AST]]" = {}
    commands: "set[str]" = set()
    for src in sources.values():
        for node in ast.parse(src).body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                defs.setdefault(node.name, []).append(node)
                if any(isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute)
                       and d.func.attr == "command" for d in node.decorator_list):
                    commands.add(node.name)
    info: "dict[str, tuple[set, bool, bool]]" = {}
    for name, nodes in defs.items():
        refs: "set[str]" = set()
        sink = guard = False
        for node in nodes:
            for n in ast.walk(node):
                sink = sink or _is_sink_call(n)
                if isinstance(n, ast.Name):
                    ref = n.id
                    sink = sink or ref in _SINK_NAMES
                elif isinstance(n, ast.Attribute):
                    ref = n.attr
                    base = n.value.id if isinstance(n.value, ast.Name) else None
                    sink = (sink or ref == "add_memory"
                            or (ref in _SINK_NAMES and base == "_cli")
                            or (ref in _SINK_VERB_ATTRS and base in ("_verbs", "verbs")))
                    if base != "_cli":
                        continue
                else:
                    continue
                guard = guard or ref == _RESOLVER
                if ref in defs and ref != name:
                    refs.add(ref)
        info[name] = (refs, sink, guard)

    def reaches(start: str, flag: int) -> bool:
        seen, todo = set(), [start]
        while todo:
            f = todo.pop()
            if f in seen:
                continue
            seen.add(f)
            if info[f][flag]:
                return True
            todo.extend(info[f][0])
        return False
    writers = sorted(c for c in commands if c not in _NOT_WRITERS and reaches(c, 1))
    return writers, [c for c in writers if not reaches(c, 2)]


def _cli_sources() -> "dict[str, str]":
    pkg = Path(__file__).resolve().parents[1] / "src" / "refmatrix" / "cli"
    return {p.name: p.read_text(encoding="utf-8") for p in sorted(pkg.glob("*.py"))}


def test_every_memory_write_command_resolves_through_the_one_resolver():
    """L519 guard: no CLI command writes memory rows past `cli._memory_write_root`. The census
    must find today's writers (so a scanner that finds nothing fails too)."""
    writers, bypass = memory_write_bypasses(_cli_sources())
    assert not bypass, f"memory-write commands that bypass `_memory_write_root`: {bypass}"
    assert {"memory_add", "ingest_gmd", "memory_sync_disk", "save_state", "focus_summarize",
            "session_ingest_cmd", "memory_forget", "memory_bulk_forget", "memory_link",
            "memory_compile", "memory_brief", "focus_change_subject", "reingest"} <= set(writers), \
        f"the census lost a known writer: {writers}"


_PLANTED = '''
from refmatrix import cli as _cli

def _helper(p):
    return _cli._sync_memory_dir(p)

@memory_grp.command("planted-bypass")
def planted_bypass(p):
    _helper(p)

@memory_grp.command("planted-guarded")
def planted_guarded(p):
    _cli._memory_write_root()
    _helper(p)

@memory_grp.command("planted-read")
def planted_read(q):
    return _cli._root() / q
'''


def test_the_resolver_guard_fires_on_a_planted_bypass():
    """The must-fail case: a command that reaches the bridge through a helper and never calls
    the resolver is named; its guarded twin and a read are not."""
    writers, bypass = memory_write_bypasses({"planted.py": _PLANTED})
    assert writers == ["planted_bypass", "planted_guarded"], writers
    assert bypass == ["planted_bypass"], bypass
