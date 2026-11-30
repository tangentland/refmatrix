"""Task 31.3 R6: one helper builds the GMD lint gate's throwaway checkout.

WHY (ruling L133, ch-bsd 31.3 spec r1 `B2`). Three test helpers built a checkout holding the
gate's scripts by hand: `_gate_root` in `tests/test_bug179_anchor_parity.py` (also imported by
`tests/test_bug230_repo_scope_gate.py`), `_gate_root` in `tests/test_bug216_rev4.py` and `_root`
in `tests/test_bug216_scope_parity.py`. Each had to learn about `scripts/gmd_memdir.py` in T0.1'
(ruling L126, MEH-2), each would have had to learn about 31.3's checker, and about
`tools/gmd/resolve.py` when 31.6 lands: the same edit three times across the same three places.
Now `scripts/lint-gmd.sh` declares its file set in `# gate-file:` lines and
`tests/gmd_gate_tree.py` places exactly that set (spec `#r6-list`, `#r6-imports`, `#ac-9`).

The bypass scan keeps it that way (`#r6-bypass`, `#ac-10`): no test file outside the helper
copies the checkout's real wrapper into a tree, or `copytree`s `scripts/` or `tools/gmd/`. A stub
`lint-gmd.sh` written from a literal is not the gate and is exempt (L295 (5); the two stub
writers are `tests/suite_health_tree.py` and `tests/test_ptest_runner.py`, 29.4a).
"""
from __future__ import annotations

import ast
import re
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
TESTS = REPO / "tests"
HELPER = "gmd_gate_tree.py"


def _gt():
    import tests.gmd_gate_tree as gt
    return gt


def _placed(root: Path) -> set:
    """Every file the tree holds under `scripts/` and `tools/` (the gate's own dirs)."""
    return {p.relative_to(root).as_posix() for d in ("scripts", "tools") if (root / d).is_dir()
            for p in (root / d).rglob("*") if p.is_file() and "__pycache__" not in p.parts}


# ---- AC-9: the helper places what the wrapper declares ---------------------------------------

def test_the_helper_places_exactly_the_declared_files():
    """M13: the helper reads its file set from the wrapper it copies. A source checkout whose
    wrapper declares one more `gate-file` gets that file placed too, and nothing else."""
    gt = _gt()
    declared = gt.gate_files(REPO / gt.WRAPPER)
    made = []
    try:
        plain = gt.build("gtp")
        made.append(plain)
        assert _placed(plain) == set(declared), (sorted(_placed(plain)), declared)
        assert (plain / ".git").is_dir() and (plain / "src").resolve() == (REPO / "src")
        assert not (plain / ".venv-eval").exists()
        wrapper = (REPO / gt.WRAPPER).read_text()
        first = next(l for l in wrapper.splitlines() if l.startswith("# gate-file:"))
        widened = wrapper.replace(first, first + "\n# gate-file: scripts/extra_gate_fixture.py", 1)
        source = gt.build("gts", overrides={gt.WRAPPER: widened})
        made.append(source)
        (source / "scripts" / "extra_gate_fixture.py").write_text("# a declared fixture file\n")
        tree = gt.build("gtt", source=source)
        made.append(tree)
        want = set(declared) | {"scripts/extra_gate_fixture.py"}
        assert set(gt.gate_files(source / gt.WRAPPER)) == want
        assert _placed(tree) == want, (sorted(_placed(tree)), sorted(want))
        assert (tree / gt.WRAPPER).read_text() == widened
    finally:
        for r in made:
            shutil.rmtree(r)


def test_every_file_the_gate_runs_is_declared():
    """M12: every `"$ROOT/…"` script or tool path the wrapper assigns (a path under `scripts/` or
    `tools/`, so `DEVPY`'s interpreter is not one; L295 (5)) is declared, the wrapper declares
    itself, and every declared file exists."""
    gt = _gt()
    text = (REPO / gt.WRAPPER).read_text()
    assigned = set(re.findall(r'^\s*\w+="\$ROOT/((?:scripts|tools)/[^"$]+)"', text, re.M))
    assert len(assigned) >= 4, f"the scan of the wrapper's assignments sees too little: {assigned}"
    declared = gt.gate_files(REPO / gt.WRAPPER)
    assert len(declared) == len(set(declared)), f"a gate-file is declared twice: {declared}"
    assert sorted(assigned - set(declared)) == [], (
        f"the wrapper runs files it does not declare: {sorted(assigned - set(declared))}")
    assert gt.WRAPPER in declared, "the wrapper does not declare itself"
    missing = [d for d in declared if not (REPO / d).is_file()]
    assert missing == [], f"declared gate files that do not exist: {missing}"


def test_every_sibling_import_of_a_declared_file_is_declared():
    """M17 (`#r6-imports`): a declared Python file that imports a module beside it in its own
    directory needs that module declared, or every copied tree fails at a distance (31.6's
    `resolve.py`, imported by `lint.py` and named nowhere in the wrapper)."""
    gt = _gt()
    assert gt.undeclared_sibling_imports(REPO) == []
    copy = gt.build("gti")
    try:
        mod = copy / "scripts" / "gmd_memdir.py"
        mod.write_text("import sibling_fixture  # planted, 31.3 AC-9\n" + mod.read_text())
        (copy / "scripts" / "sibling_fixture.py").write_text("VALUE = 1\n")
        found = gt.undeclared_sibling_imports(copy)
        assert found == ["scripts/gmd_memdir.py imports sibling_fixture "
                         "(scripts/sibling_fixture.py), which is not a declared gate-file"], found
        with pytest.raises(ValueError, match="sibling_fixture"):
            gt.build("gtj", source=copy)
    finally:
        shutil.rmtree(copy)


def test_a_helper_tree_runs_every_step():
    """A helper tree of clean mini-docs passes the shared verdict, and each of the three steps
    printed its summary line (lint, anchor parity, ledger anchors)."""
    from tests.test_gmd_lint_requires_version import assert_gate_ran_clean
    gt = _gt()
    root = gt.build("gtr", venv=True, ledger=True)
    try:
        for rel, doc_id in (("CLAUDE.md", "claude-md"), (".claude/PROJECT_PROFILE.md", "profile"),
                            ("docs/index.md", "docs-index"), ("workflow/index.md", "wf-index"),
                            ("eval/index.md", "eval-index")):
            p = root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(f'---\ngmd: "0.1"\nid: {doc_id}\ntitle: "{doc_id}"\ntags: [t]\n---\n\n'
                         f"# {doc_id} {{#root}}\n\nBody.\n")
        r = subprocess.run(["bash", str(root / "scripts" / "lint-gmd.sh")], capture_output=True,
                           text=True, cwd=root, env=gt.gate_env(), timeout=300)
        assert_gate_ran_clean(r)
        out = r.stdout + r.stderr
        for line in ("gmd lint:", "gmd parity:", "ledger anchors: 1 ledger doc(s)"):
            assert line in out, f"{line!r} missing: a step did not run\n{out}"
    finally:
        shutil.rmtree(root)


# ---- AC-10: no gate tree is built by hand ------------------------------------------------------

_WRAPPER_NAME = re.compile(r"lint-gmd\.sh")
_GATE_DIR = re.compile(r"(^|/)(scripts|tools)(/gmd)?/?$")
_COPY_FROM_ARG0 = {"copy", "copy2", "copyfile", "move", "link", "hardlink_to"}
_LINK = {"symlink_to", "symlink"}
_WRITE = {"write_text", "write_bytes"}
# Methods whose result is still a path to the same file or its dir; any other method's result
# (`read_text()`, `exists()`, …) is not a path, so it carries no taint.
_PATH_METHODS = {"resolve", "absolute", "with_name", "with_suffix", "joinpath", "expanduser",
                 "relative_to"}
_SCOPES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)


def _strings(node: ast.AST) -> list:
    return [n.value for n in ast.walk(node) if isinstance(n, ast.Constant)
            and isinstance(n.value, str)]


def _is_literal(node: ast.AST) -> bool:
    """A string built from literals only (`"..."`, an f-string, `"a" + "b"`): a stub, not a
    copy of the checkout's wrapper."""
    if isinstance(node, ast.Constant):
        return isinstance(node.value, (str, bytes))
    if isinstance(node, ast.JoinedStr):
        return True
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return _is_literal(node.left) and _is_literal(node.right)
    return False


def _names_wrapper(node, tainted: set) -> bool:
    """`node` is a path (or a list of paths) that names the real wrapper: the literal, a name
    bound to one, a `/` or `+` join, a path method of one, or a call that takes one directly
    (`gate_files(src / WRAPPER)`). A call that takes it inside an argv list (`subprocess.run(
    ["bash", …/lint-gmd.sh])`) returns a process, not a path."""
    if node is None:
        return False
    if isinstance(node, ast.Constant):
        return isinstance(node.value, str) and bool(_WRAPPER_NAME.search(node.value))
    if isinstance(node, ast.Name):
        return node.id in tainted
    if isinstance(node, ast.BinOp):
        return _names_wrapper(node.left, tainted) or _names_wrapper(node.right, tainted)
    if isinstance(node, ast.JoinedStr):
        return any(_names_wrapper(v, tainted) for v in node.values)
    if isinstance(node, ast.FormattedValue):
        return _names_wrapper(node.value, tainted)
    if isinstance(node, (ast.Tuple, ast.List, ast.Set)):
        return any(_names_wrapper(e, tainted) for e in node.elts)
    if isinstance(node, (ast.Subscript, ast.Starred)):
        return _names_wrapper(node.value, tainted)
    if isinstance(node, ast.IfExp):
        return _names_wrapper(node.body, tainted) or _names_wrapper(node.orelse, tainted)
    if isinstance(node, (ast.ListComp, ast.SetComp, ast.GeneratorExp)):
        return _names_wrapper(node.elt, tainted)
    if isinstance(node, ast.Call):
        f = node.func
        if (isinstance(f, ast.Attribute) and f.attr in _PATH_METHODS
                and _names_wrapper(f.value, tainted)):
            return True
        direct = [a for a in [*node.args, *(k.value for k in node.keywords)]
                  if not isinstance(a, (ast.List, ast.Tuple, ast.Dict))]
        return any(_names_wrapper(a, tainted) for a in direct)
    return False


def _scope_nodes(scope: ast.AST):
    """The nodes of one scope (a module or a function), without the bodies of the functions
    nested in it; those are yielded once each, as scopes of their own."""
    stack = list(ast.iter_child_nodes(scope))
    while stack:
        n = stack.pop()
        yield n
        if not isinstance(n, _SCOPES):
            stack.extend(ast.iter_child_nodes(n))


def _scan_scope(scope: ast.AST, inherited: set, rel: str, lines: list, hits: list) -> None:
    nodes = list(_scope_nodes(scope))
    binds = []
    for n in nodes:
        if isinstance(n, (ast.Assign, ast.AnnAssign, ast.AugAssign, ast.NamedExpr)):
            tgts = n.targets if isinstance(n, ast.Assign) else [n.target]
            if n.value is not None:
                binds.append(({t.id for g in tgts for t in ast.walk(g)
                               if isinstance(t, ast.Name)}, n.value))
        elif isinstance(n, (ast.For, ast.AsyncFor, ast.comprehension)):
            binds.append(({t.id for t in ast.walk(n.target) if isinstance(t, ast.Name)}, n.iter))
        elif isinstance(n, ast.withitem) and n.optional_vars is not None:
            binds.append(({t.id for t in ast.walk(n.optional_vars) if isinstance(t, ast.Name)},
                          n.context_expr))
    tainted = set(inherited)
    changed = True
    while changed:
        changed = False
        for tgts, value in binds:
            if tgts - tainted and _names_wrapper(value, tainted):
                tainted |= tgts
                changed = True
    for n in nodes:
        if isinstance(n, _SCOPES):
            _scan_scope(n, tainted, rel, lines, hits)
            continue
        if not isinstance(n, ast.Call) or not n.args:
            continue
        f = n.func
        name = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", None)
        arg0 = n.args[0]
        if name == "copytree" or name in _LINK:
            flagged = (_names_wrapper(arg0, tainted)
                       or any(_GATE_DIR.search(s) for s in _strings(arg0)))
        elif name in _COPY_FROM_ARG0:
            flagged = _names_wrapper(arg0, tainted)
        elif name in _WRITE and isinstance(f, ast.Attribute):
            flagged = _names_wrapper(f.value, tainted) and not _is_literal(arg0)
        else:
            flagged = False
        if flagged:
            hits.append(f"{rel}:{n.lineno}: {lines[n.lineno - 1].strip()}")


def _hand_built_gate_trees(tests_root: Path) -> list:
    """`<file>:<line>: <code>` for each call in `tests_root/**/*.py` that copies the checkout's
    real `lint-gmd.sh` into a tree (a copy, a link, or a write of anything but a literal) or
    `copytree`s / links `scripts/` or `tools/gmd/`. A path name bound to the wrapper
    (`LINT_GMD_SH = …`, `for f in (…, "lint-gmd.sh")`, a file list read from it) names it too,
    within its scope, so a copy through a variable is seen."""
    hits: list = []
    for path in sorted(tests_root.rglob("*.py")):
        rel = path.relative_to(tests_root.parent).as_posix()
        src = path.read_text(encoding="utf-8")
        try:
            tree = ast.parse(src)
        except SyntaxError as e:
            hits.append(f"{rel}:{e.lineno}: does not parse, so it cannot be scanned")
            continue
        _scan_scope(tree, set(), rel, src.splitlines(), hits)
    return sorted(hits, key=lambda h: (h.split(":")[0], int(h.split(":")[1])))


@pytest.mark.repo_guard
def test_no_test_builds_a_gate_tree_by_hand(tmp_path):
    """M14, M15, M16: outside `tests/gmd_gate_tree.py` no test copies the real wrapper into a
    tree or `copytree`s the gate's dirs. The scan must see the helper's own copy, or the scan is
    broken. Planted cases: each by-hand shape is named, a literal stub is not."""
    hits = _hand_built_gate_trees(TESTS)
    others = [h for h in hits if not h.startswith(f"tests/{HELPER}:")]
    assert others == [], ("gate trees built by hand; build them with tests/gmd_gate_tree.py:\n"
                          + "\n".join(others))
    assert [h for h in hits if h.startswith(f"tests/{HELPER}:")], (
        f"the bypass scan does not see tests/{HELPER}'s own copy of the gate: it is broken")

    planted = tmp_path / "tests"
    (planted / "sub").mkdir(parents=True)
    (planted / "sub" / "test_x.py").write_text(
        "import shutil\n"
        "def build(REPO, root):\n"
        "    shutil.copy2(REPO / 'scripts' / 'lint-gmd.sh', root / 'scripts' / 'lint-gmd.sh')\n")
    (planted / "test_ct_scripts.py").write_text(
        "import shutil\n"
        "def build(REPO, root):\n"
        "    shutil.copytree(REPO / 'scripts', root / 'scripts')\n")
    (planted / "test_ct_tools.py").write_text(
        "import shutil\n"
        "def build(REPO, root):\n"
        "    shutil.copytree(REPO / 'tools' / 'gmd', root / 'tools' / 'gmd')\n")
    (planted / "test_stub.py").write_text(
        "def build(root):\n"
        "    lint = root / 'scripts' / 'lint-gmd.sh'\n"
        "    lint.write_text('#!/bin/bash\\necho stub gate\\nexit 0\\n')\n")
    named = sorted({h.split(":")[0] for h in _hand_built_gate_trees(planted)})
    assert named == ["tests/sub/test_x.py", "tests/test_ct_scripts.py",
                     "tests/test_ct_tools.py"], named
