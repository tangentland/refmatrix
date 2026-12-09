"""`tools/split_module.py`, the tool that makes every move of task 29.5 (R3), and the package's
late binding that the move relies on (AC-3).

Why (task 29.5, 2026-11-30): `cli.py` becomes the package `refmatrix/cli/`, and 189 test sites
patch a name on `refmatrix.cli` before a command runs. A moved command that bound a core name by
`from refmatrix.cli import` would call the real one, silently (`#fact-patch`). So the tool
rewrites a free core name to `_cli.<name>` and nothing else, and these tests hold the two ways it
can be wrong: a shadowing parameter, local, enclosing local or comprehension variable rewritten
(the moved code then reads the core's def instead of its own value), or a free reference left
bare (the patch misses). `--check` re-derives the same answer from the compiler's `symtable`.
"""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest
from click.testing import CliRunner

REPO = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("split_module", REPO / "tools" / "split_module.py")
sm = importlib.util.module_from_spec(_spec)
sys.modules["split_module"] = sm
_spec.loader.exec_module(sm)

CORE = '''"""A synthetic core."""
from __future__ import annotations

import os
from pathlib import Path

import click

console = object()
_STATE = None


def helper(x):
    return x


@click.group()
def main():
    pass


def _root():
    return Path(os.getcwd())
'''


def _map(symbols: dict, patched=("_root",)) -> dict:
    return {"core": "src/pkg/core/__init__.py", "package": "pkg.core", "alias": "_cli",
            "core_import": "from pkg import core as _cli", "member_doc": '"""{member}."""\n',
            "table": {}, "patched": list(patched), "read": [], "reexport_extra": [],
            "absent_at_base": [], "symbols": symbols, "order": ["m_cmds"],
            "map_file": "tools/split_maps/t.json"}


def _plan(tmp_path: Path, unit: str, names: "list[str]"):
    core = tmp_path / "src" / "pkg" / "core" / "__init__.py"
    core.parent.mkdir(parents=True, exist_ok=True)
    core.write_text(CORE + "\n\n" + textwrap.dedent(unit).strip("\n") + "\n")
    return sm.plan_move(_map({n: "m_cmds" for n in names}), tmp_path, "m_cmds")


def _body(member_text: str) -> str:
    return member_text.split("from pkg import core as _cli\n", 1)[1]


# The four shadows: a name bound in the moved code's own scope chain is never rewritten.
@pytest.mark.parametrize("label,unit,keep", [
    ("parameter", "def f(helper):\n    return helper(1)\n", "return helper(1)"),
    ("local", "def f():\n    helper = len\n    return helper([1])\n", "return helper([1])"),
    ("enclosing local",
     "def f():\n    helper = len\n\n    def g():\n        return helper([1])\n    return g\n",
     "return helper([1])"),
    ("comprehension variable", "def f(xs):\n    return [helper for helper in xs]\n",
     "[helper for helper in xs]"),
])
def test_a_shadowing_name_is_never_rewritten(tmp_path, label, unit, keep):
    body = _body(_plan(tmp_path, unit, ["f"]).member_text)
    assert keep in body and "_cli.helper" not in body, f"{label}: {body}"


# The same four positions with the name free: each is rewritten to the core alias.
@pytest.mark.parametrize("label,unit,want", [
    ("free in a function", "def f(x):\n    return helper(x)\n", "return _cli.helper(x)"),
    ("free beside a local", "def f():\n    other = 1\n    return helper(other)\n",
     "return _cli.helper(other)"),
    ("free in an enclosed function",
     "def f():\n    def g():\n        return helper(1)\n    return g\n", "return _cli.helper(1)"),
    ("free in a comprehension", "def f(xs):\n    return [helper(x) for x in xs]\n",
     "[_cli.helper(x) for x in xs]"),
])
def test_a_free_core_name_is_read_through_the_core(tmp_path, label, unit, want):
    body = _body(_plan(tmp_path, unit, ["f"]).member_text)
    assert want in body, f"{label}: {body}"


def test_a_decorator_and_state_read_through_the_core_and_an_import_is_imported(tmp_path):
    p = _plan(tmp_path, '''
        @main.command()
        def cmd():
            return (_STATE, console, _root(), Path("x"), os.sep)
        ''', ["cmd"])
    assert "@_cli.main.command()" in p.member_text
    assert "(_cli._STATE, _cli.console, _cli._root(), Path(\"x\"), os.sep)" in p.member_text
    assert "import os\nfrom pathlib import Path\n" in p.member_text, p.member_text
    assert "def cmd" not in p.core_text


@pytest.mark.parametrize("unit,names,why", [
    ("def f():\n    global _STATE\n    _STATE = 1\n", ["f"], "`global` statement"),
    ("def f():\n    return nowhere(1)\n", ["f"], "resolves to nothing"),
    ("def f():\n    return __file__\n", ["f"], "module dunder"),
])
def test_the_tool_refuses_a_global_and_an_unresolvable_name(tmp_path, unit, names, why):
    with pytest.raises(sm.SplitError, match=why):
        _plan(tmp_path, unit, names)


def test_a_patched_name_never_moves(tmp_path):
    core = tmp_path / "src" / "pkg" / "core" / "__init__.py"
    core.parent.mkdir(parents=True)
    core.write_text(CORE)
    with pytest.raises(sm.SplitError, match="patched names never move"):
        sm.plan_move(_map({"_root": "m_cmds"}), tmp_path, "m_cmds")


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True,
                          text=True).stdout.strip()


def _repo_with_a_move(tmp_path: Path) -> "tuple[Path, dict, str]":
    repo = tmp_path / "r"
    core = repo / "src" / "pkg" / "core" / "__init__.py"
    core.parent.mkdir(parents=True)
    core.write_text(CORE + "\n\ndef f(x, helper=None):\n    return helper or _root() or "
                    "[helper for helper in x] or os.sep\n")
    m = _map({"f": "m_cmds"})
    (repo / "tools" / "split_maps").mkdir(parents=True)
    (repo / "tools" / "split_maps" / "t.json").write_text(json.dumps(m))
    _git(repo, "init", "-q")
    _git(repo, "-c", "user.name=t", "-c", "user.email=t@t", "add", "-A")
    _git(repo, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "base")
    parent = _git(repo, "rev-parse", "HEAD")
    sm.write_move(m, repo, "m_cmds")
    _git(repo, "-c", "user.name=t", "-c", "user.email=t@t", "add", "-A")
    _git(repo, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "move")
    return repo, m, parent


def test_check_passes_a_tool_made_move_and_names_a_hand_edit(tmp_path):
    repo, m, parent = _repo_with_a_move(tmp_path)
    assert sm.check(m, parent, repo) == []
    member = repo / "src" / "pkg" / "core" / "m_cmds.py"
    member.write_text(member.read_text().replace("os.sep", "os.pathsep"))
    _git(repo, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qam", "hand edit")
    probs = sm.check(m, parent, repo)
    assert any("HEAD differs from the replay" in p for p in probs), probs


@pytest.mark.parametrize("orig,new,why", [
    ("def f(helper):\n    return helper\n", "def f(helper):\n    return _cli.helper\n",
     "symbol helper changed"),
    ("def f():\n    return helper\n", "def f():\n    return helper\n", "global helper left bare"),
    ("def f():\n    return helper\n", "def f():\n    return _cli.helper + 1\n",
     "more than `_cli.` insertions"),
])
def test_the_symtable_recheck_names_a_wrong_rewrite(orig, new, why):
    probs = sm.symtable_check(orig, new, {"helper"}, "_cli", set())
    assert any(why in p for p in probs), probs


@pytest.mark.parametrize("orig,new", [
    ("def f(helper):\n    return helper\n", "def f(helper):\n    return helper\n"),
    ("def f():\n    return helper\n", "def f():\n    return _cli.helper\n"),
])
def test_the_symtable_recheck_passes_a_right_rewrite(orig, new):
    assert sm.symtable_check(orig, new, {"helper"}, "_cli", set()) == []


def test_the_naming_check_names_a_stdlib_stem(tmp_path):
    """AC-4: after the fork-safety re-exec a spawned process runs `cli/__main__.py` as a
    script, with `src/refmatrix/cli/` first on its import path; a member named like a stdlib
    or installed module would shadow it there (`#fact-argv`)."""
    (tmp_path / "json.py").write_text("")
    (tmp_path / "grep_cmds.py").write_text("")
    bad = sm.naming_problems([tmp_path])
    assert len(bad) == 1 and "json" in bad[0], bad
    pkg = REPO / "src" / "refmatrix"
    dirs = [pkg] + ([pkg / "cli"] if (pkg / "cli").is_dir() else [])
    assert sm.naming_problems(dirs) == []


# ---- AC-3: the patch still lands ---------------------------------------------------------

class _Hit(Exception):
    pass


def _cli_map() -> dict:
    return json.loads((REPO / "tools" / "split_maps" / "cli.json").read_text())


# (name patched on refmatrix.cli, argv, the moved callback that reads it)
_PROBES = [
    ("_root", ["handoff", "precompact"], "handoff_precompact"),
    ("_resolve_partition", ["info"], "info"),
    ("_store", ["pairs", "compile"], "pairs_compile"),
    ("_reader_store", ["derive", "status"], "derive_status_cmd"),
    ("_memory_intent", ["memory", "forget", "x", "--yes"], "memory_forget"),
    ("_should_via_replica", ["query", "linkage:mentions"], "query"),
]


@pytest.mark.repo_guard("code")
@pytest.mark.parametrize("name,argv,reader", _PROBES, ids=[p[0] for p in _PROBES])
def test_a_patch_on_refmatrix_cli_reaches_the_moved_command(tmp_path, monkeypatch, name, argv,
                                                            reader):
    """AC-3: the patch is set on `refmatrix.cli` and the command's own code calls it. After
    the command's member has moved, the call comes from the member's file."""
    from refmatrix import cli
    monkeypatch.setenv("REFMATRIX_ROOT", str(tmp_path / ".refmatrix"))
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    real = getattr(cli, name)
    seen: list = []

    def sentinel(*a, **k):
        code = sys._getframe(1).f_code
        seen.append((code.co_name, code.co_filename))
        if code.co_name == reader:
            raise _Hit(name)
        return real(*a, **k)

    monkeypatch.setattr(cli, name, sentinel)
    r = CliRunner().invoke(cli.main, argv)
    assert isinstance(r.exception, _Hit), (r.exit_code, r.output, seen)
    member = _cli_map()["symbols"].get(reader)
    path = Path(cli.__file__)
    if member and (path.parent / f"{member}.py").exists():
        path = path.parent / f"{member}.py"
    assert (reader, str(path)) in seen, seen


def test_a_partition_flag_reaches_the_moved_command(tmp_path, monkeypatch):
    """AC-3 for module state: `-p` sets `_partition_override` in the core, and the moved
    `derive denotes` reads it through the core (the one-copy rule's subject, bug-383)."""
    from refmatrix import cli, verbs
    monkeypatch.setenv("REFMATRIX_ROOT", str(tmp_path / ".refmatrix"))
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("RMX_PARTITION", raising=False)
    monkeypatch.chdir(tmp_path)

    def capture(root, *, partition=None, **kw):
        raise _Hit(partition)

    monkeypatch.setattr(verbs, "derive_denotes", capture)
    r = CliRunner().invoke(cli.main, ["-p", "probe-part", "derive", "denotes"])
    assert isinstance(r.exception, _Hit) and r.exception.args == ("probe-part",), \
        (r.exit_code, r.output)
