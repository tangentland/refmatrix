"""Shared harness for task 21.1's RED tests (agent context-usage telemetry).

Not a test module (no `test_` prefix): helpers the `test_task21_1_*.py` files and the AC-1b /
AC-4 / AC-4b sections of `tests/test_mcp_session_pointer.py` import.

Every helper works INSIDE task 23.0's sandbox: `HOME`, the global store and the per-test
`REFMATRIX_ROOT` are already redirected by the conftest before `refmatrix` is imported. What
lives here is the subprocess half the spec asks for explicitly (21.1 #test-strategy: "Subprocess
tests additionally pass `HOME`, `REFMATRIX_ROOT` and `RMX_HUB_MODELS=0` explicitly, because
bug-088's recorder cannot see a child's connects"), and the live-log guard of the AC preamble.

The live-log guard compares `(inode, size)` by `os.stat`, never by reading the file: the
sandbox's audit hook refuses an `open` of a live path, read or write (23.0 R3), and an append-
only log whose size did not move gained no line, so the AC preamble's "line counts are
unchanged" is asserted without a read.
"""
from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SRC = REPO / "src"

# The main dev tree (the workstation's live project store) -- a clone of it runs this suite.
_DEV_TREE = Path("/Users/tholley/claude_tools/refmatrix")

# Environment that would make a child think it runs under Claude Code or carries a session:
# the suite itself usually runs inside a Claude Code Bash call, so these are present in the
# test process's own env and would leak into every child (and into in-process resolution).
CLAUDE_ENV = ("CLAUDECODE", "CLAUDE_PID", "CLAUDE_CODE_SESSION_ID", "CLAUDE_CODE_ENTRYPOINT",
              "RMX_SESSION", "RMX_INVOCATION_SOURCE", "CLAUDE_PROJECT_DIR")


# ---- the AC preamble: live logs untouched ---------------------------------------------------

def live_log_paths() -> list[Path]:
    """The four live logs the AC preamble names, for every live store a run could reach: the
    checkout's own `.refmatrix/`, the main dev tree's, and the REAL home's global store."""
    real_home = Path(os.environ.get("RMX_SANDBOX_REAL_HOME") or "/Users/tholley")
    stores = {REPO / ".refmatrix", _DEV_TREE / ".refmatrix", real_home / ".refmatrix"}
    out = []
    for s in sorted(stores):
        for name in ("query.log", "recall-events.jsonl"):
            out.append(s / name)
    return out


# Strings a test MINTED (session ids, prompt bodies) that may appear in a row it leaked into a
# live log. Tests register them through `mark_token`; the sandbox paths are always markers.
TEST_TOKENS: set[str] = set()


def mark_token(*tokens: str) -> None:
    """Register strings this test minted (a session id, a unique prompt) so the live-log
    guard attributes a live row carrying one to the test (21.1 r2 #s2, bug-134)."""
    TEST_TOKENS.update(t for t in tokens if t)


def _path_spellings(p: str) -> set[str]:
    out = {p}
    for a, b in (("/private/tmp/", "/tmp/"), ("/private/var/", "/var/")):
        if p.startswith(a):
            out.add(b + p[len(a):])
        elif p.startswith(b):
            out.add(a + p[len(b):])
    return out


def _test_markers() -> set[str]:
    """What makes a live row the TEST's: a path under the sandbox root (every sandbox store,
    `$RMX_HOME`, `REFMATRIX_ROOT`, pytest's tmp base), in either macOS spelling, or a token
    the test minted."""
    marks: set[str] = set()
    for k in ("RMX_SANDBOX_ROOT", "REFMATRIX_ROOT", "RMX_HOME"):
        v = os.environ.get(k)
        if v and len(v) > 8:
            marks |= _path_spellings(v.rstrip("/"))
    marks.add("/pytest-of-")              # pytest's own tmp base (tmp_path roots)
    return marks | set(TEST_TOKENS)


def live_snapshot(paths: "list[Path] | None" = None) -> dict:
    snap = {}
    for p in (paths if paths is not None else live_log_paths()):
        try:
            st = os.stat(p)
            snap[str(p)] = (st.st_ino, st.st_size)
        except FileNotFoundError:
            snap[str(p)] = (0, 0)
    return snap


def assert_live_logs_unchanged(before: dict) -> None:
    """The AC preamble's per-test guard -- STAT ONLY (21.1 ch-bsd r2 #s2, bug-134; converged
    with 23.0). A test process may never OPEN a live log: 23.0's audit hook refuses it
    (`SandboxViolation: open on live target …/.refmatrix/query.log`), and the r2 version that
    read the appended bytes here tripped it. So:
    - an inode change or a SHRINK fails here (truncation and rotation are never the user's);
    - growth is NOT judged here: the main dev tree's `query.log` grows with every hook of
      whichever Claude session works there. Each growth is recorded -- (path, inode, start,
      end, this test's nodeid, its markers: sandbox paths and minted tokens) -- to the
      sandbox's growth ledger, and attributed ONCE by 23.0's end-of-run content check
      (`rmx_sandbox.check_logs` / `growth_leaks`, run by scripts/sandbox-proof.sh), which
      fails on an appended row carrying a recorded marker."""
    import rmx_sandbox
    bad: dict = {}
    marks = sorted(_test_markers())
    nodeid = os.environ.get("PYTEST_CURRENT_TEST", "?").rsplit(" (", 1)[0]
    for k, (ino0, size0) in before.items():
        try:
            st = os.stat(k)
            ino1, size1 = st.st_ino, st.st_size
        except FileNotFoundError:
            ino1, size1 = 0, 0
        if (ino1, size1) == (ino0, size0):
            continue
        if ino0 and ino1 != ino0:
            bad[k] = f"inode changed {ino0} -> {ino1} (rotated or replaced)"
            continue
        if size1 < size0:
            bad[k] = f"shrank {size0} -> {size1} (truncated)"
            continue
        rmx_sandbox.record_growth({"path": k, "ino": ino1, "start": size0 if ino0 else 0,
                                   "end": size1, "nodeid": nodeid, "markers": marks,
                                   "t": time.time()})
    assert not bad, f"a LIVE log was rotated or truncated during the test: {bad}"


# ---- env + subprocess -----------------------------------------------------------------------

def clean_env(**extra) -> dict:
    """os.environ minus every Claude/session variable, plus the clone's `src` FIRST on
    PYTHONPATH (absolute: a relative path breaks children that chdir), plus `extra`.
    `extra` values of None delete the key."""
    env = {k: v for k, v in os.environ.items() if k not in CLAUDE_ENV}
    pp = [p for p in env.get("PYTHONPATH", "").split(os.pathsep) if p and p != str(SRC)]
    env["PYTHONPATH"] = os.pathsep.join([str(SRC)] + pp)
    env["RMX_HUB_MODELS"] = "0"
    env.setdefault("HF_HUB_OFFLINE", "1")
    for k, v in extra.items():
        if v is None:
            env.pop(k, None)
        else:
            env[k] = str(v)
    return env


def rmx_env(root: Path, **extra) -> dict:
    """The env for a child `rmx` against the sandbox store `root` (the AC-1 recipe: `HOME` =
    the sandbox home, `REFMATRIX_ROOT` = tmp, `RMX_HUB_MODELS=0`)."""
    return clean_env(HOME=os.environ["HOME"], REFMATRIX_ROOT=str(root), **extra)


def rmx_bin() -> str:
    """`rmx` as the sandbox PATH resolves it: the eval venv's console script (the interpreter's
    own bin dir is first on the sandbox PATH), importing `refmatrix` from PYTHONPATH = SRC."""
    return str(Path(sys.executable).parent / "rmx")


def run_rmx(args, *, root: Path, cwd: Path | None = None, input: str | None = None,
            timeout: float = 120, **extra) -> subprocess.CompletedProcess:
    env = rmx_env(root, **extra)
    return subprocess.run([rmx_bin(), *map(str, args)], input=input, env=env,
                          cwd=str(cwd or root.parent), capture_output=True, text=True,
                          timeout=timeout)


def run_hook(cmd: str, *, root: Path, envelope=None, cwd: Path | None = None,
             timeout: float = 120, raw: str | None = None, **extra
             ) -> subprocess.CompletedProcess:
    """Run a GENERATED hook command line exactly as Claude Code does: `/bin/bash -c <cmd>`,
    the envelope as JSON on stdin, cwd = the project dir."""
    env = rmx_env(root, **extra)
    data = raw if raw is not None else (json.dumps(envelope) if envelope is not None else "")
    return subprocess.run(["/bin/bash", "-c", cmd], input=data, env=env,
                          cwd=str(cwd or root.parent), capture_output=True, text=True,
                          timeout=timeout)


def run_hook_bytes(cmd: str, *, root: Path, envelope=None, cwd: Path | None = None,
                   timeout: float = 120, **extra) -> subprocess.CompletedProcess:
    """`run_hook` with stdout kept as BYTES (R10's one unit: payload byte spans)."""
    env = rmx_env(root, **extra)
    data = json.dumps(envelope).encode() if envelope is not None else b""
    return subprocess.run(["/bin/bash", "-c", cmd], input=data, env=env,
                          cwd=str(cwd or root.parent), capture_output=True,
                          timeout=timeout)


# ---- the generated hook config --------------------------------------------------------------

def hook_block(root: Path) -> dict:
    from refmatrix.hooks import _claude_hook_block
    return _claude_hook_block(root, project_root=root.parent)


def hook_entries(root: Path, event: str | None = None) -> list[tuple[str, str | None, str]]:
    """[(event, matcher, command)] of the generated config."""
    out = []
    for ev, entries in hook_block(root)["hooks"].items():
        if event and ev != event:
            continue
        for e in entries:
            for h in e.get("hooks", []):
                out.append((ev, e.get("matcher"), h["command"]))
    return out


def generated_cmd(root: Path, event: str, needle: str) -> str:
    """The ONE generated command of `event` containing `needle`; fails loudly when absent
    (the assertion IS the RED reason for an entry this task adds)."""
    hits = [c for ev, _m, c in hook_entries(root, event) if needle in c]
    assert len(hits) == 1, (
        f"expected exactly one generated {event} command containing {needle!r}; got {hits}")
    return hits[0]


def generated_entry(root: Path, event: str, needle: str) -> tuple[str | None, str]:
    hits = [(m, c) for ev, m, c in hook_entries(root, event) if needle in c]
    assert len(hits) == 1, (
        f"expected exactly one generated {event} entry containing {needle!r}; got {hits}")
    return hits[0]


# ---- the recall hooks' --pack payload --------------------------------------------------------
#
# Task 25.1 R7 (2026-11-13): the generator emits `--pack` in place of `--json` on the three recall
# commands, so a recall hook's stdout is the pointer-first text of 19.1 R3, never a JSON list:
#   # rmx recall · <channel> · <N> hits · budget <B> B
#   - <name> — <title> — <hook>  (rmx memory get <name>[ --scope global])
# The ONE parser of that hook line for the 21.1 and 25.1 harnesses (tests/task25_1_support.py's
# `Pack` reads the same pattern).

import re as _re  # noqa: E402

PACK_HOOK_LINE = _re.compile(
    r"^- (?P<name>[^\s]+) — (?P<rest>.*)\((?P<fetch>rmx memory get [^()]*)\)\s*$")


def pack_rows(raw: "bytes | str") -> list[dict]:
    """The hits a `--pack` payload NAMES, in order: `{"name", "scope", "fetch"}`. `scope` is
    read from the fetch pointer (R6: a global hit's pointer reads `--scope global`). An empty
    payload (a degraded hook prints nothing, d8) is no hits."""
    text = raw.decode("utf-8", "replace") if isinstance(raw, bytes) else str(raw or "")
    out = []
    for ln in text.splitlines():
        m = PACK_HOOK_LINE.match(ln)
        if m:
            fetch = m.group("fetch")
            out.append({"name": m.group("name"), "fetch": fetch,
                        "scope": "global" if "--scope global" in fetch else "project"})
    return out


# ---- log readers ----------------------------------------------------------------------------

def jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    out = []
    for line in path.read_text().splitlines():
        if line.strip():
            out.append(json.loads(line))
    return out


def query_rows(root: Path) -> list[dict]:
    return jsonl(root / "query.log")


def events(root: Path) -> list[dict]:
    return jsonl(root / "recall-events.jsonl")


def global_root() -> Path:
    from refmatrix import hub
    return Path(hub.global_store_root())


def line_count(path: Path) -> int:
    return len(path.read_text().splitlines()) if path.exists() else 0


# ---- a real sandbox daemon ------------------------------------------------------------------

class SandboxDaemon:
    """A real `rmx daemon start --no-detach --no-watch` child on a sandbox root. Foreground,
    so no launchd and no fork: the test owns the process and stops it."""

    def __init__(self, root: Path, *, boot_timeout: float = 120.0, **extra):
        self.root = root
        self.env = rmx_env(root, **extra)
        # Where THIS launch's `rmxd.log` lines start: the sandbox GLOBAL store is shared by
        # every test of one pytest process, so its log carries earlier daemons' warmup lines
        # (bug-184 r6: `wait_models_warm` must not read a predecessor's "embedder warm").
        try:
            self.log_offset = (root / "rmxd.log").stat().st_size
        except FileNotFoundError:
            self.log_offset = 0
        self.log = open(root.parent / "daemon-test.stderr.log", "wb")
        self.proc = subprocess.Popen(
            [rmx_bin(), "daemon", "start", "--no-detach", "--no-watch"],
            env=self.env, cwd=str(root.parent), stdout=self.log, stderr=subprocess.STDOUT)
        from refmatrix import daemon as daemon_mod
        # monotonic (mach_absolute_time on macOS: it does not advance while the host sleeps).
        # A wall-clock deadline expired across a clamshell sleep / DarkWake gap and read as a
        # daemon that "never answered ping" (r6, 2026-11-09: `pmset -g log` showed the host in
        # Clamshell Sleep with 45 s DarkWake bursts during the failing runs).
        deadline = time.monotonic() + boot_timeout
        while time.monotonic() < deadline:
            if self.proc.poll() is not None:
                break
            if daemon_mod.ping(root, timeout=0.5, retries=0):
                return
            time.sleep(0.2)
        self.stop()
        raise RuntimeError(f"sandbox daemon never answered ping on {root}: "
                           f"{(root.parent / 'daemon-test.stderr.log').read_text()[-2000:]}")

    # The startup warmup's TERMINAL lines (`Daemon._start_embedder_warmup`'s `_warm`), one set per
    # role. "failed" is terminal but not ready: it raises, naming the line.
    _WARM_DONE = {"embed": ("embedder warm in ", "embedder warmup skipped",
                            "embedder warmup disabled"),
                  "rerank": ("reranker warm in ", "reranker warmup skipped")}
    _WARM_FAILED = {"embed": "embedder warmup failed", "rerank": "reranker warmup failed"}

    def wait_models_warm(self, timeout: float = 180.0) -> dict:
        """Block until this daemon's startup warmup has finished for embed AND rerank.

        bug-184 r6 (ch-bsd r6 #b-1, 2026-11-09): a sandbox has no hub (`RMX_HUB_MODELS=0`), so
        every fresh SandboxDaemon spawns PRIVATE embed (~7.5 s idle) and rerank (~5 s) workers,
        and a per-prompt recall issued before they are warm misses the hook's 5 s budget
        (`skipped_budget`) deterministically, load or no load. A fixed retry COUNT only covered
        that window on a fast machine. No daemon op reports warmth (`ping`'s `workers` says
        `private` as soon as the client OBJECT exists, before its model loads), so the signal
        is the warmup thread's own terminal `rmxd.log` line per role, read from THIS launch's
        offset. Rerank has no line when `RMX_RERANK=0` (the thread returns early), so it is
        then not waited for. Returns `{role: line}`; raises on a failed warmup, a dead
        daemon, or the deadline -- never a silent pass."""
        roles = ["embed"]
        if self.env.get("RMX_RERANK", "1") not in ("0", "false", "False"):
            roles.append("rerank")
        log = self.root / "rmxd.log"
        deadline = time.monotonic() + timeout       # sleep-proof, like the boot wait above
        found: dict = {}
        tail = ""
        while True:
            try:
                with log.open("rb") as f:
                    f.seek(self.log_offset)
                    tail = f.read().decode("utf-8", "replace")
            except FileNotFoundError:
                tail = ""
            for line in tail.splitlines():
                for role in roles:
                    if self._WARM_FAILED[role] in line:
                        raise RuntimeError(f"sandbox daemon on {self.root}: {line.strip()}")
                    if role not in found and any(m in line for m in self._WARM_DONE[role]):
                        found[role] = line.strip()
            if "disabled" in found.get("embed", ""):
                return found          # RMX_NO_EMBED_WARMUP: the thread returns before rerank
            if all(r in found for r in roles):
                return found
            if self.proc.poll() is not None:
                raise RuntimeError(f"sandbox daemon on {self.root} exited "
                                   f"rc={self.proc.returncode} before its models were warm; "
                                   f"rmxd.log since launch: {tail[-1500:]}")
            if time.monotonic() >= deadline:
                raise RuntimeError(f"sandbox daemon on {self.root}: models not warm after "
                                   f"{timeout:.0f}s (have {found}); rmxd.log since launch: "
                                   f"{tail[-1500:]}")
            time.sleep(0.25)

    def stop(self) -> None:
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=60)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(timeout=30)
        self.log.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.stop()


# ---- the real MCP stdio server --------------------------------------------------------------

class McpServer:
    """`rmx mcp` as a child (the real stdio server, newline-delimited JSON-RPC). Its parent is
    the test process, so `os.getppid()` in the server == `os.getpid()` here: a pointer the test
    writes for its OWN pid is the server's owner pointer."""

    def __init__(self, root: Path, *, cwd: Path | None = None, **extra):
        self.root = root
        self.env = rmx_env(root, **extra)
        self.proc = subprocess.Popen(
            [rmx_bin(), "mcp"], env=self.env, cwd=str(cwd or root.parent),
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, bufsize=1)
        self._id = 0
        self.request("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                    "clientInfo": {"name": "task21.1-test", "version": "0"}})

    def request(self, method: str, params: dict | None = None, timeout: float = 180.0):
        self._id += 1
        msg = {"jsonrpc": "2.0", "id": self._id, "method": method, "params": params or {}}
        self.proc.stdin.write(json.dumps(msg) + "\n")
        self.proc.stdin.flush()
        box: dict = {}

        def _read():
            while True:
                line = self.proc.stdout.readline()
                if not line:
                    box["eof"] = True
                    return
                try:
                    obj = json.loads(line)
                except ValueError:
                    continue
                if obj.get("id") == self._id:
                    box["resp"] = obj
                    return
        t = threading.Thread(target=_read, daemon=True)
        t.start()
        t.join(timeout)
        if "resp" not in box:
            raise RuntimeError(f"MCP server gave no answer to {method} "
                               f"(eof={box.get('eof')}): {self.stderr_tail()}")
        return box["resp"]

    def tool(self, name: str, arguments: dict | None = None, timeout: float = 180.0) -> dict:
        """Call a tool; returns {"isError": bool, "text": str, "json": parsed-or-None}."""
        r = self.request("tools/call", {"name": name, "arguments": arguments or {}}, timeout)
        res = r.get("result") or {}
        text = "".join(c.get("text", "") for c in res.get("content") or [])
        try:
            parsed = json.loads(text)
        except ValueError:
            parsed = None
        return {"isError": bool(res.get("isError")), "text": text, "json": parsed,
                "raw": r}

    def stderr_tail(self) -> str:
        if self.proc.poll() is None:
            return "(running)"
        return (self.proc.stderr.read() or "")[-2000:]

    def close(self) -> None:
        if self.proc.poll() is None:
            try:
                self.proc.stdin.close()
            except OSError:
                pass
            try:
                self.proc.wait(timeout=30)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(timeout=30)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


# ---- a test-owned daemon-socket peer (AC-2b) ------------------------------------------------

class OpDispatcher:
    """A plain AF_UNIX listener at `daemon.socket_path(root)` that reads each request line and
    answers by its `op` (AC-2b): NOT a mock of `src/` -- the client code under test runs
    unchanged; this is the socket peer it talks to. `on_op(op, n, conn, server) -> bool` may
    take over a request (return True when it handled/closed the connection itself).
    Records the op sequence in `.ops`."""

    def __init__(self, root: Path, answers: dict | None = None, on_op=None):
        from refmatrix import daemon as daemon_mod
        self.path = daemon_mod.socket_path(root)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.path.exists():
            self.path.unlink()
        self.answers = answers if answers is not None else {
            "ping": {"ok": True},
            "partition_list": {"ok": True, "result": {"rows": []}},
        }
        self.on_op = on_op
        self.ops: list[str] = []
        self.counts: dict[str, int] = {}
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.bind(str(self.path))
        self.sock.listen(16)
        self.listening = True
        self._stop = False
        self.thread = threading.Thread(target=self._serve, daemon=True)
        self.thread.start()

    def close_listener(self) -> None:
        """Close the LISTENING socket and leave the socket file in place (round-12 #m12-1)."""
        if self.listening:
            self.listening = False
            try:
                self.sock.close()
            except OSError:
                pass

    def _serve(self) -> None:
        while not self._stop and self.listening:
            try:
                conn, _ = self.sock.accept()
            except OSError:
                return
            threading.Thread(target=self._one, args=(conn,), daemon=True).start()

    def _one(self, conn) -> None:
        buf = b""
        try:
            conn.settimeout(30)
            while b"\n" not in buf:
                chunk = conn.recv(65536)
                if not chunk:
                    conn.close()
                    return
                buf += chunk
            req = json.loads(buf.split(b"\n", 1)[0])
            op = req.get("op")
            self.ops.append(op)
            self.counts[op] = self.counts.get(op, 0) + 1
            if self.on_op is not None and self.on_op(op, self.counts[op], conn, self):
                return
            ans = self.answers.get(op)
            if ans is None:
                conn.close()              # an op this peer does not serve: close, no reply
                return
            conn.sendall(json.dumps(ans).encode() + b"\n")
            conn.close()
        except OSError:
            try:
                conn.close()
            except OSError:
                pass

    def stop(self) -> None:
        self._stop = True
        self.close_listener()
        try:
            self.path.unlink()
        except FileNotFoundError:
            pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.stop()


def spawn_rmx_named_helper(tag: str = "rmx-sandbox-helper") -> subprocess.Popen:
    """A live process whose argv contains "rmx" (AC-2b busy precondition; AC-4b helpers)."""
    return subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)", tag],
                            env=clean_env())


def reaped_pid() -> int:
    """The pid of a child the test started and reaped: a pid that no longer exists."""
    p = subprocess.Popen([sys.executable, "-c", "pass"], env=clean_env())
    p.wait(timeout=30)
    return p.pid


# ---- bug-325: a store whose memories carry real `rel: supersedes` / `rel: amends` lines ---------
#
# Shared by the hook channels' files (tests/test_verbs_memory_recall.py for the recall hooks and
# the pull calls, tests/test_scan_prompt_dedup.py for scan-prompt). Every case's ORIGINAL memory
# says `vexil quorum <animal>`, the word its prompt names; every successor and amendment that is
# meant to stay out of the retrieval is about something else (a kettle, a hose). Fourteen
# `vexil quorum` fillers keep the unrelated successors out of the per-prompt recall's top 12.
# Sized for the property, not for existence (bsd-325 r1, SA-10): the superseded memory has a
# SECTION (`#ballot`, B2), a memory holds TYPED edges to superseded memories (`b325_typed_ref`,
# B1), one memory has TWO successors (`b325_fork_*`, M2), and forty knob notes give the
# scan-prompt hook named identifiers big enough to reach its token stop (G1). Every memory but
# `B325_FRESH` is aged 30 days, so the SessionStart hook's 7-day window holds only those (S1).

B325_PROMPTS = {
    "plain": "what is the vexil quorum marmoset rule",
    "chain": "what is the vexil quorum pangolin rule",
    "dup": "what is the vexil quorum ocelot rule",
    "amend": "what is the vexil quorum tapir rule",
    "cycle": "what is the vexil quorum quokka rule",
    "fork": "what is the vexil quorum lemming rule",
    "section": "how does the vexil clerk count the marmoset ballot details",
    # Two plain words of the superseded memory's `#ballot` section: the PPR walk then picks the
    # section itself as a symbol the prompt never named.
    "section_symbol": "clerk seals",
    "typed": "check b325_typed_ref please",
    "named_old": "show b325_plain_old and b325_amend_base",
    "named_new": "show b325_plain_new",
    # Task 34.2 R1: two named memories whose bodies hold `rel:` lines (one of them fenced too).
    "named_edges": "show b325_plain_new and b325_fenced_note",
    # Task 34.2 R4: a pull that finds the fenced note by its words.
    "fenced_recall": "commit an amendment to the agent brief in its clone",
    # Four named knobs reach the token stop; the fifth named identifier's bundle (cut by the
    # stop, built only for the capture) holds the superseded memory's `#ballot` section, and the
    # content bundle (cut too) holds the superseded memory itself.
    # Three named knobs reach a test-sized token stop (`--max-tokens 1500`); the walk puts the
    # superseded memory's `#ballot` section in the other-symbol tier the stop cut (bsd-325 c1 S4).
    "token_stop_rest": "tune qx_alpha_knob qx_beta_knob qx_gamma_knob seals",
    "token_stop": ("tune qx_alpha_knob qx_beta_knob qx_gamma_knob qx_delta_knob "
                   "vexil_ballot_box for the vexil quorum marmoset rule"),
}

# name -> (title, body, [(verb, target)], sections)
B325_MEMORIES = {
    "b325_plain_old": ("Vexil quorum marmoset rule",
                       "The vexil quorum marmoset rule: a marmoset ballot needs five votes.", [],
                       "## Marmoset ballot details {#ballot}\n\n"
                       "The vexil clerk counts each marmoset ballot twice before the details are "
                       "recorded, then seals the vexil_ballot_box.\n"),
    "b325_plain_new": ("Kettle descaling",
                       "Descale the office kettle every second Friday with citric acid.",
                       [("supersedes", "b325_plain_old")], ""),
    "b325_chain_1": ("Vexil quorum pangolin rule",
                     "The vexil quorum pangolin rule: a pangolin ballot needs three votes.", [], ""),
    "b325_chain_2": ("Garden hose storage",
                     "Coil the garden hose on the north wall before the first frost.",
                     [("supersedes", "b325_chain_1")], ""),
    "b325_chain_3": ("Bicycle chain oiling",
                     "Oil the bicycle chain after every rainy ride home.",
                     [("supersedes", "b325_chain_2")], ""),
    "b325_dup_old": ("Vexil quorum ocelot rule",
                     "The vexil quorum ocelot rule: an ocelot ballot needs two votes.", [], ""),
    "b325_dup_new": ("Vexil quorum ocelot rule revised",
                     "The vexil quorum ocelot rule, revised: an ocelot ballot needs four votes.",
                     [("supersedes", "b325_dup_old")], ""),
    "b325_amend_base": ("Vexil quorum tapir rule",
                        "The vexil quorum tapir rule: a tapir ballot needs six votes.", [], ""),
    "b325_amend_note": ("Window cleaning",
                        "Wash the street windows on the first Monday of every month.",
                        [("amends", "b325_amend_base")], ""),
    "b325_cycle_a": ("Vexil quorum quokka rule A",
                     "The vexil quorum quokka rule A: a quokka ballot needs seven votes.",
                     [("supersedes", "b325_cycle_b")], ""),
    "b325_cycle_b": ("Vexil quorum quokka rule B",
                     "The vexil quorum quokka rule B: a quokka ballot needs eight votes.",
                     [("supersedes", "b325_cycle_a")], ""),
    "b325_fork_old": ("Vexil quorum lemming rule",
                      "The vexil quorum lemming rule: a lemming ballot needs nine votes.", [], ""),
    "b325_fork_a": ("Mower blades",
                    "Sharpen the lawn mower blades each spring before the first cut.",
                    [("supersedes", "b325_fork_old")], ""),
    "b325_fork_b": ("Winter tyres",
                    "Fit the winter tyres in November and store the summer set dry.",
                    [("supersedes", "b325_fork_old")], ""),
    # A `supersedes` edge to a SECTION is not followed (it replaces a section, not the memory)
    # and is counted as a skipped endpoint (bsd-325 r1 M3).
    "b325_section_ref": ("Bathroom scales",
                         "Calibrate the bathroom scales every quarter.",
                         [("supersedes", "b325_plain_old#ballot")], ""),
    "b325_typed_ref": ("Audit checklist",
                       "The audit checklist leans on older ballot rules.",
                       [("depends-on", "b325_plain_old"), ("contradicts", "b325_chain_1")], ""),
}
_B325_FILLER_WORDS = ("heron", "badger", "falcon", "otter", "lynx", "bison", "walrus", "gecko",
                      "ibis", "jackal", "koala", "lemur", "moose", "newt")
for _i, _w in enumerate(_B325_FILLER_WORDS):
    B325_MEMORIES[f"b325_filler_{_i:02d}"] = (
        f"Vexil quorum note {_i}",
        f"Vexil quorum note {_i}: the {_w} clause of the vexil quorum applies to committee {_i}.",
        [], "")
_B325_KNOBS = ("qx_alpha_knob", "qx_beta_knob", "qx_gamma_knob", "qx_delta_knob")
for _k in _B325_KNOBS:
    for _i in range(10):
        B325_MEMORIES[f"b325_{_k}_{_i}"] = (
            f"{_k} setting {_i}",
            f"Set {_k} to position {_i} on panel {_i}, then log {_k} in the plant book; the "
            f"{_k} reading drifts after a power cut, so check {_k} again at noon.", [], "")
# Plain wikilinks mint path-less concepts named after the memories, which is how a prompt that
# names a memory reaches it in scan-prompt (the live store has such concepts for most memories).
B325_MEMORIES["b325_index_note"] = (
    "Index note", "See [[b325_plain_old]], [[b325_plain_new]], [[b325_amend_base]] and "
    "[[b325_typed_ref]].", [], "")
# Task 34.2 (the push token quick win, R1-R4; spec-lessons#t-real-input): a REAL memory's body,
# `feedback_commit_amendments_in_agent_clones` (its rule paragraph with the inline `{#rule}`
# anchor, lines 17-20, and its two column-0 `rel:` lines, lines 30-31, targets as written: they
# stay unresolved here), with
# `docs/gmd/SPEC.md`'s fenced example (L262-L270) verbatim in its body: three edge-shaped `rel:`
# lines inside a fence, which the parser reads as text. No memory file holds a fenced
# edge-shaped `rel:` (searched 2026-12-08; asked the lead, L562). It is FRESH, so the
# SessionStart window holds a project memory with edge lines when the supersede step is skipped
# (the window's other memories hold none). A separate index note names it, so scan-prompt reaches
# it by name without changing `b325_index_note`'s body (the byte-fit cases read that one).
B325_FENCED_EXAMPLE = (
    "```\n"
    "## Persistent memory layer {#s1}\n"
    "\n"
    "Append-only log of facts referenced by ID.\n"
    "\n"
    "rel: solves -> [[#p1]]\n"
    "rel: depends-on -> [[#s1.1]]\n"
    "rel: supersedes -> [[old-design#stateless]] {confidence=high}\n"
    "```")
B325_MEMORIES["b325_fenced_note"] = (
    "Commit an amendment in the agent's clone",
    "A `limits:` raise or any amendment to an agent's brief is appended below `## Amendments` "
    "in the\nbrief inside the agent's clone (the file the limits hook reads) AND committed on "
    "the agent's\nbranch; master's copy is then made identical so the later merge is clean. "
    "Check it with\n`agent_limits.parse_brief_limits` on the clone's file. {#rule}\n\n"
    "Example:\n\n" + B325_FENCED_EXAMPLE,
    [("related-to", "feedback_every_dispatch_states_its_limits"),
     ("related-to", "feedback_runner_lane_limit_plus_one")], "")
B325_MEMORIES["b325_fenced_index"] = ("Fenced index", "See [[b325_fenced_note]].", [], "")

# The memories the SessionStart hook's 7-day window holds (every other memory is aged 30 days).
B325_FRESH = ("b325_plain_old", "b325_chain_1", "b325_fork_old", "b325_amend_base",
              "b325_fenced_note")


GMD_TEST_HEAD = '---\ngmd: "0.1"\nid: fx\ntitle: "Fx"\ntags: [t]\n---\n\n# Fx {#root}\n\n'


def gmd_edge_lines(text: str, *, head: str = GMD_TEST_HEAD) -> "list[int]":
    """Task 34.2: the 0-based indices of the lines of `text` that the GMD parser reads as `rel:`
    edges, by `parse_gmd` itself on `head + text` (the one definition of an edge line: column 0,
    the edge shape, outside a fence). A line with two targets is one line. `text` keeps its own
    line ends (`splitlines(keepends=True)` indexes it)."""
    import shutil
    import tempfile

    from refmatrix.ingest_gmd import parse_gmd
    d = Path(tempfile.mkdtemp(prefix="gmdedge-"))
    try:
        p = d / "fx.md"
        p.write_bytes((head + text).encode("utf-8"))
        doc = parse_gmd(p)
    finally:
        shutil.rmtree(d)
    assert doc is not None, "gmd_edge_lines: the head is not GMD"
    off = head.count("\n")
    return sorted({ln - 1 - off for node in doc.nodes for ln, _v, _t in node.rels})


def edge_lines_in(text: str) -> "list[str]":
    """The edge lines `text` holds (see `gmd_edge_lines`), as written."""
    lines = text.splitlines()
    return [lines[i] for i in gmd_edge_lines(text)]


def b325_stored_body(name: str) -> str:
    """The body the bridge stores for `name` (`ingest_gmd`: the lines after the frontmatter,
    joined, leading blank lines dropped)."""
    lines = b325_gmd(name).splitlines()
    end = lines.index("---", 1)
    return "\n".join(lines[end + 1:]).lstrip("\n")


def b325_gmd(name: str) -> str:
    title, body, rels, sections = B325_MEMORIES[name]
    rel_lines = "".join(f"rel: {v} -> [[{t}]]\n" for v, t in rels)
    return (f'---\ngmd: "0.1"\nid: {name}\ntitle: "{title}"\ntags: [test]\n'
            f"metadata:\n  node_type: memory\n  type: feedback\n---\n\n"
            f"# {title} {{#root}}\n\n{body}\n\n{rel_lines}"
            + (f"\n{sections}" if sections else ""))


def build_b325_store(*, embed: bool, without: "tuple[str, ...]" = ()
                     ) -> "tuple[Path, SandboxDaemon]":
    """A sandbox store holding `B325_MEMORIES`, written as GMD files in the project's memory dir
    (`handoff.default_memory_dir`, under the sandbox HOME and OUTSIDE the project tree, as in
    production: a grep floor over the tree never finds a memory file) and brought in by the real
    bridge (`rmx ingest-gmd --as-memory`), then served by a real sandbox daemon that has (when
    `embed`) embedded the memories and has snapshotted the catalog. Torn down by
    `remove_b325_store`. `without` names memories left out (a cycle pair makes the scan hook
    report it on stderr, a real report, so a store meant to be quiet drops it)."""
    import rmx_sandbox
    from refmatrix import daemon as dm, verbs
    from refmatrix.handoff import default_memory_dir
    from refmatrix.store import Store

    root = rmx_sandbox.new_store_root(Path(os.environ["RMX_SANDBOX_ROOT"]))
    st = Store(root)
    try:
        st.init()
    finally:
        st.close()
    mem = default_memory_dir(root.parent)
    assert str(mem).startswith(os.environ["HOME"]), mem
    mem.mkdir(parents=True)
    for name in B325_MEMORIES:
        if name in without:       # CF1 R2: a store with no cycle pair (its scan reports it)
            continue
        (mem / f"{name}.md").write_text(b325_gmd(name), encoding="utf-8")
    r = run_rmx(["ingest-gmd", "--as-memory", str(mem)], root=root, timeout=600)
    assert r.returncode == 0, (r.stdout[-2000:], r.stderr[-2000:])
    st = Store(root)
    try:
        aged = [n for n in B325_MEMORIES if n not in B325_FRESH]
        st._connect().execute(
            "UPDATE entities SET created_at = ? WHERE kind = 'memory' AND name IN "
            f"({','.join('?' for _ in aged)})", [time.time() - 30 * 86400.0, *aged])
    finally:
        st.close()
    extra = {"RMX_RERANK": "0"} if embed else {"RMX_NO_EMBED_WARMUP": "1"}
    d = SandboxDaemon(root, **extra)
    try:
        if embed:
            d.wait_models_warm()
            part = verbs.memory_partition(root, timeout=30)
            res = dm.call(root, "embed", {"kinds": ["memory"], "partition": part}, timeout=900)
            assert res.get("ok"), res
        res = dm.call(root, "snapshot", {"force": True}, timeout=300)
        assert res.get("ok"), res
    except BaseException:
        d.stop()
        raise
    return root, d


def remove_b325_store(root: Path, d: SandboxDaemon) -> None:
    """Stop `build_b325_store`'s daemon and remove its project tree and memory dir."""
    import shutil

    import rmx_sandbox
    from refmatrix.handoff import default_memory_dir
    d.stop()
    shutil.rmtree(default_memory_dir(root.parent))
    rmx_sandbox.remove_tree(root.parent)
