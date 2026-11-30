"""cli._reexec_for_fork_safety: the macOS guard that re-execs once so a fresh
libobjc loads with the initialize-after-fork check disabled.

libobjc caches OBJC_DISABLE_INITIALIZE_FORK_SAFETY at image load, so setting it
from Python is too late for the daemon's no-exec os.fork(). The only fix is to
re-exec with the var already present. These tests lock that contract without
actually exec'ing (os.execv is monkeypatched).
"""
from __future__ import annotations

import os

from refmatrix import cli


def test_reexecs_on_darwin_when_var_unset(monkeypatch):
    monkeypatch.setattr(cli.sys, "platform", "darwin")
    monkeypatch.delenv("OBJC_DISABLE_INITIALIZE_FORK_SAFETY", raising=False)
    monkeypatch.setattr(cli.sys, "argv", ["/path/to/rmx", "focus", "tail"])
    calls: list = []
    monkeypatch.setattr(os, "execv", lambda exe, argv: calls.append((exe, argv)))

    cli._reexec_for_fork_safety()

    # Var is set before exec so the re-exec'd process short-circuits (no loop).
    assert os.environ["OBJC_DISABLE_INITIALIZE_FORK_SAFETY"] == "YES"
    assert os.environ["TOKENIZERS_PARALLELISM"] == "false"
    assert len(calls) == 1
    exe, argv = calls[0]
    assert exe == cli.sys.executable
    assert argv == [cli.sys.executable, "/path/to/rmx", "focus", "tail"]


def test_no_reexec_when_var_already_set(monkeypatch):
    """A launchd plist (or shell export) that already provides the var must
    short-circuit — no exec cost, no loop."""
    monkeypatch.setattr(cli.sys, "platform", "darwin")
    monkeypatch.setenv("OBJC_DISABLE_INITIALIZE_FORK_SAFETY", "YES")
    calls: list = []
    monkeypatch.setattr(os, "execv", lambda exe, argv: calls.append(1))

    cli._reexec_for_fork_safety()

    assert calls == []


def test_no_reexec_off_darwin(monkeypatch):
    monkeypatch.setattr(cli.sys, "platform", "linux")
    monkeypatch.delenv("OBJC_DISABLE_INITIALIZE_FORK_SAFETY", raising=False)
    calls: list = []
    monkeypatch.setattr(os, "execv", lambda exe, argv: calls.append(1))

    cli._reexec_for_fork_safety()

    assert calls == []
    # Off darwin we don't touch the env either.
    assert "OBJC_DISABLE_INITIALIZE_FORK_SAFETY" not in os.environ


def test_exec_failure_does_not_raise(monkeypatch):
    """If execv fails (e.g. ENOMEM) we must fall through, not crash startup."""
    monkeypatch.setattr(cli.sys, "platform", "darwin")
    monkeypatch.delenv("OBJC_DISABLE_INITIALIZE_FORK_SAFETY", raising=False)
    monkeypatch.setattr(cli.sys, "argv", ["/path/to/rmx"])

    def boom(exe, argv):
        raise OSError("cannot exec")

    monkeypatch.setattr(os, "execv", boom)
    cli._reexec_for_fork_safety()  # must not raise


# ---- the entry points as processes (task 29.5 AC-4, AC-11) -------------------------------
#
# Why (2026-11-30, task 29.5): `cli.py` becomes the package `refmatrix/cli/`. Under `-m` the
# interpreter then runs `cli/__main__.py`, and the re-exec above re-runs it as a plain script
# (`sys.argv[0]` is that file). These run the real entry points in child processes, with and
# without the re-exec, so the package's `__main__` and the console scripts are tested as users
# start them, not only `main` through CliRunner.

import subprocess  # noqa: E402
import sys  # noqa: E402
from pathlib import Path  # noqa: E402

import pytest  # noqa: E402

_REPO = Path(__file__).resolve().parents[1]


def _child_env(tmp_path: Path, **extra: str) -> dict:
    env = {k: v for k, v in os.environ.items() if k != "OBJC_DISABLE_INITIALIZE_FORK_SAFETY"}
    env["PYTHONPATH"] = os.pathsep.join([str(_REPO / "src"), env.get("PYTHONPATH", "")])
    env["REFMATRIX_ROOT"] = str(tmp_path / ".refmatrix")
    env.update(extra)
    return env


@pytest.mark.parametrize("reexec", [True, False], ids=["with-reexec", "without-reexec"])
def test_python_m_refmatrix_cli_version_exits_0(tmp_path, reexec):
    """AC-4: `python -m refmatrix.cli version` runs, whether the fork-safety re-exec runs
    (the var unset on macOS) or not (the var set, as a launchd plist sets it)."""
    extra = {} if reexec else {"OBJC_DISABLE_INITIALIZE_FORK_SAFETY": "YES"}
    r = subprocess.run([sys.executable, "-m", "refmatrix.cli", "version"], cwd=tmp_path,
                       env=_child_env(tmp_path, **extra), capture_output=True, text=True,
                       timeout=120)
    assert r.returncode == 0, (r.stdout, r.stderr)
    assert r.stdout.strip(), "version printed nothing"


def test_the_console_scripts_resolve_cli_entry_in_a_child(tmp_path):
    """AC-4, AC-11: every `[project.scripts]` entry (`rmx`, `refmatrix`) names
    `refmatrix.cli:cli_entry`, and that name imports in a fresh interpreter."""
    code = ("import importlib, json, tomllib\n"
            "scripts = tomllib.load(open('pyproject.toml', 'rb'))['project']['scripts']\n"
            "out = {}\n"
            "for name, target in scripts.items():\n"
            "    mod, _, attr = target.partition(':')\n"
            "    fn = getattr(importlib.import_module(mod), attr)\n"
            "    out[name] = [target, fn.__module__, fn.__qualname__, callable(fn)]\n"
            "print(json.dumps(out, sort_keys=True))\n")
    r = subprocess.run([sys.executable, "-c", code], cwd=_REPO, env=_child_env(tmp_path),
                       capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr
    import json
    got = json.loads(r.stdout)
    assert got == {n: ["refmatrix.cli:cli_entry", "refmatrix.cli", "cli_entry", True]
                   for n in ("refmatrix", "rmx")}, got


def test_a_python_m_process_holds_one_copy_of_the_cli(tmp_path):
    """bug-383, ADR 0006 #one-copy (plan-29 D24): under `python -m refmatrix.cli -p X`, the
    module an engine import of `refmatrix.cli` returns (as `handoff` and `telemetry` do) must be
    the CLI that parsed `-p`. With `cli.py` run as `__main__` it was a second copy whose
    `_partition_override` was unset.

    The child runs `runpy._run_module_as_main`, the function the interpreter's `-m` calls, and
    reads the state through `refmatrix.cli` when the command has exited. The re-exec is off
    (the var set), because an exec would replace the probe; the re-exec itself is covered by
    `test_python_m_refmatrix_cli_version_exits_0`."""
    code = ("import json, runpy, sys\n"
            "try:\n"
            "    runpy._run_module_as_main('refmatrix.cli')\n"
            "except SystemExit as e:\n"
            "    code = e.code\n"
            "import refmatrix.cli as pkg\n"
            "main_mod = sys.modules['__main__']\n"
            "print(json.dumps({'exit': code, 'override': pkg._partition_override,\n"
            "                  'main_is_pkg_main': getattr(main_mod, 'main', pkg.main) is pkg.main,"
            "\n                  'main_file': getattr(main_mod, '__file__', None)}))\n")
    r = subprocess.run([sys.executable, "-c", code, "-p", "probe-part", "version"],
                       cwd=tmp_path, capture_output=True, text=True, timeout=120,
                       env=_child_env(tmp_path, OBJC_DISABLE_INITIALIZE_FORK_SAFETY="YES"))
    assert r.returncode == 0, r.stderr
    import json
    got = json.loads(r.stdout.strip().splitlines()[-1])
    assert got["exit"] in (0, None), got
    assert got["override"] == "probe-part" and got["main_is_pkg_main"], (
        f"two copies of the CLI in a -m process: refmatrix.cli._partition_override is "
        f"{got['override']!r} after -p probe-part ({got['main_file']} ran as __main__)")
