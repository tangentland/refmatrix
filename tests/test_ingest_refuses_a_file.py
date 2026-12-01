"""`rmx ingest <FILE>` and its agent routes refuse a file, naming `rmx sync -f` (bug-240).

Folded 2026-11-30 (build-1j4, POP row 1j part 4) from 2 round, bug and task files; each
section below the first is headed by the file it came from.

bug-240 RED: `rmx ingest <FILE>` is refused, naming `rmx sync -f` -- never a quiet 0.

WHY (bug-240, 2026-11-14). At the 0.83.0 deploy, re-including `CLAUDE.md` in four fleet stores
(cliquedb, viascope, cliquet, atldb), `rmx ingest CLAUDE.md` exited 0 printing `ingested 0
entities from CLAUDE.md` and wrote nothing, also with an absolute path: the command walks a
DIRECTORY, `click.Path(exists=True)` accepts a file, and a file walks no tree. A write the user
asked for became a quiet success (CLAUDE.md #no-silent-failures). `rmx sync -f CLAUDE.md` then
synced it.

Lead ruling (2026-11-14): REFUSE, in the shared ingest path so CLI and MCP agree (the MCP half
is `test_bug240_ingest_file_arg_mcp.py`). `ingest` is a tree verb whose options (`--source`,
the tldr / graphify caches) mean nothing for one file; `sync -f` is the single-file path. The
verdict: a non-zero exit, exactly one `Error:` line, that line names `rmx sync -f`, and the
file is NOT ingested by the refused call.

Real CLI, real daemon (spawned by the dev `rmx`, this checkout's code via PYTHONPATH), throwaway
store under a SHORT `short_root()` root (macOS `sun_path`). The daemon-down route (the CLI's
in-process `_ingest`) is driven too: the same command, a different write path. Guard: `rmx
ingest <dir>` still ingests the directory.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import time
from pathlib import Path

import pytest

import rmx_sandbox  # tests/sandbox_site, on sys.path via tests/conftest.py (task-29.4 #r5)
from devbin import dev_env, dev_rmx  # bug-253: the dev rmx, defined once (tests/devbin.py)
import contextlib
import json

REPO = Path(__file__).resolve().parents[1]
RMX = dev_rmx()

GMD = ('---\ngmd: "0.1"\nid: claude\ntitle: "rules"\ntags: [t]\n---\n\n'
       "# Rules {#root}\n\n## Section x {#x}\n\nRule text about frobnication.\n")
PLAIN = "# Notes\n\nPlain markdown about quuxing.\n"

FILES = {"CLAUDE.md": GMD, "docs/notes.md": PLAIN,
         "src/pkg/a.py": "def hello():\n    return 1\n"}


def _env(root: Path) -> dict:
    return {**dev_env(), "REFMATRIX_ROOT": str(root), "RMX_INVOCATION_SOURCE": "eval"}


def _rmx(env: dict, *args: str, cwd: "Path | None" = None,
         timeout: int = 300) -> subprocess.CompletedProcess:
    return subprocess.run([str(RMX), *args], env=env, capture_output=True, text=True,
                          timeout=timeout, cwd=cwd)


def _wait_sock(root: Path) -> None:
    for _ in range(120):
        if list(root.glob("*.sock")):
            return
        time.sleep(0.5)
    raise AssertionError(f"daemon socket never appeared under {root}")


@pytest.fixture(params=["daemon", "in_process"])
def proj(request):
    assert RMX.exists(), f"dev rmx missing at {RMX}"
    base = Path(rmx_sandbox.short_root("b240.")).resolve()
    p = base / "proj"
    for rel, text in FILES.items():
        f = p / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text)
    root = p / ".refmatrix"
    env = _env(root)
    r = _rmx(env, "init", "--path", str(p), "--no-hooks", "--no-agents", "--no-memory-hooks")
    assert r.returncode == 0, r.stdout + r.stderr
    up = request.param == "daemon"
    if up:
        r = _rmx(env, "daemon", "start", "--no-watch", timeout=180)
        assert r.returncode == 0, r.stdout + r.stderr
        _wait_sock(root)
    try:
        yield {"proj": p, "root": root, "env": env, "up": up}
    finally:
        if up:
            _rmx(env, "daemon", "stop", timeout=120)
        shutil.rmtree(base, ignore_errors=True)


def _stop(c) -> None:
    """Read the writer slot only once nothing holds it."""
    if c["up"]:
        r = _rmx(c["env"], "daemon", "stop", timeout=120)
        assert r.returncode == 0, r.stdout + r.stderr
        c["up"] = False


def _rows_for(c, path: Path) -> list[tuple]:
    import duckdb
    root = c["root"]
    # The writer's file, as `Store._active_slot_path` picks it: the slot the `active` marker
    # names (a store a daemon has served), else the pre-rotation `catalog.duckdb` (a store only
    # the CLI's in-process route has written).
    active = root / "active"
    slot = (root / f"catalog.{active.read_text().strip()}.duckdb") if active.exists() else None
    cat = slot if slot is not None and slot.exists() else root / "catalog.duckdb"
    con = duckdb.connect(str(cat), read_only=True)
    try:
        return [tuple(r) for r in con.execute(
            "SELECT kind, name FROM entities WHERE path = ?", [str(path)]).fetchall()]
    finally:
        con.close()


def _verdict(c, r: subprocess.CompletedProcess, target: Path) -> None:
    out = r.stdout + r.stderr
    assert r.returncode != 0, (f"`rmx ingest {target.name}` exited 0 (a file must be refused); "
                               f"output:\n{out}")
    errs = [ln for ln in out.splitlines() if ln.startswith("Error:")]
    assert len(errs) == 1, f"a refusal prints exactly one Error: line; got {errs}\n{out}"
    assert "rmx sync -f" in errs[0], f"the refusal must name `rmx sync -f`: {errs[0]!r}"
    _stop(c)
    assert not _rows_for(c, target), f"a refused ingest wrote rows for {target}"


@pytest.mark.parametrize("rel", ["CLAUDE.md", "docs/notes.md"])
def test_ingest_of_a_file_by_absolute_path_is_refused_naming_sync(proj, rel):
    target = proj["proj"] / rel
    _verdict(proj, _rmx(proj["env"], "ingest", str(target)), target)


def test_ingest_of_a_file_by_relative_path_is_refused_naming_sync(proj):
    """The live form: `rmx ingest CLAUDE.md` from the project root."""
    target = proj["proj"] / "CLAUDE.md"
    _verdict(proj, _rmx(proj["env"], "ingest", "CLAUDE.md", cwd=proj["proj"]), target)


def test_guard_ingest_of_a_directory_still_ingests_it(proj):
    r = _rmx(proj["env"], "ingest", str(proj["proj"]))
    assert r.returncode == 0, r.stdout + r.stderr
    assert "Error:" not in r.stdout + r.stderr
    _stop(proj)
    for rel in FILES:
        assert _rows_for(proj, proj["proj"] / rel), f"directory ingest lost {rel}\n{r.stdout}"


# ---- folded from test_bug240_ingest_file_arg_mcp.py: bug-240 RED, the agent routes: `rmx_ingest(path=<FILE>)` is refused, naming `rmx sync -f`. 

NAMED = "rmx sync -f"

FILES_bug240_ingest_file_arg_mcp = {"CLAUDE.md": ('---\ngmd: "0.1"\nid: claude\ntitle: "rules"\ntags: [t]\n---\n\n'
                       "# Rules {#root}\n\n## Section x {#x}\n\nRule text.\n"),
         "docs/notes.md": "# Notes\n\nPlain markdown.\n",
         "src/pkg/a.py": "def hello():\n    return 1\n"}


def _rmx_bug240_ingest_file_arg_mcp(env: dict, *args: str, timeout: int = 300, **kw) -> subprocess.CompletedProcess:
    return subprocess.run([str(RMX), *args], env=env, capture_output=True, text=True,
                          timeout=timeout, **kw)


@contextlib.contextmanager
def _make_store(up: bool):
    assert RMX.exists(), f"dev rmx missing at {RMX}"
    base = Path(rmx_sandbox.short_root("b240m.")).resolve()
    p = base / "proj"
    for rel, text in FILES_bug240_ingest_file_arg_mcp.items():
        f = p / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text)
    root = p / ".refmatrix"
    env = _env(root)
    c = {"proj": p, "root": root, "env": env, "up": up}
    try:
        r = _rmx_bug240_ingest_file_arg_mcp(env, "init", "--path", str(p), "--no-hooks", "--no-agents",
                 "--no-memory-hooks")
        assert r.returncode == 0, r.stdout + r.stderr
        if up:
            r = _rmx_bug240_ingest_file_arg_mcp(env, "daemon", "start", "--no-watch", timeout=180)
            assert r.returncode == 0, r.stdout + r.stderr
            _wait_sock(root)
        yield c
    finally:
        if c["up"]:
            _rmx_bug240_ingest_file_arg_mcp(env, "daemon", "stop", timeout=120)
        shutil.rmtree(base, ignore_errors=True)


@pytest.fixture(params=["up", "down"], ids=["daemon_up", "daemon_down"])
def store(request):
    with _make_store(request.param == "up") as c:
        yield c


@pytest.fixture
def up_store():
    """The op routes dial the daemon socket, so they run with a daemon only."""
    with _make_store(True) as c:
        yield c


def _mcp(c, tool: str, arguments: dict) -> dict:
    """One `tools/call` against a real `rmx mcp` stdio server; returns the call's `result`."""
    msgs = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize",
         "params": {"protocolVersion": "2024-11-05", "capabilities": {},
                    "clientInfo": {"name": "t", "version": "0"}}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
         "params": {"name": tool, "arguments": {"root": str(c["root"]), **arguments}}},
    ]
    r = _rmx_bug240_ingest_file_arg_mcp(c["env"], "mcp", input="".join(json.dumps(m) + "\n" for m in msgs),
             timeout=120)
    replies = [json.loads(ln) for ln in r.stdout.splitlines() if ln.strip().startswith("{")]
    call = [m for m in replies if m.get("id") == 2]
    assert call, f"no reply to tools/call (rc={r.returncode})\nstdout:{r.stdout}\nstderr:{r.stderr}"
    assert "result" in call[0], f"JSON-RPC error, not a tool reply: {call[0]}"
    return call[0]["result"]


def _text(result: dict) -> str:
    return " ".join(part.get("text", "") for part in result.get("content", []))


@pytest.mark.parametrize("rel", ["CLAUDE.md", "docs/notes.md"])
def test_the_mcp_tool_refuses_a_file_naming_sync(store, rel):
    res = _mcp(store, "rmx_ingest", {"path": str(store["proj"] / rel)})
    assert res.get("isError") is True, (
        f"rmx_ingest(path=<file>) answered success: {_text(res)}")
    assert NAMED in _text(res), f"the refusal must name `{NAMED}`: {_text(res)}"


def test_the_verb_refuses_a_file_naming_sync(store):
    from refmatrix.verbs import VERBS, VerbError
    with pytest.raises(VerbError) as ei:
        out = VERBS["rmx_ingest"].run(store["root"], {"path": str(store["proj"] / "CLAUDE.md")})
        raise AssertionError(f"verb rmx_ingest(path=<file>) returned {out}")
    assert NAMED in str(ei.value), f"the VerbError must name `{NAMED}`: {ei.value}"


@pytest.mark.parametrize("op", ["ingest_path", "ingest_path_start"])
def test_the_daemon_op_refuses_a_file_naming_sync(up_store, op):
    from refmatrix import daemon as daemon_mod
    r = daemon_mod.call(up_store["root"], op, {"path": str(up_store["proj"] / "CLAUDE.md")},
                        timeout=60, retries=0)
    assert r.get("ok") is False, f"op {op}(path=<file>) answered ok: {r}"
    assert NAMED in str(r.get("error")), f"op {op} refusal must name `{NAMED}`: {r}"


def _rows_for_bug240_ingest_file_arg_mcp(root: Path, path: Path) -> list[tuple]:
    import duckdb
    active = root / "active"
    slot = (root / f"catalog.{active.read_text().strip()}.duckdb") if active.exists() else None
    cat = slot if slot is not None and slot.exists() else root / "catalog.duckdb"
    con = duckdb.connect(str(cat), read_only=True)
    try:
        return [tuple(r) for r in con.execute(
            "SELECT kind, name FROM entities WHERE path = ?", [str(path)]).fetchall()]
    finally:
        con.close()


def test_guard_the_mcp_tool_still_ingests_a_directory(store):
    res = _mcp(store, "rmx_ingest", {"path": str(store["proj"])})
    if not store["up"]:
        # Daemon down: unchanged -- an error that says the daemon is absent, not the file
        # refusal (a directory is not a file).
        assert res.get("isError") is True, _text(res)
        assert NAMED not in _text(res), f"a directory was refused as a file: {_text(res)}"
        return
    assert res.get("isError") is False, _text(res)
    job_id = json.loads(_text(res))["job_id"]
    from refmatrix.verbs import VERBS
    status = None
    for _ in range(240):
        st = VERBS["rmx_ingest_status"].run(store["root"], {"job_id": job_id})
        status = (st.get("job") or {}).get("status")
        if status != "running":
            break
        time.sleep(0.5)
    assert status == "done", f"directory ingest job ended {status!r}: {st}"
    r = _rmx_bug240_ingest_file_arg_mcp(store["env"], "daemon", "stop", timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr
    store["up"] = False
    for rel in FILES_bug240_ingest_file_arg_mcp:
        assert _rows_for_bug240_ingest_file_arg_mcp(store["root"], store["proj"] / rel), f"directory ingest lost {rel}"
