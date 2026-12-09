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
# A2 (the lead, 2026-12-06): the refusal never advises a flag the command lacks. A command with
# `--global` keeps L516's line; every other refused command, `rmx verb run` and the MCP server
# name the home dir route instead (L519 (2)).
REFUSAL_LINE_HOME = "no store here: run rmx init, or run it from your home dir to act on the " \
                    "global store"
REFUSAL_HOME = f"Error: {REFUSAL_LINE_HOME}"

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


def _flagged_seed(root: Path) -> None:
    """0930-B3: `curate_flagged`, a global memory row with `protected` and `noise` set, so an
    `unprotect` / `unnoise` that lands is seen."""
    from refmatrix.store import Store
    s = Store(root, partition="global")
    try:
        s.add_memory(name="curate_flagged", content="a flagged seed row", mtype="feedback")
        for flag in ("protected", "noise"):
            s.set_flag_by_selector(flag, True, names=["curate_flagged"])
    finally:
        s.close()


def _memory_state(root: Path) -> "list[tuple]":
    """(name, protected, noise) of every memory row: a curate write (a flag or a delete) shows."""
    from refmatrix.store import Store
    s = Store(root)
    try:
        return [(r[0], r[1], r[2]) for r in s._connect().execute(
            "SELECT name, protected, noise FROM entities WHERE kind = 'memory' "
            "ORDER BY name").fetchall()]
    finally:
        s.close()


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
    _flagged_seed(groot)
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
    # 0930-B3 (L525): curate's write actions, refused before any preview or prompt
    "curate-forget": ["forget", "global_seed", "-y"],
    "curate-forget-prompt": ["forget", "global_seed"],
    "curate-forget-kind": ["forget", "--kind", "concept", "-y"],
    "curate-protect": ["protect", "global_seed"],
    "curate-unprotect": ["unprotect", "curate_flagged"],
    "curate-noise": ["noise", "global_seed"],
    "curate-unnoise": ["unnoise", "curate_flagged"],
}
# A2: the `_REFUSED` paths whose command has a `--global` flag (read from each command's
# `--help`); the others are refused with `REFUSAL_HOME`.
_HAS_GLOBAL = {"memory-add", "ingest-gmd", "ingest-gmd-detach", "ingest-gmd-prestage",
               "sync-disk", "sync-disk-default", "save-state", "save-state-precompact",
               "focus-summarize-promote"}
# What a curate command prints when it previews or prompts (`removal_cmds.forget_cmd`).
_CURATE_PREVIEW = ("proceed", "would forget", "entity?", "entities?", "no matching entities")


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
    global store's memory rows (and their flags) are unchanged, and no store is created in the
    dir. 0930-B3 (L525): `rmx forget` / `protect` / `unprotect` / `noise` / `unnoise` too, with
    no preview and no prompt before the refusal; 44f13f38 ran them on the global store. A2: a
    command with no `--global` is refused with `REFUSAL_HOME` instead, never advising the flag
    it lacks."""
    ns = storeless
    cwd = ns["nostore"] if cwd_kind == "nostore" else ns["home"]
    before = _memory_rows(ns["global"])
    state = _memory_state(ns["global"])
    r = _rmx(ns, _argv(ns, _REFUSED[path]), cwd=cwd,
             stdin='{"session_id": "b584-sess", "trigger": "auto"}'
             if path == "save-state-precompact" else "")
    text = f"exit {r.returncode}\nstdout:\n{r.stdout}\nstderr:\n{r.stderr}"
    assert "Traceback" not in r.stderr, f"[{path}] crashed\n{text}"
    assert r.returncode != 0, f"[{path}] a store-less memory write exited 0\n{text}"
    if path.startswith("curate-"):
        shown = [w for w in _CURATE_PREVIEW if w in r.stdout.lower()]
        assert not shown, f"[{path}] previewed or prompted before a refusal ({shown})\n{text}"
    want = REFUSAL if path in _HAS_GLOBAL else REFUSAL_HOME
    assert want in r.stderr.splitlines(), f"[{path}] no refusal line {want!r}\n{text}"
    if path not in _HAS_GLOBAL:
        assert "--global" not in r.stderr, f"[{path}] advised a flag it lacks\n{text}"
    assert _memory_rows(ns["global"]) == before, \
        f"[{path}] the global store took a store-less memory write\n{text}"
    assert _memory_state(ns["global"]) == state, \
        f"[{path}] the global store's memory rows changed\n{text}"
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
    # 0930-B3 (L525, L519 (2)): from the home dir `rmx forget` acts on the global store
    "curate-forget home": ("home", ["forget", "global_seed", "-y"], "global", -1),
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
    assert REFUSAL not in r.stderr and REFUSAL_HOME not in r.stderr, \
        f"[{leg}] refused an allowed write\n{text}"
    assert _memory_rows(ns[target]) == before[target] + delta, \
        f"[{leg}] {target} did not change by {delta}\n{text}"
    assert _memory_rows(ns[other]) == before[other], f"[{leg}] wrote {other}\n{text}"


# ---- L519 (fix-584 A1): `rmx verb run` and the MCP server refuse a store-less memory write --


@pytest.mark.timeout(300)
@pytest.mark.parametrize("verb,args", [
    ("rmx_memory_add", {"name": "b584_probe", "content": "a probe body"}),
    ("rmx_memory", {"action": "forget", "name": "global_seed"}),
    ("rmx_change_subject", {"label": "b584 subject"}),
    # 0930-B3 (L525): curate's write actions (44f13f38: `writes_memory` has no `rmx_curate`)
    ("rmx_curate", {"action": "forget", "names": ["global_seed"], "dry_run": False,
                    "broad": True}),
    ("rmx_curate", {"action": "protect", "names": ["global_seed"]}),
])
def test_verb_run_refuses_a_storeless_memory_write_as_an_envelope(storeless, verb, args):
    """`rmx verb run` (the mod's absent path) resolves `_root()`, which is the global store from
    a dir with no store: a memory-write verb is refused before it runs, as the twin's typed
    JSON envelope (`StorelessMemoryWrite`, its message the home-dir line: `verb run` has no
    `--global`, A2), non-zero exit, the
    global store's memory rows (and their flags) unchanged."""
    import json
    ns = storeless
    before = _memory_rows(ns["global"])
    state = _memory_state(ns["global"])
    r = _rmx(ns, ["verb", "run", verb, "--session", "b584-sess", "--json"], cwd=ns["nostore"],
             stdin=json.dumps({"args": args}))
    text = f"exit {r.returncode}\nstdout:\n{r.stdout}\nstderr:\n{r.stderr}"
    assert r.returncode != 0, f"[{verb}] exited 0\n{text}"
    out = json.loads(r.stdout.strip().splitlines()[-1])
    err = out.get("error") or {}
    assert out.get("ok") is False and err.get("type") == "StorelessMemoryWrite", text
    assert err.get("message", "").startswith(REFUSAL_LINE_HOME), text
    assert _memory_rows(ns["global"]) == before, f"[{verb}] wrote the global store\n{text}"
    assert _memory_state(ns["global"]) == state, f"[{verb}] changed the global store\n{text}"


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
    # 0930-B3 (L525): the MCP server's `rmx_curate`
    ("rmx_curate", {"action": "forget", "names": ["global_seed"], "dry_run": False,
                    "broad": True}),
])
def test_mcp_storeless_memory_write_is_refused_and_creates_no_store(storeless, monkeypatch,
                                                                     verb, args):
    """bug-594: an MCP memory write from a cwd with no store and no daemon is an isError reply
    carrying the refusal (A2: the home-dir line; the MCP server has no `--global`); it creates no `<cwd>/.refmatrix` (before: `local_write(create=True)`
    made one) and leaves the global store's memory rows unchanged."""
    ns = storeless
    before = _memory_rows(ns["global"])
    res = _mcp_call(monkeypatch, ns, ns["nostore"], verb, args)
    text = res["content"][0]["text"]
    assert res["isError"] is True, f"[{verb}] not refused: {text}"
    assert REFUSAL_LINE_HOME in text and "--global" not in text, f"[{verb}] {text}"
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
# one of the sinks below: the CLI's own bridge and ingest helpers and `_memory_write` (the
# `rmx memory` write funnel), a store's `add_memory`, or a call to a verb that writes. It must
# also reach the resolver.
#
# 0930-B3 (L525): the verb sinks are keyed on the RESOURCE, not on a hand list of names. They
# derive from `verbs.VERBS[...].writes`: every write verb (or write action) is either refused
# store-less (`verbs.writes_memory` says so, which `refuse_storeless_verb_write` reads) or on
# `_STORELESS_EXEMPT` with its reason, and every one that is not exempt is a sink here. The hand
# list (`_SINK_VERB_ATTRS`) missed `rmx_curate`, so `rmx forget` from a store-less dir deleted
# global memory rows past the resolver and `rmx verb run rmx_curate` past the refusal (#b3).

_SINK_NAMES = {"_ingest_gmd_sync", "start_bridge_job", "_sync_memory_dir",
               "_session_ingest_locked", "_memory_write"}
_RESOLVER = "_memory_write_root"
# Reaches a sink on a path it never takes, with the reason.
_NOT_WRITERS = {
    "handoff_precompact": "`_precompact_hook(save=False)`: no save, so no promote and no bridge "
                          "(the bridge runs only under `if save and bridge`)",
}

# The args that make a call of (verb, action) the write it is listed for: a flag the action
# writes only with. Merged over `{"action": action}` when the census asks `writes_memory`.
_WRITE_FLAGS = {
    ("rmx_memory_compile", None): {"apply": True},
    ("rmx_memory", "brief"): {"save": True},
    ("rmx_focus", "summarize"): {"promote": True},
    ("rmx_curate", "forget"): {"dry_run": False, "broad": True},
}

_BUS = "the bus lives in the global store by design (tier hub); no project memory row"
_STM = "the session's short-term state (ring, focus, task stack); it reaches memory rows only " \
       "through save-state or summarize --promote, which are refused"
_FILES = "file ingest: the global store refuses it on its own (store.is_memory_only_root)"
# Proposed by red-0930 (0930-red-notes #exempt), ruled by the lead (green-0930f A1, L528):
# (verb, action) -> reason. L528 moved `rmx_matrix`'s write actions, `rmx_canon` link and
# `rmx_derive_denotes` off this table: a graph write from a store-less dir other than `$HOME`
# is refused like a memory write (the global store is memory-only).
_STORELESS_EXEMPT = {
    **{(v, None): _BUS for v in ("rmx_bus_archive", "rmx_bus_delete", "rmx_bus_mark_read",
                                 "rmx_bus_pub", "rmx_bus_purge", "rmx_bus_read",
                                 "rmx_bus_unarchive", "rmx_bus_wait")},
    ("rmx_curator", "drain"): "deletes the curator spool files its token names; no store row",
    **{("rmx_focus", a): _STM for a in ("clear", "clear_subject", "detour", "return")},
    ("rmx_focus_note", None): _STM,
    ("rmx_focus_observe", None): _STM,
    ("rmx_task", "push"): _STM, ("rmx_task", "pop"): _STM, ("rmx_task", "swap"): _STM,
    ("rmx_ingest", None): _FILES,
    ("rmx_sync", "flush"): _FILES, ("rmx_sync", "enqueue"): _FILES,
    ("rmx_memory", "promote"): "writes the global store by name: its explicit global route",
    ("rmx_memory", "score"): "updates recall scores of rows already in the store; adds or "
                             "removes no row",
    ("rmx_rules_check", None): "runs the compiled check units; writes the rules ledger file, no "
                               "store row",
    ("rmx_rules_fire", None): "the hook dispatcher; writes the rules ledger file, no store row",
    # task 35.4 R12 (`#red-storeless`): the section verb's two write actions
    **{("rmx_section", a): "writes a GMD file in the named repo through the GMD toolkit; no "
                           "store row" for a in ("replace", "attr_set")},
    ("rmx_taxonomy", "add"): "the user-level ~/.refmatrix/taxonomy.json; `root` is unused",
    ("rmx_taxonomy", "remove"): "the user-level ~/.refmatrix/taxonomy.json; `root` is unused",
    # Task 26.5 `#d1-storeless`: the two write actions of `rmx memory organise`.
    **{("rmx_memory_organise", a): "its store comes from the memory dir, never the caller's "
                                   "directory; a memory dir with no store is organised "
                                   "file-only" for a in ("apply", "rollback")},
}


def _write_keys(vb) -> "list[str | None]":
    """The write keys of a verb: each action of `writes` when it is a set; when it is True, each
    value of its `action` parameter's `Literal`, or None when it has no `action`."""
    import inspect
    import typing
    if not vb.writes:
        return []
    if vb.writes is not True:
        return sorted(vb.writes)
    p = inspect.signature(vb.fn, eval_str=True).parameters.get("action")
    if p is not None and typing.get_origin(p.annotation) is typing.Literal:
        return list(typing.get_args(p.annotation))
    return [None]


def storeless_write_census(table: dict, exempt: dict) -> "tuple[list[str], list[str]]":
    """(uncovered, stale) over a verb table: `verb[:action]` of every write key neither refused
    store-less (`verbs.writes_memory` with the key's write args) nor exempt; and every exempt
    key that is not a write key of the table."""
    from refmatrix import verbs
    keys = {(name, a) for name, vb in table.items() for a in _write_keys(vb)}
    uncovered = []
    for name, a in sorted(keys, key=lambda k: (k[0], k[1] or "")):
        args = {**({"action": a} if a else {}), **_WRITE_FLAGS.get((name, a), {})}
        if (name, a) not in exempt and not verbs.writes_memory(name, args):
            uncovered.append(f"{name}:{a}" if a else name)
    stale = sorted(f"{n}:{a}" if a else n for n, a in exempt if (n, a) not in keys)
    return uncovered, stale


def _verb_sinks(table: dict, exempt: dict) -> "dict[str, tuple[frozenset | None, frozenset, object]]":
    """{verb function name: (its non-exempt write actions, or None for every call; the flags
    that make a call a write; its `action` parameter's default)} for each verb with a write
    key that is not exempt."""
    import inspect
    out = {}
    for name, vb in table.items():
        keys = _write_keys(vb)
        live = [a for a in keys if (name, a) not in exempt]
        if not live:
            continue
        acts = None if (vb.writes is True and len(live) == len(keys)) else \
            frozenset(a for a in live if a)
        flags = frozenset(k for (n, _a), kw in _WRITE_FLAGS.items() if n == name
                          for k, v in kw.items() if v is True)
        p = inspect.signature(vb.fn).parameters.get("action")
        default = None if p is None or p.default is inspect.Parameter.empty else p.default
        out[vb.fn.__name__] = (acts, flags, default)
    return out


def _is_sink_call(n: ast.AST, sinks: dict) -> bool:
    """A call `verbs.<fn>(...)` / `_verbs.<fn>(...)` of a write verb whose action is not a
    literal read action: a write action (its second positional argument or `action=`, a
    constant), one of its write flags, an action that is not a constant (a variable), or no
    action named with `**kw` passed (the helper forwards its caller's action). A call naming no
    action and passing no `**kw` takes the verb's default action. A2 (the lead, 2026-12-06):
    before, a helper forwarding the action through `**kw` (`_matrix_verb`, `_canon_verb`) was
    no sink, so a command reaching it with `_root()` passed the guard."""
    if not (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
            and isinstance(n.func.value, ast.Name) and n.func.value.id in ("_verbs", "verbs")):
        return False
    spec = sinks.get(n.func.attr)
    if spec is None:
        return False
    acts, flags, default = spec
    if acts is None or any(k.arg in flags for k in n.keywords):
        return True
    given = [*n.args[1:2], *(k.value for k in n.keywords if k.arg == "action")]
    if given:
        return any(not isinstance(g, ast.Constant) or g.value in acts for g in given)
    if any(k.arg is None for k in n.keywords) or any(isinstance(a, ast.Starred) for a in n.args):
        return True
    return default in acts


def memory_write_bypasses(sources: "dict[str, str]", verbs_table: "dict | None" = None,
                          exempt: "dict | None" = None) -> "tuple[list[str], list[str]]":
    """(the memory-writer commands, those that never reach `_memory_write_root`) over the CLI
    modules' sources `{module name: text}`. A bare name or a `_cli.<name>` reference to a
    function of the package is an edge (a call, or a callback passed to `ctx.invoke`). The verb
    sinks derive from `verbs_table` (default `verbs.VERBS`) less `exempt` (default
    `_STORELESS_EXEMPT`)."""
    from refmatrix import verbs
    sinks = _verb_sinks(verbs.VERBS if verbs_table is None else verbs_table,
                        _STORELESS_EXEMPT if exempt is None else exempt)
    whole = {f for f, (acts, _fl, _d) in sinks.items() if acts is None}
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
                sink = sink or _is_sink_call(n, sinks)
                if isinstance(n, ast.Name):
                    ref = n.id
                    sink = sink or ref in _SINK_NAMES
                elif isinstance(n, ast.Attribute):
                    ref = n.attr
                    base = n.value.id if isinstance(n.value, ast.Name) else None
                    sink = (sink or ref == "add_memory"
                            or (ref in _SINK_NAMES and base == "_cli")
                            or (ref in whole and base in ("_verbs", "verbs")))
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


@pytest.mark.repo_guard("code")  # bug-489: it reads src/refmatrix/cli/, so every lane run carries it
def test_every_memory_write_command_resolves_through_the_one_resolver():
    """L519 guard: no CLI command writes memory rows past `cli._memory_write_root`. The census
    must find today's writers (so a scanner that finds nothing fails too). 0930-B3 (L525): its
    verb sinks derive from `VERBS[...].writes`; 44f13f38: `forget_cmd`, `protect_cmd`,
    `unprotect_cmd`, `noise_cmd` and `unnoise_cmd` reach `verbs.curate(_cli._root(), ...)` and
    never the resolver."""
    writers, bypass = memory_write_bypasses(_cli_sources())
    assert not bypass, f"memory-write commands that bypass `_memory_write_root`: {bypass}"
    assert {"memory_add", "ingest_gmd", "memory_sync_disk", "save_state", "focus_summarize",
            "session_ingest_cmd", "memory_forget", "memory_bulk_forget", "memory_link",
            "memory_compile", "memory_brief", "focus_change_subject", "reingest",
            # 0930-B3: curate's write commands, found through `rmx_curate`'s `writes`
            "forget_cmd", "protect_cmd", "unprotect_cmd", "noise_cmd",
            "unnoise_cmd",
            # L528 and A2: the graph writes, found through a `**kw`-forwarding helper
            # (`_matrix_verb`, `_canon_verb`) or a whole write verb (`derive_denotes`)
            "add_concept", "add_entity", "add_linkage_type", "link", "unlink", "save_query",
            "canon_link", "derive_denotes_cmd"} <= set(writers), \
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


# 0930-B3 (L525): the planted cases of the rekeyed guard. A synthetic write verb (`rmx_planted_zap`,
# writes `{"zap"}`) is in neither list, so the census names it, and a command calling it with
# `zap` is a sink with no edit to this file; a command calling `verbs.curate(_cli._root(), ...)`
# is named as a bypass.

_PLANTED_CURATE = '''
from refmatrix import cli as _cli
from refmatrix import verbs

@_cli.main.command("planted-forget")
def planted_forget(names):
    return verbs.curate(_cli._root(), action="forget", names=list(names), dry_run=False)

@_cli.main.command("planted-zap")
def planted_zap_cmd():
    return verbs.planted_zap(_cli._root(), "zap")

@_cli.main.command("planted-zap-read")
def planted_zap_read():
    return verbs.planted_zap(_cli._root(), "list")
'''


# A2 (the lead, 2026-12-06): a helper forwarding the action through `**kw` with `_root()` is a
# bypass; its twin that takes the resolver for a write is not; a call naming no action takes the
# verb's default (`list`, a read).
_PLANTED_KW = '''
from refmatrix import cli as _cli
from refmatrix import verbs

def _zap_verb(**kw):
    return verbs.planted_zap(_cli._root(), **kw)

def _zap_verb_guarded(**kw):
    root = _cli._memory_write_root() if kw.get("action") == "zap" else _cli._root()
    return verbs.planted_zap(root, **kw)

@_cli.main.command("planted-zap-kw")
def planted_zap_kw():
    return _zap_verb(action="zap")

@_cli.main.command("planted-zap-kw-guarded")
def planted_zap_kw_guarded():
    return _zap_verb_guarded(action="zap")

@_cli.main.command("planted-zap-default")
def planted_zap_default():
    return verbs.planted_zap(_cli._root())
'''


def planted_zap(root, action="list"):
    return {"root": str(root), "action": action}


def _planted_table() -> dict:
    from refmatrix import verbs
    zap = verbs.Verb(name="rmx_planted_zap", fn=planted_zap, description="planted",
                     writes=frozenset({"zap"}))
    return {**verbs.VERBS, "rmx_planted_zap": zap}


@pytest.mark.parametrize("case", ["census", "planted-verb", "stale-exempt", "planted-command",
                                  "planted-kw-helper"])
def test_every_write_verb_is_refused_storeless_or_exempt(case):
    """0930-B3 (L525): the guard keyed on the resource. `census`: every write verb, or write
    action, of `verbs.VERBS` is refused store-less (`verbs.writes_memory` with its write args)
    or on `_STORELESS_EXEMPT` with a reason, and no exempt entry is stale. 44f13f38:
    `rmx_curate`'s forget, noise, protect, unnoise and unprotect are neither.
    The planted cases show it can fail: `planted-verb` (a synthetic write verb is named),
    `stale-exempt` (an exempt entry no verb writes is named), `planted-command` (the CLI guard,
    its sinks from the same table, names a command calling `verbs.curate(_cli._root(), ...)`
    and one calling the synthetic verb's write action, not its read). A2: `planted-kw-helper`
    (a command reaching the synthetic verb through a helper that forwards `**kw` with
    `_root()` is a bypass; its twin whose helper takes the resolver for a write is a guarded
    writer; a call with no action and no `**kw` is the default read, no writer)."""
    from refmatrix import verbs
    if case == "census":
        uncovered, stale = storeless_write_census(verbs.VERBS, _STORELESS_EXEMPT)
        assert not uncovered and not stale, (
            f"write verbs neither refused store-less nor exempt: {uncovered}"
            + (f"; stale exempt: {stale}" if stale else ""))
    elif case == "planted-verb":
        uncovered, _stale = storeless_write_census(_planted_table(), _STORELESS_EXEMPT)
        assert "rmx_planted_zap:zap" in uncovered, uncovered
    elif case == "stale-exempt":
        _u, stale = storeless_write_census(
            verbs.VERBS, {**_STORELESS_EXEMPT, ("rmx_planted_gone", None): "planted"})
        assert stale == ["rmx_planted_gone"], stale
    elif case == "planted-command":
        writers, bypass = memory_write_bypasses({"planted.py": _PLANTED_CURATE},
                                                verbs_table=_planted_table())
        assert writers == ["planted_forget", "planted_zap_cmd"], writers
        assert bypass == ["planted_forget", "planted_zap_cmd"], bypass
    else:
        writers, bypass = memory_write_bypasses({"planted.py": _PLANTED_KW},
                                                verbs_table=_planted_table())
        assert writers == ["planted_zap_kw", "planted_zap_kw_guarded"], writers
        assert bypass == ["planted_zap_kw"], bypass
