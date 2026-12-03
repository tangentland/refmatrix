"""`scripts/patch-tldr.py` (POP row 1r, bug-526): carry llm-tldr's module-alias call fix.

Every case drives the script's CLI as a subprocess, the way the lead runs it, on a fake llm-tldr
package dir that holds the anchor block of `cross_file_calls.py` (unpatched, patched, moved). No
tldr install is needed. The verification run and the interpreter discovery cross a process
boundary (`tldr warm`, the interpreter named by a launcher's shebang), so those two are a fake
`tldr` shell script and a fake interpreter wrapper, registered in
`workflow/test_mock_registry.md`.
"""
from __future__ import annotations

import json
import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest

_SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "patch-tldr.py"
_VERSION = "9.9.9"

# Written out here, not imported from the script: a copy of llm-tldr 1.5.2's block, so a drift of
# the script's anchor from the real code is the test's to see.
_HEAD = "def _build_python_call_graph():\n    for call_type, call_target in calls:\n"
_UNPATCHED = _HEAD + """\
                elif call_type == 'attr':
                    parts = call_target.split('.', 1)
                    if len(parts) == 2:
                        obj, method = parts
                        if obj in module_imports:
                            module = module_imports[obj]
                            simple_module = module.split('.')[-1]
                            key = (simple_module, method)
                            if key in func_index:
                                dst_file = func_index[key]
                                graph.add_edge(rel_path, caller_func, dst_file, method)
                elif call_type == 'ref':
                    graph.add_edge(rel_path, caller_func, rel_path, call_target)
"""
_PATCHED = _UNPATCHED.replace(
    "                elif call_type == 'ref':\n",
    """\
                        elif obj in import_map:
                            # `from pkg import mod [as m]` binds a submodule
                            # name, so `m.func()` is a call into mod.
                            _pkg, name = import_map[obj]
                            key = (name, method)
                            if key in func_index:
                                dst_file = func_index[key]
                                graph.add_edge(rel_path, caller_func, dst_file, method)
                elif call_type == 'ref':
""")
_MOVED = _UNPATCHED.replace("if obj in module_imports:", "if obj in self._module_imports:")

_EDGES = [
    {"from_file": "pkg/with_alias.py", "from_func": "via_alias",
     "to_file": "pkg/mod.py", "to_func": "helper"},
    {"from_file": "pkg/plain.py", "from_func": "via_plain",
     "to_file": "pkg/mod.py", "to_func": "helper"},
]


def _site_packages(tmp_path: Path, source: str) -> Path:
    """A fake site-packages: `tldr/cross_file_calls.py` plus the dist-info that names the version."""
    sp = tmp_path / "site-packages"
    pkg = sp / "tldr"
    (pkg / "__pycache__").mkdir(parents=True)
    (pkg / "__pycache__" / "cross_file_calls.cpython-312.pyc").write_bytes(b"stale")
    (pkg / "__init__.py").write_text("")
    (pkg / "cross_file_calls.py").write_text(source)
    (sp / f"llm_tldr-{_VERSION}.dist-info").mkdir()
    return pkg


def _run(*args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(_SCRIPT), *args], capture_output=True, text=True,
                          env={**os.environ, **(env or {})}, timeout=120)


def _executable(path: Path, text: str) -> Path:
    path.write_text(text)
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return path


def _fake_tldr(tmp_path: Path, edges: list[dict]) -> Path:
    """A `tldr` whose `warm <root>` writes <root>/.tldr/cache/call_graph.json with `edges`."""
    payload = tmp_path / "edges.json"
    payload.write_text(json.dumps({"edges": edges, "languages": ["python"]}))
    return _executable(tmp_path / "tldr", f"""#!/bin/sh
[ "$1" = warm ] || exit 9
mkdir -p "$2/.tldr/cache" && cp '{payload}' "$2/.tldr/cache/call_graph.json"
""")


@pytest.mark.parametrize(
    "source, rc, word",
    [(_UNPATCHED, 1, "unpatched"), (_PATCHED, 0, "patched"), (_MOVED, 2, "moved")],
    ids=["unpatched", "patched", "moved"],
)
def test_check_reports_the_state_by_exit_code(tmp_path, source, rc, word):
    pkg = _site_packages(tmp_path, source)
    r = _run("--check", "--package-dir", str(pkg))
    assert (r.returncode, r.stdout.strip().endswith(word)) == (rc, True), r.stdout + r.stderr
    assert (pkg / "cross_file_calls.py").read_text() == source  # --check writes nothing


def test_apply_backs_up_patches_clears_pycache_and_is_idempotent(tmp_path):
    pkg = _site_packages(tmp_path, _UNPATCHED)
    target = pkg / "cross_file_calls.py"
    backup = pkg / f"cross_file_calls.py.orig-{_VERSION}"

    r = _run("--apply", "--no-verify", "--package-dir", str(pkg))
    assert r.returncode == 0, r.stdout + r.stderr
    assert "verification skipped" in r.stdout  # a skipped verification is said, never silent
    assert target.read_text() == _PATCHED
    assert backup.read_text() == _UNPATCHED
    assert not (pkg / "__pycache__").exists()
    assert _run("--check", "--package-dir", str(pkg)).returncode == 0

    backup.write_text("marker: the second apply must not touch the backup")
    r2 = _run("--apply", "--no-verify", "--package-dir", str(pkg))
    assert r2.returncode == 0 and "already patched" in r2.stdout, r2.stdout + r2.stderr
    assert target.read_text() == _PATCHED
    assert backup.read_text().startswith("marker:")
    assert sorted(p.name for p in pkg.glob("cross_file_calls.py*")) == [
        "cross_file_calls.py", f"cross_file_calls.py.orig-{_VERSION}"]


def test_apply_refuses_when_the_code_moved(tmp_path):
    pkg = _site_packages(tmp_path, _MOVED)
    r = _run("--apply", "--no-verify", "--package-dir", str(pkg))
    assert r.returncode == 2, r.stdout + r.stderr
    assert "not found" in r.stderr
    assert (pkg / "cross_file_calls.py").read_text() == _MOVED
    assert not list(pkg.glob("cross_file_calls.py.orig-*"))
    assert (pkg / "__pycache__").exists()


def test_apply_verifies_on_the_fixture_with_tldr_warm(tmp_path):
    pkg = _site_packages(tmp_path, _UNPATCHED)
    tldr = _fake_tldr(tmp_path, _EDGES)
    r = _run("--apply", "--package-dir", str(pkg), "--tldr-bin", str(tldr))
    assert r.returncode == 0, r.stdout + r.stderr
    assert "verified" in r.stdout
    assert (pkg / "cross_file_calls.py").read_text() == _PATCHED


def test_failed_verification_restores_the_original(tmp_path):
    pkg = _site_packages(tmp_path, _UNPATCHED)
    tldr = _fake_tldr(tmp_path, _EDGES[:1])  # one of the two edges never appears
    r = _run("--apply", "--package-dir", str(pkg), "--tldr-bin", str(tldr))
    assert r.returncode == 3, r.stdout + r.stderr
    assert "pkg/plain.py" in r.stderr and "restored" in r.stderr
    assert (pkg / "cross_file_calls.py").read_text() == _UNPATCHED
    assert _run("--check", "--package-dir", str(pkg)).returncode == 1


def test_default_discovery_follows_the_launcher_shebang(tmp_path):
    """No flag names the package: REFMATRIX_TLDR_BIN -> its `#!` interpreter -> `import tldr`."""
    pkg = _site_packages(tmp_path, _UNPATCHED)
    # The script runs `<python> -I -c <code>`; -I drops PYTHONPATH, so the wrapper puts the fake
    # site-packages on sys.path itself and runs the code it was handed.
    wrapper = _executable(tmp_path / "py", f"""#!/bin/sh
shift 2
exec '{sys.executable}' -c "import sys; sys.path.insert(0, '{pkg.parent}'); $1"
""")
    launcher = _executable(tmp_path / "tldr-launcher", f"#!{wrapper}\n")
    r = _run("--check", env={"REFMATRIX_TLDR_BIN": str(launcher)})
    assert r.returncode == 1, r.stdout + r.stderr
    assert str(pkg / "cross_file_calls.py") in r.stdout


def test_an_unlocatable_install_is_exit_4_with_a_reason(tmp_path):
    r = _run("--check", env={"REFMATRIX_TLDR_BIN": str(tmp_path / "missing"),
                             "PATH": str(tmp_path)})
    assert r.returncode == 4 and "patch-tldr:" in r.stderr, r.stdout + r.stderr
