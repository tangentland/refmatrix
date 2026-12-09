"""Imports point down (ADR 0006 #layering, task 29.5 R2b): the censuses that hold the top edge.

Why (2026-11-30, task 29.5): the engine already reaches up into the adapter (`handoff` and
`telemetry` import `refmatrix.cli` inside functions), and under `python -m refmatrix.cli` each
such import loaded a SECOND copy of the CLI with its own `_partition_override` (bug-383). The
package move keeps those two importers where they are (their bodies read names tests patch on
`refmatrix.cli`) and this file stops a third from appearing:

- L1: nothing outside `refmatrix.cli` imports it, at module level or inside a function; the
  allow list has two entries keyed by module and the names taken, each with an owner spec.
- L2: the engine does not import `verbs`: a shrink-only ratchet per module.
- Inside the package (ADR 0006 #late-core-list 1-2, AC-3): a member reads core names late as
  `_cli.<name>`; it never binds one with `from refmatrix.cli import`, never imports a sibling,
  and holds no `global` statement.

Each census plants its must-fail cases on a synthetic tree, so it is seen to fire on input the
real tree does not contain (a clean corpus cannot show that a gate still checks).
"""
from __future__ import annotations

import ast
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SRC = REPO / "src" / "refmatrix"
PLANS = REPO / "workflow" / "plans"

# L1's allow list (ADR 0006 #census-exceptions): importing module -> names taken, owner.
L1_ALLOWED = {
    "handoff": ({"_sync_memory_dir", "_subject_link", "_subject_upsert"},
                "task-29.3-converge-shapes#slice-h"),
    "telemetry": ({"main"}, "task-29.3-converge-shapes#slice-h"),
}
# L2's ratchet (ADR 0006 #census-verbs, Q124): a count may fall, never rise; no module joins
# but the one named below.
# modgen reads `verbs` once, through `modgen._verbs()`: it renders the mod surface from the verb
# registry, so a generator of the verb surface reads the registry by design (bug-572, L503).
L2_RATCHET = {"graphread": 1, "handoff": 1, "modgen": 1, "recall": 1, "search": 3, "telemetry": 2}
ADAPTERS = {"cli", "mcp"}
CAPABILITY = {"verbs"}


def _modname(src: Path, p: Path) -> str:
    rel = p.relative_to(src).with_suffix("")
    parts = [x for x in rel.parts if x != "__init__"]
    return ".".join(parts) or "__init__"


def _imports_of(tree: ast.AST, mod: str, target: str) -> "list[tuple[int, set]]":
    """(line, names taken) for every import of `refmatrix.<target>`, at any depth.

    `import refmatrix.x` and `from refmatrix import x` take the module ('*'); `from
    refmatrix.x import a, b` take a, b. A relative import is resolved against `mod`."""
    out = []
    pkg = ["refmatrix"] + mod.split(".")[:-1]
    full = f"refmatrix.{target}"
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            for a in n.names:
                if a.name == full or a.name.startswith(full + "."):
                    out.append((n.lineno, {"*"}))
        elif isinstance(n, ast.ImportFrom):
            base = n.module or ""
            if n.level:
                up = pkg[:len(pkg) - (n.level - 1)] if n.level > 1 else pkg
                base = ".".join(up + ([n.module] if n.module else []))
            if base == full or base.startswith(full + "."):
                out.append((n.lineno, {a.name for a in n.names}))
            elif base == "refmatrix" and any(a.name == target for a in n.names):
                out.append((n.lineno, {"*"}))
    return out


def _modules(src: Path) -> "list[tuple[str, Path]]":
    return [(_modname(src, p), p) for p in sorted(src.rglob("*.py"))
            if "__pycache__" not in p.parts]


def _owner_resolves(owner: str, plans: Path) -> bool:
    doc, _, anchor = owner.partition("#")
    for p in plans.rglob(f"{doc}.md"):
        if f"{{#{anchor}}}" in p.read_text():
            return True
    return False


def l1_census(src: Path, allowed: dict, plans: Path = PLANS) -> "list[str]":
    """Breaches of L1: nothing outside `refmatrix.cli` imports `refmatrix.cli`."""
    bad, matched = [], set()
    for mod, p in _modules(src):
        if mod == "cli" or mod.startswith("cli."):
            continue
        for line, names in _imports_of(ast.parse(p.read_text()), mod, "cli"):
            top = mod.split(".")[0] if mod.count(".") == 0 else mod
            if top not in allowed:
                bad.append(f"{p.relative_to(src)}:{line}: imports refmatrix.cli "
                           f"(an importer not on the allow list)")
                continue
            extra = names - allowed[top][0]
            if extra:
                bad.append(f"{p.relative_to(src)}:{line}: takes {sorted(extra)} from "
                           f"refmatrix.cli, not listed for {top}")
            matched.add(top)
    for mod, (_names, owner) in allowed.items():
        if mod not in matched:
            bad.append(f"allow-list entry {mod} matches no import in the tree")
        if not _owner_resolves(owner, plans):
            bad.append(f"allow-list entry {mod}: owner {owner} resolves to no spec under "
                       f"workflow/plans/")
    return bad


def l2_census(src: Path, ratchet: dict) -> "list[str]":
    """Breaches of L2's ratchet: an engine module importing `refmatrix.verbs`."""
    bad = []
    for mod, p in _modules(src):
        top = mod.split(".")[0]
        if top in ADAPTERS | CAPABILITY or top.startswith("verbs_"):
            continue
        n = len(_imports_of(ast.parse(p.read_text()), mod, "verbs"))
        limit = ratchet.get(mod, 0)
        if n > limit:
            bad.append(f"{p.relative_to(src)}: {n} imports of refmatrix.verbs, ratchet "
                       f"{limit}" + ("" if mod in ratchet else " (a module joining the list)"))
    return bad


def member_census(pkg: Path) -> "list[str]":
    """Inside the package: a member never binds a core name by import, never imports a
    sibling, and holds no `global` statement (ADR 0006 #late-core-list 1, 2, 6; AC-3)."""
    bad = []
    if not pkg.is_dir():
        return bad
    for p in sorted(pkg.glob("*.py")):
        if p.name in ("__init__.py", "__main__.py"):
            continue
        tree = ast.parse(p.read_text())
        for n in ast.walk(tree):
            if isinstance(n, ast.Global):
                bad.append(f"{p.name}:{n.lineno}: a `global` statement {n.names}")
            elif isinstance(n, ast.ImportFrom):
                base = n.module or ""
                if n.level or base == "refmatrix.cli" or base.startswith("refmatrix.cli."):
                    bad.append(f"{p.name}:{n.lineno}: binds from the package "
                               f"({'.' * n.level}{base} import "
                               f"{', '.join(a.name for a in n.names)})")
                elif base == "refmatrix" and any(a.name == "cli" and a.asname != "_cli"
                                                 for a in n.names):
                    bad.append(f"{p.name}:{n.lineno}: imports the core under another name")
            elif isinstance(n, ast.Import):
                for a in n.names:
                    if a.name.startswith("refmatrix.cli"):
                        bad.append(f"{p.name}:{n.lineno}: import {a.name}")
    return bad


@pytest.mark.repo_guard("code", "process")
def test_l1_nothing_outside_the_cli_imports_it():
    assert l1_census(SRC, L1_ALLOWED) == []


@pytest.mark.repo_guard("code")
def test_l2_the_engine_imports_of_verbs_do_not_rise():
    assert l2_census(SRC, L2_RATCHET) == []


@pytest.mark.repo_guard("code")
def test_a_member_reads_the_core_late_and_holds_no_global():
    assert member_census(SRC / "cli") == []


# ---- the planted cases -------------------------------------------------------------------

def _tree(tmp_path: Path, files: dict) -> Path:
    src = tmp_path / "refmatrix"
    for rel, text in files.items():
        f = src / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text)
    return src


_BASE = {
    "handoff.py": "def a():\n    from refmatrix.cli import _sync_memory_dir\n",
    "telemetry.py": "def b():\n    from refmatrix.cli import main as _main\n",
}


@pytest.mark.repo_guard("process")
@pytest.mark.parametrize("label,files,allowed,want", [
    ("a third importer", {"store.py": "def c():\n    from refmatrix import cli\n"},
     L1_ALLOWED, "store.py:2: imports refmatrix.cli"),
    ("a module-level third importer", {"ui/server.py": "import refmatrix.cli\n"},
     L1_ALLOWED, "ui/server.py:1: imports refmatrix.cli"),
    ("a listed module taking an unlisted name",
     {"handoff.py": "def a():\n    from refmatrix.cli import _sync_memory_dir, _root\n"},
     L1_ALLOWED, "takes ['_root']"),
    ("an entry that matches no import", {"telemetry.py": "x = 1\n"}, L1_ALLOWED,
     "allow-list entry telemetry matches no import"),
    ("an owner that resolves to no spec", {},
     dict(L1_ALLOWED, handoff=(L1_ALLOWED["handoff"][0], "task-nowhere#gone")),
     "owner task-nowhere#gone resolves to no spec"),
])
def test_the_l1_census_names_each_planted_breach(tmp_path, label, files, allowed, want):
    src = _tree(tmp_path, {**_BASE, **files})
    assert any(want in b for b in l1_census(src, allowed)), (label, l1_census(src, allowed))


@pytest.mark.parametrize("label,files,want", [
    ("a count one higher", {"search.py": "from refmatrix import verbs\n" * 4},
     "search.py: 4 imports of refmatrix.verbs, ratchet 3"),
    ("a sixth module", {"store.py": "import refmatrix.verbs\n"}, "a module joining the list"),
    ("an import inside a function",
     {"hub.py": "def f():\n    from refmatrix.verbs import VerbError\n"},
     "hub.py: 1 imports of refmatrix.verbs, ratchet 0"),
])
def test_the_l2_ratchet_names_each_planted_rise(tmp_path, label, files, want):
    src = _tree(tmp_path, files)
    assert any(want in b for b in l2_census(src, L2_RATCHET)), (label, l2_census(src, L2_RATCHET))


def test_the_l2_ratchet_passes_a_lowered_count(tmp_path):
    src = _tree(tmp_path, {"search.py": "from refmatrix import verbs\n"})
    assert l2_census(src, L2_RATCHET) == []


@pytest.mark.parametrize("label,text,want", [
    ("a core name bound by import", "from refmatrix.cli import _root\n", "binds from the package"),
    ("a sibling imported", "from refmatrix.cli.grep_cmds import grep\n", "binds from the package"),
    ("a relative import", "from . import _root\n", "binds from the package"),
    ("a global for a core name", "def f():\n    global _partition_override\n",
     "a `global` statement"),
])
def test_the_member_census_names_each_planted_member(tmp_path, label, text, want):
    pkg = tmp_path / "cli"
    pkg.mkdir()
    (pkg / "__init__.py").write_text("x = 1\n")
    (pkg / "bad_cmds.py").write_text("from refmatrix import cli as _cli\n" + text)
    assert any(want in b for b in member_census(pkg)), (label, member_census(pkg))
