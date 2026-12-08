"""The ONE builder of a throwaway checkout holding the GMD lint gate (task 31.3 R6, 2026-11-29).

WHY (ruling L133, ch-bsd 31.3 spec r1 `B2`). Three test helpers built such a checkout by hand,
each copying its own list of the gate's files: `_gate_root` in `tests/test_gmd_anchor_parity.py`
(also used by `tests/test_bug230_repo_scope_gate.py`), `_gate_root` in `tests/test_rule_docs_in_graph.py`
and `_root` in `tests/test_bug216_scope_parity.py`. All three had to learn about
`scripts/gmd_memdir.py` in T0.1' (ruling L126, MEH-2), and would each have had to learn about
`scripts/check-ledger-anchors.py` now and `tools/gmd/resolve.py` when 31.6 lands. Now
`scripts/lint-gmd.sh` declares every file the gate runs or imports in `# gate-file: <path>` lines,
and this module copies exactly that set from the checkout, so a new gate file is one line in the
wrapper and nothing here. A declared Python file that imports a module beside it must declare
that module too (`#r6-imports`): otherwise every copied tree would fail at a distance.

`tests/test_gmd_gate_tree.py` held the acceptance tests and the bypass scan that kept every
other test from building a gate tree by hand; it was cut by `2c57b794` (test-fold-cull,
2026-11-30), so neither runs today (bsd-353, 2026-12-08). Fixture docs stay each caller's business; the one
exception is `ledger=True`, the minimal ledger doc the gate's third step needs as input (it
exits 2 on a tree with no ledger doc, task 31.3 `#r3`).
"""
from __future__ import annotations

import ast
import os
import re
import shutil
import sys
from pathlib import Path

import rmx_sandbox  # task-29.4 #r5: test roots live under the sandbox root (short_root)

REPO = Path(__file__).resolve().parents[1]
WRAPPER = "scripts/lint-gmd.sh"
_GATE_FILE = re.compile(r"^#\s*gate-file:\s*(\S+)\s*$")

# The gate's third step exits 2 on a tree with no ledger doc (task 31.3 `#r3`); a tree that must
# pass the whole gate needs one. Id `bsd-impressions` at the window's own path, so it is the doc
# the step requires to be selected.
MINI_LEDGER = (
    '---\ngmd: "0.1"\nid: bsd-impressions\ntitle: "Fixture ledger"\ntags: [bsd, impressions]\n'
    "---\n\n# Fixture ledger {#root}\n\n"
    "- 2026-11-29 (fixture): A WHOLE LEDGER BULLET ENDS WITH ITS ID. {#imp-fixture-whole}\n")
MINI_LEDGER_PATH = "workflow/bullshit/IMPRESSIONS.md"


def gate_files(wrapper: Path) -> list:
    """The `# gate-file:` paths `wrapper` declares, in order (relative to the checkout root)."""
    return [m.group(1) for m in map(_GATE_FILE.match, Path(wrapper).read_text().splitlines())
            if m]


def _imported_modules(path: Path) -> set:
    """Top-level module names a Python file imports (`import a.b` -> `a`; relative imports
    count by their module name)."""
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    out = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            out |= {a.name.split(".")[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom) and n.module:
            out.add(n.module.split(".")[0])
    return out


def undeclared_sibling_imports(checkout: Path = REPO) -> list:
    """For each declared `.py` gate file of `checkout`, each module it imports that exists
    beside it (`<dir>/<name>.py` or `<dir>/<name>/`) and is not declared. One line each."""
    checkout = Path(checkout)
    declared = gate_files(checkout / WRAPPER)
    out = []
    for rel in declared:
        if not rel.endswith(".py"):
            continue
        here = (checkout / rel).parent
        for name in sorted(_imported_modules(checkout / rel)):
            for cand in (here / f"{name}.py", here / name):
                if cand.exists():
                    crel = cand.relative_to(checkout).as_posix()
                    if crel not in declared and not any(d.startswith(crel + "/")
                                                        for d in declared):
                        out.append(f"{rel} imports {name} ({crel}), which is not a declared "
                                   "gate-file")
                    break
    return out


def build(prefix: "str | None" = None, *, into: "Path | None" = None, source: Path = REPO,
          venv: bool = False, overrides: "dict | None" = None, ledger: bool = False) -> Path:
    """A fresh root under `rmx_sandbox.short_root(prefix)` holding the gate: exactly the files
    `source`'s wrapper declares, copied from `source` (or written from `overrides[path]`, the
    bug-179 tests' planted linter), an empty `.git` marker (the scanned files' repo root is this
    root however a script derives it), and a `src` symlink to this checkout's `src`.

    `into=<dir>` places the same files into an existing project instead (I1.e's sandbox
    project, `tests/test_instruction_checks.py::_install_gmd_lint`, merged after 31.3's base);
    that project's `.git` and `src` are its own, so neither is added there.

    `venv=True` adds the dev interpreter as a `.venv-eval` symlink to the running interpreter's
    prefix; the other way the wrapper takes it is `RMX_DEV_PYTHON`, which `gate_env` sets.
    `ledger=True` writes `MINI_LEDGER`. Returns the root (not resolved)."""
    if (prefix is None) == (into is None):
        raise ValueError("build() takes exactly one of `prefix` (a new root) or `into`")
    if into is not None and not Path(into).is_dir():
        raise ValueError(f"build(into=…): {into} is not an existing directory")
    source = Path(source)
    overrides = dict(overrides or {})
    files = gate_files(source / WRAPPER)
    unknown = sorted(set(overrides) - set(files))
    if unknown:
        raise ValueError(f"overrides for files the gate does not declare: {unknown}")
    undeclared = undeclared_sibling_imports(source)
    if undeclared:
        raise ValueError("the gate's file set is incomplete:\n" + "\n".join(undeclared))
    root = Path(rmx_sandbox.short_root(prefix)) if into is None else Path(into)
    for rel in files:
        dst = root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        if rel in overrides:
            dst.write_text(overrides[rel])
            shutil.copymode(source / rel, dst)
        else:
            shutil.copy2(source / rel, dst)
    if into is None:
        (root / ".git").mkdir()
        (root / "src").symlink_to(REPO / "src")
    if venv:
        prefix_dir = Path(sys.prefix)
        assert (prefix_dir / "bin" / "python").exists(), f"no venv python under {prefix_dir}"
        (root / ".venv-eval").symlink_to(prefix_dir)
    if ledger:
        p = root / MINI_LEDGER_PATH
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(MINI_LEDGER)
    return root


def gate_env(*, dev_python: bool = False) -> dict:
    """The environment a gate run gets: this one without `PYTHONPATH` (the gate's scripts pick
    their own imports) and without `RMX_DEV_PYTHON`, unless `dev_python=True` names the running
    interpreter there (bug-253: a checkout with no `.venv-eval` runs the dev tree's)."""
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "RMX_DEV_PYTHON")}
    if dev_python:
        env["RMX_DEV_PYTHON"] = sys.executable
    return env
