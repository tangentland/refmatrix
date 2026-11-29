"""0.83.1 ch-bsd r1 fold (ruling L112): REDs for S1, S2 and M1.

Report: `workflow/bullshit/2026-11-14-2324-bug241-bug240-r1-13ffd77.md` (#s1 #s2 #m1); ruling
L112 in `workflow/plan-review-2026-11-13.md#lead`.

S1 (#s1). bug-241 moved markdown onto the GMD pass on EVERY code+docs ingest. On the daemon's
cooperative route (`_op_ingest_path` passes a yield hook; `ingest_path` wraps it in
`_CommitWindow`), `_ingest_markdown_gmd` takes no hook, so `ingest_gmd_paths` runs inside one
commit window with the store lock held throughout: measured 733 docs in 1027.7 s on a
repo-sized tree. That is the lock-holding wedge class of bug-085. Pinned here: a cooperative
`ingest_path` with a counting `yield_lock` sees yields DURING the GMD pass, on the cached route
(`_ingest_path_inner` -> `_ingest_markdown_gmd`) and on the tree route (`_ingest_tree` ->
`_ingest_markdown_gmd`). Attribution is by the `progress_cb` phase current at each yield.

S2 (#s2). A GMD pass that raises is printed to the daemon's stderr log and nowhere else; the
caller sees `ingested N entities`, exit 0. Pinned: through the REAL daemon, with
`ingest_gmd_paths` made to raise, the `ingest_path` op's result carries a GMD-failure count > 0
(any int field whose key names `gmd`), and `rmx ingest <dir>` prints an `Error:` line naming the
GMD pass and exits non-zero (the `_say_vector_delete_failures` shape).

The raising input (task 31.1 R4, ruling L112a, 2026-11-29). Until 31.1 it was real: a markdown
file whose frontmatter `id:` is a list made `ingest_gmd_paths` raise `TypeError: cannot use
'list' as a dict key` (probed 2026-11-14). 31.1 R1 makes that file a per-file refusal (it is
skipped and named, `tests/test_gmd_frontmatter_refusal.py`), so the pass no longer raises on it.
The S2 tests now run the registered patch `tests/fixtures/rmx_gmd_pass_raises.py`
(`workflow/test_mock_registry.md`), which replaces `refmatrix.ingest_gmd.ingest_gmd_paths` -- a
dependency of the unit, never the unit -- with a function raising `RuntimeError("injected GMD
pass failure")`. On the daemon routes the daemon is started AS that script in the foreground
(`daemon start --no-watch --no-detach`, registered on the sandbox spawn ledger) and driven by the
unpatched `rmx`; on the in-process route the CLI is that script. The socket, the op, the CLI and
the job record stay real.

M1 (#m1). `rmx ingest <FILE>` reaches `refuse_file_target` only inside `ingest_path`, after
`_store(write=True)`: with the daemon BUSY the user reads "busy -- writes go through the
daemon", not the `rmx sync -f` refusal. Pinned with a real busy daemon: the spawned daemon is
SIGSTOPped, so it is alive and does not answer ping -- the state `require_daemon` classifies as
busy -- and resumed before teardown.

Every store is a throwaway under a SHORT `short_root()` root (macOS `sun_path`); the daemons are
spawned by the dev `rmx` (or the patch script) with this checkout's code (PYTHONPATH). The one
patch is the registered `ingest_gmd_paths` raise above, used by the S2 tests only.
"""
from __future__ import annotations

import json
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

import rmx_sandbox  # tests/sandbox_site, on sys.path via tests/conftest.py (task-29.4 #r5)
from devbin import dev_env, dev_rmx  # bug-253: the dev rmx, defined once (tests/devbin.py)

REPO = Path(__file__).resolve().parents[1]
RMX = dev_rmx()

N_MD = 25          # > 10: the GMD pass's own yield cadence, and > yield_every below
YIELD_EVERY = 5

METADATA = (".tldr/cache/semantic/metadata.json", {"units": [
    {"qualified_name": "src/pkg/a.py::hello", "file": "src/pkg/a.py", "name": "hello",
     "unit_type": "function", "line": 1, "language": "python"}]})
CALL_GRAPH = (".tldr/cache/call_graph.json", {"edges": [
    {"from_file": "src/pkg/a.py", "from_func": "hello",
     "to_file": "src/pkg/a.py", "to_func": "bye"}]})
CACHES = {"metadata": METADATA, "call_graph": CALL_GRAPH, "none": None}

# The registered patch (task 31.1 R4): `rmx` with `ingest_gmd_paths` raising.
PATCHED_RMX = REPO / "tests" / "fixtures" / "rmx_gmd_pass_raises.py"
PATCHED_MESSAGE = "injected GMD pass failure"


def _gmd(doc_id: str, i: int) -> str:
    return (f'---\ngmd: "0.1"\nid: {doc_id}\ntitle: "{doc_id}"\ntags: [t]\n---\n\n'
            f"# {doc_id} {{#root}}\n\n## Part {i} {{#p{i}}}\n\nBody {i} about frobnication.\n")


def _project(base: Path, cache: str, *, n_md: int = 3, extra: "dict | None" = None) -> Path:
    """A code+docs tree: one Python file, `n_md` GMD docs, `extra` ({relpath: str | bytes}) and
    the tldr cache named by `cache`."""
    proj = base / "proj"
    files = {"src/pkg/a.py": "def hello():\n    return bye()\n\n\ndef bye():\n    return 1\n"}
    for i in range(n_md):
        files[f"docs/d{i:02d}.md"] = _gmd(f"d{i:02d}", i)
    files.update(extra or {})
    for rel, text in files.items():
        p = proj / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(text, bytes):
            p.write_bytes(text)
        else:
            p.write_text(text)
    if CACHES[cache] is not None:
        rel, payload = CACHES[cache]
        p = proj / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(payload))
    return proj


def _env(root: Path) -> dict:
    return {**dev_env(), "REFMATRIX_ROOT": str(root), "RMX_INVOCATION_SOURCE": "eval"}


def _rmx(env: dict, *args: str, timeout: int = 300, **kw) -> subprocess.CompletedProcess:
    return subprocess.run([str(RMX), *args], env=env, capture_output=True, text=True,
                          timeout=timeout, **kw)


def _init(proj: Path) -> tuple[Path, dict]:
    root = proj / ".refmatrix"
    env = _env(root)
    r = _rmx(env, "init", "--path", str(proj), "--no-hooks", "--no-agents", "--no-memory-hooks")
    assert r.returncode == 0, r.stdout + r.stderr
    return root, env


def _start(root: Path, env: dict) -> None:
    r = _rmx(env, "daemon", "start", "--no-watch", timeout=180)
    assert r.returncode == 0, r.stdout + r.stderr
    for _ in range(120):
        if list(root.glob("*.sock")):
            return
        time.sleep(0.5)
    raise AssertionError(f"daemon socket never appeared under {root}")


def _patched(env: dict, *args: str, timeout: int = 300) -> subprocess.CompletedProcess:
    """The CLI as the registered patch script (task 31.1 R4): `ingest_gmd_paths` raises."""
    return subprocess.run([sys.executable, str(PATCHED_RMX), *args], env=env,
                          capture_output=True, text=True, timeout=timeout)


def _start_patched(root: Path, env: dict) -> subprocess.Popen:
    """The daemon AS the patch script, in the foreground (task 31.1 `#r4-where`): registered on
    the sandbox spawn ledger, its store under the `short_root` the `base` fixture made. Stop it
    with `_stop_patched`."""
    from refmatrix import daemon as daemon_mod
    log = (root / "patched-daemon.out").open("wb")
    proc = subprocess.Popen([sys.executable, str(PATCHED_RMX), "daemon", "start", "--no-watch",
                             "--no-detach"], env=env, stdout=log, stderr=subprocess.STDOUT)
    log.close()
    for _ in range(240):
        if proc.poll() is not None:
            break
        if daemon_mod.ping(root):
            rmx_sandbox.register_spawn(proc.pid, root, "31.1 R4: the patched foreground daemon")
            return proc
        time.sleep(0.25)
    out = (root / "patched-daemon.out").read_text(errors="replace")
    proc.kill()
    raise AssertionError(f"the patched daemon never answered under {root} "
                         f"(exit {proc.poll()}):\n{out[-2000:]}")


def _stop_patched(proc: subprocess.Popen, env: dict) -> None:
    _rmx(env, "daemon", "stop", timeout=120)
    try:
        proc.wait(timeout=60)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=10)
        raise AssertionError("the patched foreground daemon did not exit on `rmx daemon stop`")


@pytest.fixture
def base():
    assert RMX.exists(), f"dev rmx missing at {RMX}"
    b = Path(rmx_sandbox.short_root("b241r2.")).resolve()
    yield b
    shutil.rmtree(b, ignore_errors=True)


# ---- S1 ---------------------------------------------------------------------------------


@pytest.mark.parametrize("cache,phase", [
    ("metadata", "code+docs: markdown/gmd"),     # `_ingest_path_inner` -> the GMD pass
    ("call_graph", "code+docs: markdown/gmd"),
    ("none", "code+docs: tldr/tree"),            # `_ingest_tree` -> the GMD pass
])
def test_s1_a_cooperative_ingest_yields_during_the_markdown_gmd_pass(base, cache, phase):
    from refmatrix.ingest import ingest_path
    from refmatrix.store import Store
    proj = _project(base, cache, n_md=N_MD)
    root = proj / ".refmatrix"
    root.mkdir()
    current = {"phase": None}
    yields: dict = {}

    def _progress(name: str, done: int = 0, total: int = 0) -> None:
        current["phase"] = name

    def _yield() -> None:
        yields[current["phase"]] = yields.get(current["phase"], 0) + 1

    s = Store(root)
    try:
        with s.with_partition("proj"):
            ingest_path(s, proj, yield_lock=_yield, yield_every=YIELD_EVERY,
                        progress_cb=_progress)
            gmd_docs = sum(1 for i in range(N_MD) if s.get_entity("doc", f"d{i:02d}"))
    finally:
        s.close()
    assert gmd_docs == N_MD, f"the GMD pass ingested {gmd_docs}/{N_MD} docs (fixture broken)"
    # >= 2, not > 0: one yield after the whole pass would still hold the lock throughout.
    assert yields.get(phase, 0) >= 2, (
        f"no yield during the markdown GMD pass ({N_MD} docs, yield_every={YIELD_EVERY}, "
        f"cache={cache}): the store lock is held for the whole pass; yields by phase: {yields}")


# ---- S2 ---------------------------------------------------------------------------------


@pytest.fixture(params=["metadata", "none"])
def patched_daemon(base, request):
    """A clean tree, its daemon the patch script: the GMD pass raises (task 31.1 R4)."""
    proj = _project(base, request.param)
    root, env = _init(proj)
    proc = _start_patched(root, env)
    try:
        yield {"proj": proj, "root": root, "env": env}
    finally:
        _stop_patched(proc, env)


def test_s2_the_ingest_op_result_counts_a_failed_gmd_pass(patched_daemon):
    from refmatrix import daemon as daemon_mod
    c = patched_daemon
    r = daemon_mod.call(c["root"], "ingest_path", {"path": str(c["proj"])},
                        timeout=180, retries=0)
    assert r.get("ok"), f"the ingest op itself failed: {r}"
    res = r.get("result") or {}
    counts = {k: v for k, v in res.items()
              if "gmd" in k.lower() and isinstance(v, int) and not isinstance(v, bool)}
    assert any(v > 0 for v in counts.values()), (
        f"a GMD pass that raised is not counted in the op result: {res}")
    assert PATCHED_MESSAGE in str(res.get("gmd_pass_error")), (
        f"the op result does not carry the patched pass's error: {res}")


@pytest.mark.parametrize("route", ["daemon", "in_process"])
def test_s2_rmx_ingest_fails_loudly_naming_the_gmd_pass(base, route):
    """`daemon`: the daemon is the patch script, the CLI the unpatched `rmx`. `in_process`: no
    daemon, the CLI is the patch script (task 31.1 R4)."""
    proj = _project(base, "metadata")
    root, env = _init(proj)
    proc = _start_patched(root, env) if route == "daemon" else None
    try:
        r = _rmx(env, "ingest", str(proj)) if route == "daemon" else _patched(env, "ingest",
                                                                               str(proj))
    finally:
        if proc is not None:
            _stop_patched(proc, env)
    out = r.stdout + r.stderr
    errs = [ln for ln in out.splitlines() if ln.startswith("Error:")]
    assert r.returncode != 0, f"`rmx ingest` exited 0 after the GMD pass failed:\n{out}"
    assert any("gmd" in ln.lower() for ln in errs), (
        f"no `Error:` line naming the GMD pass; Error lines: {errs}\n{out}")
    assert any(PATCHED_MESSAGE in ln for ln in errs), (
        f"the `Error:` line does not carry the patched pass's error: {errs}\n{out}")


def test_s2_guard_a_clean_tree_ingests_quietly(base):
    """The loud path is for a failure only: the same tree without the bad file exits 0."""
    proj = _project(base, "metadata")
    root, env = _init(proj)
    _start(root, env)
    try:
        r = _rmx(env, "ingest", str(proj))
    finally:
        _rmx(env, "daemon", "stop", timeout=120)
    assert r.returncode == 0 and "Error:" not in r.stdout + r.stderr, r.stdout + r.stderr


# ---- M1 ---------------------------------------------------------------------------------


def test_m1_a_file_target_is_refused_naming_sync_while_the_daemon_is_busy(base):
    from refmatrix import discovery
    proj = _project(base, "none")
    root, env = _init(proj)
    _start(root, env)
    pid = discovery.daemon_status(root).get("pid")
    assert pid, "no daemon pid"
    os.kill(pid, signal.SIGSTOP)               # alive, not answering: `busy`
    try:
        st = discovery.daemon_status(root, retries=0)
        assert st.get("busy") and not st.get("up"), f"the daemon is not busy: {st}"
        r = _rmx(env, "ingest", str(proj / "docs" / "d00.md"), timeout=180)
    finally:
        os.kill(pid, signal.SIGCONT)
        _rmx(env, "daemon", "stop", timeout=120)
    out = r.stdout + r.stderr
    errs = [ln for ln in out.splitlines() if ln.startswith("Error:")]
    assert r.returncode != 0, out
    assert len(errs) == 1 and "rmx sync -f" in errs[0], (
        f"a file target under a busy daemon must get the `rmx sync -f` refusal: {errs}\n{out}")
    assert "busy" not in errs[0], f"the busy message won over the file refusal: {errs[0]!r}"
