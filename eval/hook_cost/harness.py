#!/usr/bin/env python3
"""Task 24.0 R1: the hook-cost harness. ONE instrument times every command
`hooks._claude_hook_block` renders for a project's recorded flags (`.claude/rmx-hooks.json`).

I1.b0's instrument, moved here from `workflow/measurements/instruction-probes/cost/baseline.py`
(which now calls it: one copy of the timer). Each rendered command is run the way a session runs it:
`/bin/bash -c <command>` with one fixture envelope for its event and matcher on stdin, timed around the
PROCESS (interpreter start and imports included, which `cli.log`'s `latency_ms` is not), `warmups`
runs discarded, `runs` kept, and `bash -c 'exit 0'` timed the same way as the floor. The load average,
machine, Claude Code version and sha are recorded with the run. A baseline, not a gate (D0, d5).

Isolation (d2): a command never runs in the project or the dev tree. Its cwd and `REFMATRIX_ROOT`
(and the store the commands are rendered against) are under one throwaway root. With `--daemon` a
daemon of that throwaway store is started through the `rmx` on PATH and stopped at the end, so a
command that reaches the daemon times the real round trip; without it the daemon-less path is timed.

    harness.py --project DIR --runs N --warmups N --out FILE [--daemon]

Imports refmatrix from this clone's src (not the lane install), stdlib otherwise. Output is JSON:
`sha`, `claude_version`, `machine`, `load_avg`, `runs`, `warmups`, `floor`, `entries` (event, matcher,
key, keys, command, median_ms, p95_ms, floor_ms, added_ms, failed_runs) and `unmeasured`.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import platform
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Callable, Iterator

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))

DEFAULT_RUNS = 200          # I1.b0's N
DEFAULT_WARMUPS = 10
SESSION_ID = "0f8e7d6c-1111-4222-8333-444455556666"
PROMPT_TEXT = "what does the daemon do when a store write times out"
_TOOL_CANDIDATES = ("Bash", "Edit", "Write", "MultiEdit", "NotebookEdit", "Read", "Grep", "Glob",
                    "Agent", "SendMessage", "mcp__refmatrix__rmx_context")
_FILE_TOOLS = ("Edit", "Write", "MultiEdit", "NotebookEdit", "Read")
_ID_TOKEN = re.compile(r"^[a-z][a-z0-9-]*$")
_VALUE_TOKEN = re.compile(r"^[A-Za-z0-9_-]+$")


# ------------------------------------------------------------------ the key shared with the report


def argv_key(argv: "list[str]") -> str:
    """The `cli.log` key of an `rmx` invocation: the leading lowercase-identifier tokens (the
    subcommand path), then the first flag, with its value only for `--event`. Enough to tell
    `memory recall --stdin-json` from `--session-start`; a positional value (a path, a message, a
    query) is never part of it, so no argv value reaches a report. report.py and this file's
    command parser share this one function."""
    path: list[str] = []
    i = 0
    while i < len(argv) and _ID_TOKEN.match(argv[i]):
        path.append(argv[i])
        i += 1
    flag = None
    if i < len(argv) and argv[i].startswith("-"):
        flag = argv[i]
        value = None
        if "=" in flag:
            flag, value = flag.split("=", 1)
        elif i + 1 < len(argv):
            value = argv[i + 1]
        if flag == "--event" and value is not None and _VALUE_TOKEN.match(value):
            flag = f"--event {value}"
    return " ".join(path + ([flag] if flag else []))


def percentile(values: "list[float]", q: float) -> "float | None":
    """Nearest rank: the ceil(q*n)-th smallest (the 19th of 20 for p95; I1.b0's `ms[int(.95*N)-1]`
    for 200 runs). None for no values."""
    if not values:
        return None
    s = sorted(values)
    return float(s[max(1, math.ceil(q * len(s))) - 1])


# a command word `rmx` (after a separator, a `$(`, a `{`, a keyword or `VAR=value` words), not the text
# of a printf string or `command -v rmx`: the args run to the next shell metacharacter
_RMX = re.compile(
    r"""(?:^|[;&|({]\s*|\$\(\s*|\bthen\s+|\bdo\s+|\belse\s+)"""
    r"""(?:[A-Za-z_][A-Za-z0-9_]*=(?:'[^']*'|"[^"]*"|\S+)\s+)*rmx\s+([^;|&<>(){}\n]*)""")
_GUARD = re.compile(r"\bexit\b|\bif\b|\[")


def command_keys(command: str) -> "tuple[str | None, list[str]]":
    """(key, keys) of a rendered hook command. `keys` is every `rmx` invocation's key, in order
    (an entry that runs `scan-prompt` then `curator status` holds both). `key` is the FIRST one when
    the command reaches it unconditionally, else None: an entry that exits early on a prefilter or a
    gate file leaves a `cli.log` row only on a hit, so its rows cannot give its run count (it runs
    once per prompt or tool call, timed on the path it takes at a miss)."""
    keys: list[str] = []
    key = None
    for m in _RMX.finditer(command):
        try:
            import shlex
            toks = shlex.split(m.group(1), comments=False, posix=True)
        except ValueError:
            toks = m.group(1).split()
        k = argv_key(toks)
        if not k:
            continue
        if not keys:
            before = command[:m.start()]
            before = before.split("TOKENIZERS_PARALLELISM=false;", 1)[-1]   # the HOOK_ENV prefix
            key = None if _GUARD.search(before) else k
        keys.append(k)
    return key, keys


# ------------------------------------------------------------------------------------ the timer


def _run_once(argv: "list[str]", stdin: str, cwd: "str | None", env: "dict | None") -> "tuple[float, int]":
    t = time.perf_counter_ns()
    r = subprocess.run(argv, input=stdin, text=True, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, cwd=cwd, env=env)
    return (time.perf_counter_ns() - t) / 1e6, r.returncode


def run_series(argv: "list[str]", stdin: str, *, runs: int, warmups: int, cwd: "str | None" = None,
               env: "dict | None" = None) -> "tuple[list[float], int]":
    """`warmups` discarded runs, then `runs` timed around the process. Returns (ms per run, how
    many runs exited non-zero): a failing command is COUNTED, never dropped (a timed error path is
    not the path a session runs)."""
    for _ in range(warmups):
        _run_once(argv, stdin, cwd, env)
    out = [_run_once(argv, stdin, cwd, env) for _ in range(runs)]
    return [ms for ms, _ in out], sum(1 for _, rc in out if rc != 0)


def stats(ms: "list[float]") -> dict:
    s = sorted(ms)
    return {"median_ms": round(statistics.median(s), 2), "p95_ms": round(percentile(s, 0.95), 2),
            "min_ms": round(s[0], 2), "max_ms": round(s[-1], 2)}


# ----------------------------------------------------------------------- envelopes and the render


def _tool_for(matcher: "str | None") -> str:
    if not matcher:
        return "Bash"
    for cand in _TOOL_CANDIDATES:
        try:
            if re.fullmatch(matcher, cand):
                return cand
        except re.error:
            break
    first = matcher.split("|")[0]
    return first if _VALUE_TOKEN.match(first) else "Bash"


def envelope(event: str, matcher: "str | None", cwd: str, transcript: str) -> dict:
    """One fixture envelope per (event, matcher): the keys Claude Code puts on a hook's stdin, with a
    tool the matcher accepts for a tool event."""
    env = {"session_id": SESSION_ID, "transcript_path": transcript, "cwd": cwd,
           "hook_event_name": event, "permission_mode": "default"}
    if event in ("PreToolUse", "PostToolUse"):
        tool = _tool_for(matcher)
        env["tool_name"] = tool
        if tool == "Bash":
            env["tool_input"] = {"command": "echo hi"}
        elif tool in _FILE_TOOLS:
            env["tool_input"] = {"file_path": f"{cwd}/fixture.txt", "old_string": "a",
                                 "new_string": "b", "content": "a"}
        elif tool == "Grep":
            env["tool_input"] = {"pattern": "x"}
        else:
            env["tool_input"] = {}
        if event == "PostToolUse":
            env["tool_response"] = {"success": True}
    elif event == "UserPromptSubmit":
        env["prompt"] = PROMPT_TEXT
    elif event == "SessionStart":
        first = (matcher or "startup").split("|")[0]
        env["source"] = first if _VALUE_TOKEN.match(first) else "startup"
    elif event in ("Stop", "SubagentStop"):
        env["stop_hook_active"] = False
    elif event == "PreCompact":
        env["trigger"] = "manual"
    elif event == "InstructionsLoaded":
        env["file_path"] = f"{cwd}/CLAUDE.md"
        env["load_reason"] = "session_start"
    return env


def recorded_flags(project_root: Path) -> dict:
    p = Path(project_root) / ".claude" / "rmx-hooks.json"
    if not p.is_file():
        raise FileNotFoundError(f"{p}: the project has no recorded hook flags to render")
    return json.loads(p.read_text())["flags"]


def render_block(project_root: Path, flags: dict, store_root: Path) -> dict:
    """The generator's own output for the recorded flags, rendered against `store_root` (a
    throwaway store: the commands carry its path, never the project's)."""
    from refmatrix import hooks
    project_root = Path(project_root)
    return hooks._claude_hook_block(
        store_root, primer=flags.get("primer", True), scan_prompt=flags.get("scan_prompt", True),
        memory_hooks=flags.get("memory_hooks", True),
        composite_every=flags.get("composite_every", 3),
        precompact_checkpoint=flags.get("precompact_checkpoint", True),
        stop_promote=flags.get("stop_promote", True), resume_focus=flags.get("resume_focus", 15),
        enforce=flags.get("enforce"), project_root=project_root,
        instructions=flags.get("instructions"))


def block_commands(block: dict) -> "Iterator[tuple[str, str | None, str]]":
    """(event, matcher, command) of every command entry, in render order."""
    for event, ents in block.get("hooks", {}).items():
        for ent in ents:
            for h in ent.get("hooks", []):
                if h.get("type", "command") == "command":
                    yield event, ent.get("matcher"), h["command"]


# --------------------------------------------------------------------------------- environment


def _git_sha() -> str:
    r = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True)
    sha = r.stdout.strip()
    if r.returncode != 0 or not re.fullmatch(r"[0-9a-f]{40}", sha):
        raise RuntimeError(f"cannot read the sha of {REPO}: {r.stderr.strip() or r.stdout.strip()}")
    return sha


def _claude_version(env: dict) -> str:
    exe = shutil.which("claude", path=env.get("PATH"))
    if not exe:
        return "unavailable (claude is not on PATH)"
    r = subprocess.run([exe, "--version"], capture_output=True, text=True, env=env, timeout=30)
    return (r.stdout.strip() or f"unavailable (claude --version exited {r.returncode})")


def _machine() -> str:
    return f"{platform.machine()} {platform.system()} {platform.release()}, {os.cpu_count()} cpus"


def _unmeasured(project_root: Path, rendered: str, transcript: str, cwd: str,
                env: dict) -> "list[dict]":
    """R3: the hand-written hooks under the project's `.claude/hooks/` that no rendered command
    already runs, and the user-global grep hooks that exist, each with ONE wall-clock timing."""
    from refmatrix import search_hooks
    found: list[Path] = []
    hdir = Path(project_root) / ".claude" / "hooks"
    if hdir.is_dir():
        for p in sorted(hdir.iterdir()):
            if (p.is_file() and not p.name.startswith("_") and os.access(p, os.X_OK)
                    and p.name not in rendered):
                found.append(p)
    # the user-global dir is `$HOME/.claude/hooks`, where settings.json points the grep hooks;
    # `RMX_CLAUDE_HOOKS_DIR` (search_hooks.hooks_dir) is an install redirect, not where a session runs them
    gdir = Path(env.get("HOME") or Path.home()) / ".claude" / "hooks"
    for name in (search_hooks.GUARD_NAME, search_hooks.TEACH_NAME):
        if (gdir / name).is_file():
            found.append(gdir / name)
    out = []
    for p in found:
        matcher = "Grep" if p.name == search_hooks.TEACH_NAME else "Bash"
        event = "PostToolUse" if p.name == search_hooks.TEACH_NAME else "PreToolUse"
        stdin = json.dumps(envelope(event, matcher, cwd, transcript))
        ms, rc = _run_once(["/bin/bash", "-c", f"exec {_q(str(p))}"], stdin, cwd, env)
        out.append({"name": p.name, "wall_ms": round(ms, 2), "exit": rc})
    return out


def _q(s: str) -> str:
    import shlex
    return shlex.quote(s)


def _daemon(env: dict, verb: str) -> None:
    r = subprocess.run(["rmx", "daemon", verb] + (["--no-watch"] if verb == "start" else []),
                       env=env, capture_output=True, text=True, timeout=120)
    if r.returncode != 0:
        raise RuntimeError(f"`rmx daemon {verb}` on the throwaway store exited {r.returncode}: "
                           f"{(r.stderr or r.stdout).strip()[-500:]}")


# ---------------------------------------------------------------------------------------- measure


def measure(project_root, *, runs: int, warmups: int,
            render: "Callable[[Path, dict], dict] | None" = None,
            env: "dict | None" = None, daemon: bool = False) -> dict:
    """Time every command the render holds. `render(project_root, flags)` returns a
    `_claude_hook_block`-shaped dict; the default is the generator fed the recorded flags and a
    THROWAWAY store root. `env` is the base environment of the commands (default: this process's).
    Every command runs with its cwd and `REFMATRIX_ROOT` under the throwaway root (d2)."""
    project_root = Path(project_root).resolve()
    flags = recorded_flags(project_root)
    base = dict(os.environ if env is None else env)
    # a daemon socket path is capped (sun_path ~104 bytes): a daemon run takes its root under /tmp
    tmp = Path(tempfile.mkdtemp(prefix="hc-", dir="/tmp" if daemon else None)).resolve()
    store = tmp / ".refmatrix"
    cwd = tmp / "cwd"
    store.mkdir()
    cwd.mkdir()
    transcript = tmp / "transcript.jsonl"
    transcript.write_text("")
    # the global store (recall events, facts, global memory) is redirected too: a hook command that
    # reads `--scope both` WRITES recall-events.jsonl under RMX_HOME (found 2026-12-01: 178 fixture
    # rows landed in the live global store). The hub's model worker is only a service: its socket is
    # linked in, so an embedding goes the way a session's goes; the global memory store is empty.
    rmx_home = tmp / "home" / ".refmatrix"
    rmx_home.mkdir(parents=True)
    live_home = Path(base.get("RMX_HOME") or Path(base.get("HOME", str(Path.home()))) / ".refmatrix")
    if (live_home / "models.sock").exists():
        (rmx_home / "models.sock").symlink_to(live_home / "models.sock")
    cmd_env = dict(base, REFMATRIX_ROOT=str(store), RMX_HOME=str(rmx_home),
                   CLAUDE_PROJECT_DIR=str(project_root))
    cmd_env["PATH"] = f"{base.get('HOME', '')}/bin{os.pathsep}{base.get('PATH', '')}"
    # the instruction dispatcher reads the project's compiled table and prefilter sidecar from the
    # root's `.claude/` (the rendered commands name `<root>/.claude/rmx-instructions.*`): stage a
    # READ-ONLY copy, or `rules fire` times its missing-table error path, not the dispatcher
    (tmp / ".claude").mkdir()
    for art in sorted((project_root / ".claude").glob("rmx-instructions*")):
        shutil.copyfile(art, tmp / ".claude" / art.name)
    block = (render(project_root, flags) if render is not None
             else render_block(project_root, flags, store))
    started = False
    try:
        if daemon:
            if len(str(store)) > 60:
                raise RuntimeError(f"the throwaway store path is too long for a daemon socket "
                                   f"(sun_path ~104 bytes): {store}; set TMPDIR shorter")
            subprocess.run(["rmx", "init"], env=cmd_env, capture_output=True, text=True, cwd=cwd,
                           timeout=120)
            _daemon(cmd_env, "start")
            started = True
        floor_ms, _ = run_series(["/bin/bash", "-c", "exit 0"], "", runs=runs, warmups=warmups,
                                 cwd=str(cwd), env=cmd_env)
        entries = []
        commands = list(block_commands(block))
        for event, matcher, command in commands:
            # a fresh session per entry: an earlier entry's state files (a compact-marker's gate,
            # a nudge's marker) would send a later entry down a path a new session does not take
            shutil.rmtree(store / "handoffs", ignore_errors=True)
            stdin = json.dumps(envelope(event, matcher, str(cwd), str(transcript)))
            ms, failed = run_series(["/bin/bash", "-c", command], stdin, runs=runs, warmups=warmups,
                                    cwd=str(cwd), env=cmd_env)
            key, keys = command_keys(command)
            entries.append({"event": event, "matcher": matcher, "key": key, "keys": keys,
                            "command": command, "failed_runs": failed, **stats(ms)})
        more, _ = run_series(["/bin/bash", "-c", "exit 0"], "", runs=runs, warmups=0,
                             cwd=str(cwd), env=cmd_env)
        floor = stats(floor_ms + more)
        for e in entries:
            e["floor_ms"] = floor["median_ms"]
            e["added_ms"] = round(e["median_ms"] - floor["median_ms"], 2)
        rendered_text = "\n".join(c for _, _, c in commands)
        unmeasured = _unmeasured(project_root, rendered_text, str(transcript), str(cwd), cmd_env)
        return {"sha": _git_sha(), "claude_version": _claude_version(cmd_env),
                "machine": _machine(), "load_avg": [round(x, 2) for x in os.getloadavg()],
                "runs": runs, "warmups": warmups, "daemon": daemon, "floor": floor,
                "entries": entries, "unmeasured": unmeasured}
    finally:
        if started:
            _daemon(cmd_env, "stop")
        shutil.rmtree(tmp, ignore_errors=True)


def main(argv: "list[str] | None" = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--project", required=True, type=Path, help="a project holding .claude/rmx-hooks.json")
    ap.add_argument("--runs", type=int, default=DEFAULT_RUNS)
    ap.add_argument("--warmups", type=int, default=DEFAULT_WARMUPS)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--daemon", action="store_true",
                    help="start a daemon of the throwaway store (through the rmx on PATH)")
    a = ap.parse_args(argv)
    res = measure(a.project, runs=a.runs, warmups=a.warmups, daemon=a.daemon)
    a.out.write_text(json.dumps(res, indent=1) + "\n")
    print(f"timed {len(res['entries'])} commands, {len(res['unmeasured'])} unmeasured -> {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
