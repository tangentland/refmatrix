#!/usr/bin/env python3
"""The repo-wide guards: the tests that read this repository's own tree, marked
`@pytest.mark.repo_guard`, which every lane run carries whatever files it names (bug-417).

Why (bsd-0900 confirm 0900-c-B1, 2026-11-30). A verify set is the task's tests plus the importers
of every changed module, and the guards that read the whole tree (src/, tests/, workflow/, docs/,
the packaged templates) were a hand list of nine names in the `lane-verify` skill. A guard not on
it ran in no verify set: `test_plan7_10_remedy_r4`'s getsource guard was not, so fix-0900-b2's
verify never ran it and master went red at the merge (bug-416). The first sighting,
h1c2-r1-S3 (`test_template_versions`), was fixed by adding one name to the list. Now the guard
carries the marker, the lane scripts add every marked test to every run (`lane-local.sh`,
`lane-mini.sh`), and `tests/test_repo_guards.py` fails a test that reads the tree without it.
bsd-0900's confirm (`#confirm-bug417`): a guard that reads one file by a fixed path (bug-399's
`.claude/rules/bug-registry.md`, the `workflow/bullshit/` ledgers) lists no directory, so the
census also counts a fixed-path read outside the module under test (`scanner_nodes`).

    scripts/repo-guards.py [--all | --explain] <repo> <sha> [pytest args...]

prints the run's kind (`file`, `node-only` or `filtered`, `run_kind`), then `# <why>` (the lane's
log line 2), then, for a file run, one per line, the node id of every guard the run takes that
the args do not already select (a node of a file the args name, or of a directory they name, is
already selected). A node-only run (a red, mutant or seen-failing run naming node ids) and a
filtered run (`-k`, `-m`, `--deselect`, `--ignore`: pytest would drop the guards it was given)
get none: verify evidence comes from an unfiltered file run. Exit 1, naming why, when <sha>
cannot be read or a marked file does not parse; a lane run that cannot list its guards does not
run. The library halves, `marked_labels` / `marked_nodes` and `scanner_reads` /
`scanner_nodes`, read {path: text} and are what the census tests use on the working tree.

Which guards (chg-guards, 2026-12-08). L608 put every guard on every task run and L609 kept
them to the final run, at 14-19 min a run. Each mark now carries labels, `code` and / or
`process` (`@pytest.mark.repo_guard("code", "process")`): what a change must touch to turn the
guard red (`areas`). By default a run takes only the guards the branch's diff
(`git merge-base master <sha>`..<sha>) can turn red (`select`); `--all` takes every guard
(`LANE_GUARDS=all`: the nightly, the release); no merge base with master, and no change
against it (a run of master itself, the lead's after a merge), take every guard too. `--explain` adds, under each node, the changed path that added it.
`tests/test_repo_guards.py` fails a label that does not cover what the census sees the guard
read or run (`label_gaps`).
"""
from __future__ import annotations

import ast
import re
import subprocess
import sys

MARK = "repo_guard"
# Path / Traversable methods and functions that list a directory.
WALK_ATTRS = frozenset({"glob", "rglob", "iterdir", "walk"})
WALK_FUNCS = frozenset({("os", "walk"), ("os", "listdir"), ("os", "scandir"),
                        ("glob", "glob"), ("glob", "iglob")})
# Calls that read one file: `p.read_text()`, `p.read_bytes()`, `p.open()`, `open(p)` (so
# `json.load(open(p))`), `io.open(p)`.
READ_ATTRS = frozenset({"read_text", "read_bytes", "open"})
OPEN_MODS = frozenset({"io", "os", "gzip", "bz2", "lzma", "codecs", "tarfile"})
# The module under test: a read under `src/` is the code or packaged data its tests exercise
# (the verify set's importer rule selects them), and so is a read of code outside tests/ (a
# script, the linter, `bin/`), which the task that changes it names. A read of a doc, a ledger,
# a rule, config or a test file reads repo state, which no importer rule selects.
UNDER_TEST = ("src",)
CODE_SUFFIXES = (".py", ".sh")
CODE_DIRS = ("bin",)
# What a run writes (gitignored logs), not state a branch edits.
RUN_DIRS = (("workflow", "review-output"),)
# pytest options that narrow a run's selection: the guards a lane appends would be dropped.
FILTER_OPTS = ("-k", "-m", "--deselect", "--ignore", "--ignore-glob")
# The repo's own tree, as a relative path a test names (pytest runs from the repo root).
TREE_DIRS = ("src", "tests", "workflow", "docs", "scripts", "eval", ".claude")
# Test data, not the tree a guard guards: a walk of these reads fixed inputs.
DATA_DIRS = ("fixtures",)
NODE_RE = re.compile(r"^[A-Za-z0-9_./-]+\.py(::[A-Za-z0-9_]+)*$")
# The two labels of a `repo_guard` mark: what a guard reads (`areas`). A run adds a guard
# when the branch's diff changes a path in a labelled area (`select`).
LABELS = ("code", "process")
CODE, PROCESS = frozenset({"code"}), frozenset({"process"})
BOTH = CODE | PROCESS
CODE_TOP = ("src", "tests", "scripts", "bin", "eval", "tools", "mod", ".claude-plugin")
CODE_FILES = ("pyproject.toml",)
PROCESS_TOP = ("workflow", ".claude", "docs", ".gmd")
TEMPLATES = "src/refmatrix/templates"


def _is_mark(dec: ast.expr) -> bool:
    """`@pytest.mark.repo_guard` or `@pytest.mark.repo_guard(...)`."""
    if isinstance(dec, ast.Call):
        dec = dec.func
    return (isinstance(dec, ast.Attribute) and dec.attr == MARK
            and isinstance(dec.value, ast.Attribute) and dec.value.attr == "mark")


def _mark_labels(dec: ast.expr) -> "tuple[str, ...]":
    """The labels a `repo_guard` mark carries: its string arguments, in order
    (`@pytest.mark.repo_guard("code", "process")` -> ("code", "process")); () for a bare mark
    and for an argument that is not a string constant (the census then names it)."""
    if not isinstance(dec, ast.Call):
        return ()
    return tuple(a.value if isinstance(a, ast.Constant) and isinstance(a.value, str) else "?"
                 for a in dec.args)


def _tests(tree: ast.Module):
    """(node suffix, def) of every test function: `test_*` at module level and in a `Test*`
    class."""
    for n in tree.body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test"):
            yield n.name, n
        elif isinstance(n, ast.ClassDef) and n.name.startswith("Test"):
            for m in n.body:
                if (isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))
                        and m.name.startswith("test")):
                    yield f"{n.name}::{m.name}", m


def _file_mark(tree: ast.Module) -> "ast.expr | None":
    """The `repo_guard` mark in `pytestmark = ...` (or a list or tuple holding it) at module
    level: every test of the file is a guard."""
    for n in tree.body:
        if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "pytestmark"
                                             for t in n.targets):
            vals = n.value.elts if isinstance(n.value, (ast.List, ast.Tuple)) else [n.value]
            for v in vals:
                if _is_mark(v):
                    return v
    return None


def marked_labels(files: "dict[str, str]") -> "dict[str, tuple[str, ...]]":
    """{node id: its labels} of every test marked `repo_guard` in {path: text}; a file whose
    `pytestmark` holds the mark is one node, the file."""
    out: "dict[str, tuple[str, ...]]" = {}
    for rel, text in files.items():
        if not rel.endswith(".py"):
            continue
        tree = ast.parse(text, filename=rel)
        fm = _file_mark(tree)
        if fm is not None:
            out[rel] = _mark_labels(fm)
            continue
        for name, fn in _tests(tree):
            for d in fn.decorator_list:
                if _is_mark(d):
                    out[f"{rel}::{name}"] = _mark_labels(d)
    return out


def marked_nodes(files: "dict[str, str]") -> "set[str]":
    """Node ids of every test marked `repo_guard` in {path: text}."""
    return set(marked_labels(files))


def areas(spec: "tuple[str, str]") -> "frozenset[str]":
    """The labels whose area holds a read or a changed path, given as a `_spec` (prefix,
    suffix); a changed file is (its path, ""). `code`: src/, tests/, scripts/, bin/, eval/,
    tools/, mod/, .claude-plugin/, pyproject.toml. `process`: workflow/, .claude/
    (PROJECT_PROFILE among it), docs/, .gmd/, a top-level `.md` (CLAUDE.md), and the packaged
    template texts under src/refmatrix/templates/ (its `.py` files are code). A walk of src/ or
    of the whole tree holds both, unless its pattern keeps to `.py` (code) or `.md` (process);
    a path in neither area (.gitignore) or one the census cannot read is in both."""
    prefix, suffix = spec
    py = (suffix or prefix).endswith(".py")
    if prefix == TEMPLATES or prefix.startswith(TEMPLATES + "/"):
        return CODE if py else PROCESS
    if prefix in ("", "src", "src/refmatrix"):
        return CODE if py else PROCESS if suffix.endswith(".md") else BOTH
    top = prefix.split("/", 1)[0]
    if top in CODE_TOP or prefix in CODE_FILES:
        return CODE
    if top in PROCESS_TOP or ("/" not in prefix and prefix.endswith(".md")):
        return PROCESS
    return BOTH


def changed_areas(path: str) -> "frozenset[str]":
    """The areas a changed file counts for when a run picks its guards: `areas`, and code too
    for any path under src/. bug-722 (2026-12-08): a template text under src/refmatrix/templates/
    is process by `areas`, which is right for a guard that reads it, but the code that renders it
    reads it too, and the census never counts a read under src/ (the module under test). As
    `areas` alone, a template-only diff added no guard that renders the templates
    (`test_repo_hooks_in_sync.py::test_bug170_*`)."""
    a = areas((path, ""))
    return a | CODE if path.startswith("src/") else a


def label_gaps(files: "dict[str, str]", reads: "dict | None" = None) -> "dict[str, str]":
    """{node id: why} of every marked guard whose labels are wrong: none, one not in
    `LABELS`, or a label set that does not cover the area of a read the census sees
    (`scanner_reads`; a file's mark covers each of its tests). The census test's label
    question: a guard is added to a run by its labels, so a missing label drops it. `reads` is
    `scanner_reads(files)` when the caller has it."""
    labelled = marked_labels(files)
    out: "dict[str, str]" = {}
    for node, labels in labelled.items():
        if not labels:
            out[node] = f"no label: repo_guard({', '.join(map(repr, LABELS))}), one or both"
        elif set(labels) - set(LABELS):
            out[node] = f"labels {labels}: each must be one of {LABELS}"
    for node, w in exercisers(files).items():
        owner = node if node in labelled else node.split("::", 1)[0]
        if owner in labelled and owner not in out and "code" not in labelled[owner]:
            out[owner] = (f"runs repo code ({node.split('::', 1)[-1]} {w}), so a code change "
                          f"can turn it red, but is labelled {labelled[owner]}")
    for node, seen in (scanner_reads(files) if reads is None else reads).items():
        owner = node if node in labelled else node.split("::", 1)[0]
        if owner not in labelled or owner in out:
            continue
        for spec, where in seen.items():
            missing = areas(spec) - set(labelled[owner])
            if missing:
                out[owner] = (f"reads {_show(spec)} ({where}), a {'/'.join(sorted(missing))} "
                              f"path, but is labelled {labelled[owner]}")
                break
    return out


_BUILTIN_FIXTURES = frozenset({"tmp_path", "tmp_path_factory", "monkeypatch", "capsys",
                                "capfd", "caplog", "request", "recwarn", "tmpdir", "self"})
# What a guard runs that a code change can turn red: this package, a tests/ support module, a
# subprocess (a script, the linter, the CLI), a module loaded by path (`importlib`).
_CODE_MODS = ("refmatrix", "tests", "subprocess", "importlib", "runpy")


def _code_names(tree: ast.Module) -> "set[str]":
    """Module-level names bound by an import of `_CODE_MODS`."""
    out = set()
    for n in tree.body:
        if isinstance(n, ast.Import):
            out |= {(a.asname or a.name).split(".")[0] for a in n.names
                    if a.name.split(".")[0] in _CODE_MODS}
        elif isinstance(n, ast.ImportFrom) and (n.module or "").split(".")[0] in _CODE_MODS:
            out |= {a.asname or a.name for a in n.names}
    return out


def _param_args(fn) -> "set[str]":
    """The argnames of `fn`'s `parametrize` marks: values, not fixtures."""
    out = set()
    for d in fn.decorator_list:
        if isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute) \
                and d.func.attr == "parametrize" and d.args \
                and isinstance(d.args[0], ast.Constant) and isinstance(d.args[0].value, str):
            out |= {x.strip() for x in d.args[0].value.split(",")}
    return out


def exercisers(files: "dict[str, str]") -> "dict[str, str]":
    """{node id: why} of every test that runs repo code, so a code change can turn it red
    whatever it reads: it uses a name imported from `_CODE_MODS` (at module level or in its
    body), or takes a fixture (any argument but pytest's own and its `parametrize` values),
    in its body or in a module function it calls. A guard here needs the `code` label."""
    out: "dict[str, str]" = {}
    for rel, text in files.items():
        if not rel.endswith(".py") or module_key(rel) is None:
            continue
        tree = ast.parse(text, filename=rel)
        code = _code_names(tree)
        funcs = {n.name: n for n in tree.body
                 if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
        memo: "dict[str, str | None]" = {}

        def why(fn, seen: frozenset) -> "str | None":
            if fn.name in memo:
                return memo[fn.name]
            r = None
            for n in ast.walk(fn):
                if isinstance(n, (ast.Import, ast.ImportFrom)):
                    mod = (n.module or "") if isinstance(n, ast.ImportFrom) else n.names[0].name
                    if mod.split(".")[0] in _CODE_MODS:
                        r = f"imports {mod} (line {n.lineno})"
                elif isinstance(n, ast.Name) and n.id in code:
                    r = f"uses {n.id} (line {n.lineno})"
                elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name) \
                        and n.func.id in funcs and n.func.id not in seen and n.func.id != fn.name:
                    r = why(funcs[n.func.id], seen | {fn.name})
                if r:
                    break
            memo[fn.name] = r
            return r

        for suffix, fn in _tests(tree):
            fixtures = set(_params(fn)) - _BUILTIN_FIXTURES - _param_args(fn)
            w = (f"takes the fixture {sorted(fixtures)[0]}" if fixtures
                 else why(fn, frozenset()))
            if w:
                out[f"{rel}::{suffix}"] = w
    return out


def _show(spec: "tuple[str, str]") -> str:
    prefix, suffix = spec
    return (prefix or ".") + (f"/**{suffix}" if suffix and not suffix.startswith("/")
                              else f"/**{suffix}" if suffix else "")


def unmarked_scanners(files: "dict[str, str]", reads: "dict | None" = None) -> "dict[str, str]":
    """{node id: where it lists the tree} of every scanner (`scanner_nodes`) that carries no
    `repo_guard` mark, on itself or on its file. The census test's first question; `reads` is
    `scanner_reads(files)` when the caller has it."""
    marked = marked_nodes(files)
    reads = scanner_reads(files) if reads is None else reads
    return {node: next(iter(r.values())) for node, r in reads.items()
            if node not in marked and node.split("::", 1)[0] not in marked}


class _Module:
    """One tests/ module: its imports of other tests/ modules, its function defs and its
    repo-rooted module-level names."""

    def __init__(self, rel: str, tree: ast.Module):
        self.rel, self.tree = rel, tree
        self.aliases: "dict[str, str]" = {}       # local name -> module key (a module bound)
        self.imported: "dict[str, tuple[str, str]]" = {}  # local name -> (module key, name)
        self._raw = [n for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom))]
        self.funcs = {n.name: n for n in tree.body
                      if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
        self.rooted: "set[str]" = set()
        top = [s for s in tree.body
               if not isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))]
        self.defs = {t.id: v for t, v in _pairs(top) if isinstance(t, ast.Name)}

    def resolve(self, keys: "set[str]") -> None:
        """Bind each `tests` import to a module key (`a.b` for tests/a/b.py) or a name in one."""
        for n in self._raw:
            if isinstance(n, ast.Import):
                for a in n.names:
                    if a.name.startswith("tests.") and a.asname:
                        self.aliases[a.asname] = a.name[len("tests."):]
            elif n.module == "tests" or (n.module or "").startswith("tests."):
                pkg = n.module[len("tests."):] if n.module != "tests" else ""
                for a in n.names:
                    key = f"{pkg}.{a.name}" if pkg else a.name
                    if key in keys:
                        self.aliases[a.asname or a.name] = key
                    elif pkg in keys:
                        self.imported[a.asname or a.name] = (pkg, a.name)


def module_key(rel: str) -> "str | None":
    """`tests/a/b.py` -> `a.b`; None for a file under a fixtures or sandbox dir."""
    parts = rel[:-3].split("/")
    if parts[0] != "tests" or any(x in ("fixtures", "sandbox_site", "__pycache__")
                                  for x in parts):
        return None
    return ".".join(parts[1:])


_PATH_CTORS = frozenset({"Path", "PurePath", "PosixPath", "str", "fspath", "abspath",
                         "realpath", "dirname", "join"})


def _base(expr: ast.AST) -> ast.AST:
    """The root operand of a path expression: `REPO / "src" / x` -> `REPO`;
    `Path(__file__).resolve().parents[1]` -> `__file__`; `mod.TESTS.glob` -> `mod.TESTS`."""
    while True:
        if isinstance(expr, ast.BinOp) and isinstance(expr.op, ast.Div):
            expr = expr.left
        elif isinstance(expr, ast.Subscript):
            expr = expr.value
        elif isinstance(expr, ast.Attribute) and not isinstance(expr.value, ast.Name):
            expr = expr.value
        elif isinstance(expr, ast.Call):
            f = expr.func
            name = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", None)
            if name == "files":
                return expr
            if name in _PATH_CTORS and expr.args:
                expr = expr.args[0]
            elif isinstance(f, ast.Attribute) and not isinstance(f.value, ast.Name):
                expr = f.value                    # a method on a path: x.resolve(), x.parent
            elif isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) \
                    and f.value.id not in ("os", "shutil", "glob", "subprocess"):
                expr = f.value
            else:
                return expr
        else:
            return expr


def _const_tree_path(s: str) -> bool:
    return any(s == d or s.startswith(d + "/") for d in TREE_DIRS)


def _taint(expr: ast.AST, names: "set[str]", mods, mod) -> bool:
    """Whether `expr`'s root operand is one of `names` (a rooted or a parameter-derived set)."""
    b = _base(expr)
    return isinstance(b, ast.Name) and b.id in names


def _rooted(expr: ast.AST, names: "set[str]", mods: "dict[str, _Module]", mod: _Module) -> bool:
    """Whether the path `expr` lies in the repo's own tree, read from its root operand; a path
    through a `fixtures` dir is test data, never the tree."""
    for n in ast.walk(expr):
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value in DATA_DIRS:
            return False
    b = _base(expr)
    if isinstance(b, ast.Name):
        if b.id in names or b.id == "__file__":
            return True
        if b.id in mod.imported:
            stem, name = mod.imported[b.id]
            return stem in mods and name in mods[stem].rooted
        return False
    if isinstance(b, ast.Attribute) and isinstance(b.value, ast.Name) \
            and b.value.id in mod.aliases:
        stem = mod.aliases[b.value.id]
        return stem in mods and b.attr in mods[stem].rooted
    if isinstance(b, ast.Constant) and isinstance(b.value, str):
        return _const_tree_path(b.value)
    if isinstance(b, ast.Call) and isinstance(b.func, ast.Attribute) and b.func.attr == "files" \
            and isinstance(b.func.value, ast.Name) and b.func.value.id == "resources":
        return True                           # importlib.resources: this repo's package
    if isinstance(b, ast.Call) and getattr(b.func, "id", "") == "files":
        return any(isinstance(a, ast.Constant) and isinstance(a.value, str)
                   and a.value.startswith("refmatrix") for a in b.args)
    return False


def _pairs(stmts) -> list:
    pairs = []
    for s in stmts:
        for n in ast.walk(s):
            if isinstance(n, ast.Assign):
                pairs += [(t, n.value) for t in n.targets]
            elif isinstance(n, ast.AnnAssign) and n.value is not None:
                pairs.append((n.target, n.value))
            elif isinstance(n, ast.withitem) and n.optional_vars is not None:
                pairs.append((n.optional_vars, n.context_expr))
    return pairs


def _closure(pairs, seed: "set[str]", test) -> "set[str]":
    names = set(seed)
    changed = True
    while changed:
        changed = False
        for t, v in pairs:
            tn = {x.id for x in ast.walk(t) if isinstance(x, ast.Name)}
            if tn - names and test(v, names):
                names |= tn
                changed = True
    return names


def _copy_walk(fn: ast.AST, call: ast.Call) -> bool:
    """A walk whose loop copies each item somewhere (a sandbox being built from the tree)."""
    for n in ast.walk(fn):
        if isinstance(n, ast.For) and any(c is call for c in ast.walk(n.iter)):
            for c in ast.walk(n):
                if isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute) \
                        and c.func.attr in ("copy", "copy2", "copytree", "copyfile"):
                    return True
    return False


def _pattern(call: ast.Call) -> "str | None":
    """A `glob` / `rglob` call's constant pattern (`rglob("*.md")` -> `*.md`), else None."""
    f = call.func
    if isinstance(f, ast.Attribute) and f.attr in ("glob", "rglob") and call.args \
            and isinstance(call.args[0], ast.Constant) and isinstance(call.args[0].value, str) \
            and not (isinstance(f.value, ast.Name) and f.value.id == "glob"):
        return ("**/" if f.attr == "rglob" else "") + call.args[0].value
    return None


def _walks(fn: ast.AST):
    """(call, receiver expression) of every directory listing in `fn`."""
    for n in ast.walk(fn):
        if not isinstance(n, ast.Call):
            continue
        f = n.func
        if isinstance(f, ast.Attribute) and f.attr in WALK_ATTRS:
            if isinstance(f.value, ast.Name) and f.value.id in ("os", "glob", "ast"):
                if (f.value.id, f.attr) in WALK_FUNCS and n.args:
                    yield n, n.args[0]
            else:
                yield n, f.value
        elif isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) \
                and (f.value.id, f.attr) in WALK_FUNCS and n.args:
            yield n, n.args[0]


def _parsed(fn: ast.AST) -> "set[int]":
    """ids of the calls in `fn` whose text goes straight to `ast.parse` / `compile`."""
    out = set()
    for n in ast.walk(fn):
        if isinstance(n, ast.Call) and n.args and (
                (isinstance(n.func, ast.Attribute) and n.func.attr == "parse"
                 and isinstance(n.func.value, ast.Name) and n.func.value.id == "ast")
                or (isinstance(n.func, ast.Name) and n.func.id == "compile")):
            out.add(id(n.args[0]))
    return out


def _reads(fn: ast.AST):
    """(call, path expression, kind) of every one-file read in `fn` (`READ_ATTRS`, `open`):
    kind `code` when its text is parsed as Python, else `read`."""
    parsed = _parsed(fn)
    for n in ast.walk(fn):
        if not isinstance(n, ast.Call):
            continue
        f = n.func
        kind = "code" if id(n) in parsed else "read"
        if isinstance(f, ast.Name) and f.id == "open" and n.args:
            yield n, n.args[0], kind
        elif isinstance(f, ast.Attribute) and f.attr in READ_ATTRS:
            if isinstance(f.value, ast.Name) and f.value.id in OPEN_MODS:
                if f.attr == "open" and n.args:
                    yield n, n.args[0], kind
            else:
                yield n, f.value, kind


def _segs(expr: ast.AST, local: dict, mods: "dict[str, _Module]", mod: _Module,
          seen: frozenset) -> list:
    """The path's segments from the repo root, in order: a string part, or None for a part the
    census cannot read (`REPO / rel` -> [None, ...]); `__file__` is the module's own path, and
    `.parent` / `.parents[k]` / `dirname` drop parts, so `Path(__file__).parents[1]` is [] (the
    root). A name resolves through its assignment (the function's, its module's, an imported
    module's)."""
    if isinstance(expr, ast.Constant) and isinstance(expr.value, str):
        return [s for s in expr.value.split("/") if s not in ("", ".")]
    if isinstance(expr, ast.BinOp) and isinstance(expr.op, ast.Div):
        return (_segs(expr.left, local, mods, mod, seen)
                + _segs(expr.right, local, mods, mod, seen))
    if isinstance(expr, ast.Subscript):
        v, i = expr.value, expr.slice
        if isinstance(v, ast.Attribute) and v.attr == "parents" and isinstance(i, ast.Constant) \
                and isinstance(i.value, int):
            return _segs(v.value, local, mods, mod, seen)[:-(i.value + 1)]
        return _segs(v, local, mods, mod, seen)
    if isinstance(expr, ast.Name):
        if expr.id == "__file__":
            return mod.rel.split("/")
        key = (mod.rel, expr.id, bool(local))
        if key in seen:
            return [None]
        seen = seen | {key}
        if expr.id in local:
            return _segs(local[expr.id], local, mods, mod, seen)
        if expr.id in mod.defs:
            return _segs(mod.defs[expr.id], {}, mods, mod, seen)
        if expr.id in mod.imported:
            stem, name = mod.imported[expr.id]
            if stem in mods and name in mods[stem].defs:
                return _segs(mods[stem].defs[name], {}, mods, mods[stem], seen)
        return [None]
    if isinstance(expr, ast.Attribute):
        if isinstance(expr.value, ast.Name) and expr.value.id in mod.aliases:
            stem = mod.aliases[expr.value.id]
            if stem in mods and expr.attr in mods[stem].defs:
                return _segs(mods[stem].defs[expr.attr], {}, mods, mods[stem], seen)
            return [None]
        if expr.attr == "parent":
            return _segs(expr.value, local, mods, mod, seen)[:-1]
        return _segs(expr.value, local, mods, mod, seen)
    if isinstance(expr, ast.Call):
        f = expr.func
        name = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", None)
        if name == "files":
            return list(UNDER_TEST)               # importlib.resources: the package's data
        if name in _PATH_CTORS:
            out: list = []
            for a in expr.args:
                out += _segs(a, local, mods, mod, seen)
            return out[:-1] if name == "dirname" else out
        if isinstance(f, ast.Attribute):          # a method on a path: resolve(), joinpath()
            out = _segs(f.value, local, mods, mod, seen)
            if name in ("with_name", "with_suffix", "with_stem"):
                return out + [None]
            for a in expr.args:
                out += _segs(a, local, mods, mod, seen)
            return out
    return [None]


def _reads_state(expr: ast.AST, local: dict, mods: "dict[str, _Module]", mod: _Module) -> bool:
    """Whether a rooted read of `expr` reads repo state. Not: a file under `src/` or code
    outside tests/ (the module under test, `UNDER_TEST`, `CODE_SUFFIXES`, `CODE_DIRS`), the
    test's own file, a run's own output (`RUN_DIRS`). A path part the census cannot read
    counts: the read is judged as the repo state it may be."""
    segs = _segs(expr, local, mods, mod, frozenset())
    if not segs or segs == mod.rel.split("/") or segs[0] in UNDER_TEST:
        return False
    if any(tuple(segs[:len(d)]) == d for d in RUN_DIRS):
        return False
    last = segs[-1]
    if segs[0] != "tests" and (segs[0] in CODE_DIRS
                               or (last is not None and last.endswith(CODE_SUFFIXES))):
        return False
    return True


def _local_defs(fn) -> dict:
    """{name: value} of `fn`'s parameters' defaults, then its assignments (the last wins)."""
    out = {}
    for p in _params(fn):
        d = _default_of(fn, p)
        if d is not None:
            out[p] = d
    for t, v in _pairs([fn]):
        if isinstance(t, ast.Name):
            out[t.id] = v
    return out


def _params(fn) -> "list[str]":
    a = fn.args
    return [p.arg for p in a.posonlyargs + a.args + a.kwonlyargs]


def _default_of(fn, pname: str):
    a = fn.args
    pos = a.posonlyargs + a.args
    if a.defaults:
        for p, d in zip(pos[len(pos) - len(a.defaults):], a.defaults):
            if p.arg == pname:
                return d
    for p, d in zip(a.kwonlyargs, a.kw_defaults):
        if p.arg == pname:
            return d
    return None


def _callee(call: ast.Call, stem: str, m: _Module):
    f = call.func
    if isinstance(f, ast.Name):
        return (stem, f.id) if f.id in m.funcs else m.imported.get(f.id)
    if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id in m.aliases:
        return (m.aliases[f.value.id], f.attr)
    if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Call) \
            and isinstance(f.value.func, ast.Name) and f.value.func.id in m.funcs:
        # `_census().run_census(...)`: a local function that imports and returns a module
        for r in ast.walk(m.funcs[f.value.func.id]):
            if isinstance(r, ast.Return) and isinstance(r.value, ast.Name) \
                    and r.value.id in m.aliases:
                return (m.aliases[r.value.id], f.attr)
    return None


def _arg_for(call: ast.Call, fn, pname: str):
    """The argument expression `call` passes for `fn`'s parameter `pname`, or None if omitted."""
    for k in call.keywords:
        if k.arg == pname:
            return k.value
    pos = [p.arg for p in fn.args.posonlyargs + fn.args.args]
    if pname in pos:
        i = pos.index(pname)
        if i < len(call.args) and not isinstance(call.args[i], ast.Starred):
            return call.args[i]
    return None


def _summaries(mods: "dict[str, _Module]"):
    """{(stem, function): ({read: where} it reads whatever its args, {param: (where, kind,
    pattern)})}, to a fixpoint over the calls between functions (a function that hands a rooted
    path, or its own parameter, to a function that lists or reads that parameter lists or reads
    it too). A read is `_spec`'s (prefix, suffix) of the path, so the label census can ask which
    area each read lies in (`areas`)."""
    unc: "dict[tuple, dict]" = {}
    pw: "dict[tuple, dict[str, tuple]]" = {}
    changed = True
    while changed:
        changed = False
        for stem, m in mods.items():
            for name, fn in list(m.funcs.items()) + [(f"<test>{s}", f) for s, f in _tests(m.tree)]:
                key = (stem, name)
                u, p = _analyse(fn, stem, m, mods, unc, pw)
                have = unc.setdefault(key, {})
                for spec, where in u.items():
                    if spec not in have:
                        have[spec] = where
                        changed = True
                for k, v in p.items():
                    if k not in pw.setdefault(key, {}):
                        pw[key][k] = v
                        changed = True
    return unc, pw


def _counts(arg, kind: str, local: dict, mods, m) -> bool:
    """A rooted path that lands in a walk counts; in a read, only a read of repo state
    (`_reads_state`); in a read parsed as Python (kind `code`: the module under test whatever
    its path), only a read of a test file, a census of the suite."""
    if kind == "walk":
        return True
    if not _reads_state(arg, local, mods, m):
        return False
    return kind == "read" or _segs(arg, local, mods, m, frozenset())[0] == "tests"


def _spec(segs: list, pattern: "str | None" = None) -> "tuple[str, str]":
    """A read as (prefix, suffix): the path's known leading parts, and the literal tail of the
    walk's pattern or of a part after an unknown one (`docs/**/*.md` -> ("docs", ".md");
    `REPO / "workflow" / name` -> ("workflow", ""); `rglob("SKILL.md")` -> (dir, "/SKILL.md")).
    ("", "") is the whole tree: a path the census cannot read is judged as any path."""
    parts = list(segs) + (pattern.split("/") if pattern else [])
    prefix: "list[str]" = []
    for x in parts:
        if x is None or any(c in x for c in "*?[") or x == "..":
            break
        prefix.append(x)
    rest = parts[len(prefix):]
    suffix = ""
    last = rest[-1] if rest else None
    if last is not None:
        if any(c in last for c in "*?["):
            suffix = re.split(r"[*?\]]", last)[-1]
        elif last != "..":
            suffix = "/" + last
    return "/".join(prefix), suffix


def _record(u: dict, expr, local, mods, m, where: str, pattern: "str | None" = None) -> None:
    u.setdefault(_spec(_segs(expr, local, mods, m, frozenset()), pattern), where)


def _analyse(fn, stem, m, mods, unc, pw):
    pairs = _pairs([fn])
    local = _local_defs(fn)
    rooted_test = lambda v, names: _rooted(v, names, mods, m)      # noqa: E731
    seed = set(m.rooted)
    for p in _params(fn):
        d = _default_of(fn, p)
        if d is not None and _rooted(d, m.rooted, mods, m):
            seed.add(p)
    rooted = _closure(pairs, seed, rooted_test)
    taints = {p: _closure(pairs, {p}, lambda v, names: _taint(v, names, mods, m))
              for p in _params(fn) if p not in rooted}
    u: "dict[tuple, str]" = {}
    pwalk: "dict[str, tuple]" = {}
    touches = [(c, r, "walk") for c, r in _walks(fn) if not _copy_walk(fn, c)]
    touches += list(_reads(fn))
    for call, recv, kind in touches:
        where = f"{m.rel}:{call.lineno}"
        pattern = _pattern(call) if kind == "walk" else None
        if _rooted(recv, rooted, mods, m) and _counts(recv, kind, local, mods, m):
            _record(u, recv, local, mods, m, where, pattern)
        for p, names in taints.items():
            if _taint(recv, names, mods, m):
                pwalk.setdefault(p, (where, kind, pattern))
    nested = {d.name: d for d in ast.walk(fn)
              if isinstance(d, (ast.FunctionDef, ast.AsyncFunctionDef)) and d is not fn}
    nested_pw = {name: _analyse(d, stem, m, mods, unc, pw)[1] for name, d in nested.items()}
    for n in ast.walk(fn):
        if not isinstance(n, ast.Call):
            continue
        if isinstance(n.func, ast.Name) and n.func.id in nested:
            for q, (where, kind, pattern) in nested_pw[n.func.id].items():
                arg = _arg_for(n, nested[n.func.id], q)
                if arg is not None and _rooted(arg, rooted, mods, m):
                    if _counts(arg, kind, local, mods, m):
                        _record(u, arg, local, mods, m, where, pattern)
                elif arg is not None:
                    for p, names in taints.items():
                        if _taint(arg, names, mods, m):
                            pwalk.setdefault(p, (where, kind, pattern))
            continue
        key = _callee(n, stem, m)
        if not key:
            continue
        for spec, where in unc.get(key, {}).items():
            u.setdefault(spec, where)
        cfn = mods[key[0]].funcs.get(key[1]) if key[0] in mods else None
        for q, (where, kind, pattern) in pw.get(key, {}).items():
            if cfn is None:
                continue
            arg = _arg_for(n, cfn, q)
            if arg is None:
                d, cm = _default_of(cfn, q), mods[key[0]]
                if d is not None and _rooted(d, cm.rooted, mods, cm) \
                        and _counts(d, kind, {}, mods, cm):
                    _record(u, d, {}, mods, cm, where, pattern)
            elif _rooted(arg, rooted, mods, m):
                if _counts(arg, kind, local, mods, m):
                    _record(u, arg, local, mods, m, where, pattern)
            else:
                for p, names in taints.items():
                    if _taint(arg, names, mods, m):
                        pwalk.setdefault(p, (where, kind, pattern))
    return u, pwalk


def scanner_reads(files: "dict[str, str]") -> "dict[str, dict[tuple, str]]":
    """{node id: {read: where}} of every test that reads the repo's own tree: it lists
    a directory (`glob`, `rglob`, `iterdir`, `walk`, `os.listdir` / `os.scandir` /
    `glob.glob`), or reads one file (`read_text`, `read_bytes`, `open`), whose path's root
    operand is the repo (`__file__`, a module name assigned from it, a relative `src/`,
    `tests/`, `workflow/`, `docs/`, `scripts/`, `eval/`, `.claude/` path, or the `refmatrix`
    package's resources), in its own body or through a function it calls (in its module or a
    tests/ module it imports), the path handed down as an argument or a default. A path through
    a `fixtures` dir is test data, and a walk whose loop copies each item builds a sandbox;
    neither judges the tree. A one-file read counts only outside the module under test
    (`_reads_state`): a read under `src/` (code, or packaged data through the package's
    resources) is what its tests exercise and import, and a test reading its own file reads
    nothing a branch can change apart from it; a path part the census cannot resolve counts.
    Each read is a `_spec` (prefix, suffix), the census's view of the path.
    Not seen (bug-432): a walk or read at module level, in a fixture, in a class's setup, or
    a `git ls-files` listing whose files are not read one by one."""
    mods: "dict[str, _Module]" = {}
    for rel, text in sorted(files.items()):
        key = module_key(rel) if rel.endswith(".py") else None
        if key:
            mods[key] = _Module(rel, ast.parse(text, filename=rel))
    for m in mods.values():
        m.resolve(set(mods))
    changed = True
    while changed:                      # module-level rooted names, across imports
        changed = False
        for m in mods.values():
            top = [s for s in m.tree.body
                   if not isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))]
            new = _closure(_pairs(top), m.rooted, lambda v, names, m=m: _rooted(v, names, mods, m))
            if new != m.rooted:
                m.rooted, changed = new, True
    unc, _pw = _summaries(mods)
    out: "dict[str, dict[tuple, str]]" = {}
    for stem, m in mods.items():
        for suffix, _fn in _tests(m.tree):
            reads = unc.get((stem, f"<test>{suffix}"))
            if reads:
                out[f"{m.rel}::{suffix}"] = reads
    return out


def scanner_nodes(files: "dict[str, str]") -> "dict[str, str]":
    """{node id: where it first reads the tree} of every test `scanner_reads` sees."""
    return {node: next(iter(reads.values())) for node, reads in scanner_reads(files).items()}


def _matches(spec: "tuple[str, str]", path: str) -> bool:
    """Whether a read (`_spec`) takes in the changed file `path`."""
    prefix, suffix = spec
    if prefix and path != prefix and not path.startswith(prefix + "/"):
        return False
    return not suffix or path.endswith(suffix) or ("/" + path).endswith(suffix)


def _support(mods: "dict[str, _Module]") -> "dict[str, set[str]]":
    """{tests/ file: the tests/ files it imports, transitively}."""
    by_key = {k: m.rel for k, m in mods.items()}
    direct = {m.rel: {by_key[k] for k in set(m.aliases.values())
                      | {st for st, _ in m.imported.values()} if k in by_key}
              for m in mods.values()}
    out = {}
    for rel in direct:
        seen, todo = set(), list(direct[rel])
        while todo:
            x = todo.pop()
            if x not in seen:
                seen.add(x)
                todo += direct.get(x, ())
        out[rel] = seen
    return out


def select(files: "dict[str, str]", changed: "list[str]") -> "dict[str, str]":
    """{node id: why} of the marked guards a branch whose diff changes `changed` can turn red,
    each with the first changed path that adds it. A guard is added when the diff changes:
    its own file, or a tests/ module its file imports (transitively), or a `conftest.py`;
    with `code`, any code path outside tests/ (src/, scripts/, mod/, ...: the code a guard runs
    is not traced) or a tests/ file that is not a module (fixtures, data); with `process`, a
    process path under one of its process reads the census sees (`scanner_reads`), or any
    process path when the census sees none (a read in a subprocess, at module level or in a
    fixture). A path in both areas counts for both."""
    labelled = marked_labels(files)
    if not labelled:
        return {}
    keep = {rel for rel in files if module_key(rel) if rel.endswith(".py")}
    mods = {}
    for rel in sorted(keep):
        mods[module_key(rel)] = _Module(rel, ast.parse(files[rel], filename=rel))
    for m in mods.values():
        m.resolve(set(mods))
    support = _support(mods)
    reads: "dict[str, dict]" = {}
    if any("process" in changed_areas(p) for p in changed):
        # the census over the guards' files and what they import: the reads it sees are the
        # same as over the whole of tests/, in a fraction of the time
        own = {n.split("::", 1)[0] for n in labelled}
        scope = own | {x for rel in own for x in support.get(rel, ())}
        reads = scanner_reads({rel: files[rel] for rel in scope})
    out: "dict[str, str]" = {}
    for node, labels in sorted(labelled.items()):
        rel = node.split("::", 1)[0]
        mine = {spec for n, r in reads.items()
                if n == node or (n.split("::", 1)[0] == rel and "::" not in node)
                for spec in r if "process" in areas(spec)}
        for path in changed:
            area = changed_areas(path)
            why = None
            if path == rel or path in support.get(rel, ()) or \
                    (path.startswith("tests/") and path.endswith("/conftest.py")):
                why = "its file or a module it imports"
            elif "code" in labels and "code" in area and (
                    not path.startswith("tests/") or not path.endswith(".py")):
                why = "code"
            elif "process" in labels and "process" in area and (
                    not mine or any(_matches(sp, path) for sp in mine)):
                why = "process" if mine else "process (no read seen)"
            if why:
                out[node] = f"{path} ({why})"
                break
    return out


def _changed(repo: str, sha: str) -> "tuple[str | None, list[str]]":
    """(the merge base of master and `sha`, the paths the branch changed since it); (None, [])
    when there is no merge base."""
    r = subprocess.run(["git", "-C", repo, "merge-base", "master", sha],
                       capture_output=True, text=True)
    if r.returncode != 0 or not r.stdout.strip():
        return None, []
    base = r.stdout.strip()
    out = _git(repo, "diff", "--name-only", "--no-renames", base, sha)
    return base, [ln for ln in out.splitlines() if ln]


def _covered(node: str, args: "list[str]") -> bool:
    path = node.split("::", 1)[0]
    for a in args:
        a = a.rstrip("/")
        if a.startswith("-"):
            continue
        if a == node or a == path or path.startswith(a + "/") or a in (".", ""):
            return True
    return False


def _git(repo: str, *args: str) -> str:
    r = subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"repo-guards: git {' '.join(args)} failed in {repo}: "
                         f"{(r.stderr or r.stdout).strip()}")
    return r.stdout


def _filtered(args: "list[str]") -> bool:
    """An option that narrows the selection (`FILTER_OPTS`; `-kexpr`, `--ignore=x` too)."""
    for a in args:
        for o in FILTER_OPTS:
            if a == o or a.startswith(o + "=") or (len(o) == 2 and a.startswith(o)
                                                   and not a.startswith("--")):
                return True
    return False


def run_kind(repo: str, sha: str, args: "list[str]") -> str:
    """`file` when an arg names a whole test file or directory at `sha` (a verify set: files
    plus importers), else `node-only` (node ids only: a red, mutant or seen-failing run, which
    gets no guard; amendment 3). A file run with a selection option (`FILTER_OPTS`) is
    `filtered`: pytest would drop the guards it was given, so it gets none (bsd-0900's confirm
    S1). An option's value (`--timeout 5`) names no path at the sha, so it does not count; the
    args' shape decides, there is no flag."""
    kind = _file_or_nodes(repo, sha, args)
    return "filtered" if kind == "file" and _filtered(args) else kind


def _file_or_nodes(repo: str, sha: str, args: "list[str]") -> str:
    paths = []
    for a in args:
        if a.startswith("-") or "::" in a:
            continue
        a = a.rstrip("/")
        if a in ("", "."):
            return "file"
        paths.append(a)
    if not paths:
        return "node-only"
    r = subprocess.run(["git", "-C", repo, "cat-file", "--batch-check"],
                       input="".join(f"{sha}:{x}\n" for x in paths),
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"repo-guards: git cat-file at {sha} failed in {repo}: "
                         f"{r.stderr.strip()}")
    return "file" if any(not ln.endswith(" missing") for ln in r.stdout.splitlines()) \
        else "node-only"


def _tests_at(repo: str, sha: str) -> "dict[str, str]":
    """{tests/...py: text} at `sha`, fixtures and sandboxes left out (`module_key`)."""
    names = [n for n in _git(repo, "ls-tree", "-r", "--name-only", sha, "--", "tests").split("\n")
             if n.endswith(".py") and module_key(n)]
    r = subprocess.run(["git", "-C", repo, "cat-file", "--batch"],
                       input="".join(f"{sha}:{n}\n" for n in names).encode(),
                       capture_output=True)
    if r.returncode != 0:
        raise SystemExit(f"repo-guards: git cat-file at {sha} failed in {repo}: "
                         f"{r.stderr.decode(errors='replace').strip()}")
    out, buf = {}, r.stdout
    for n in names:
        head, _, buf = buf.partition(b"\n")
        size = int(head.split()[2])
        out[n] = buf[:size].decode("utf-8")
        buf = buf[size + 1:]
    return out


_NOTE_OK = re.compile(r"[^A-Za-z0-9 .,:;()=+/_-]")


def main(argv: "list[str]") -> int:
    every = bool(argv) and argv[0] == "--all"
    explain = bool(argv) and argv[0] == "--explain"
    argv = argv[1:] if every or explain else argv
    if len(argv) < 2:
        print("usage: repo-guards.py [--all | --explain] <repo> <sha> [pytest args...]",
              file=sys.stderr)
        return 2
    repo, sha, args = argv[0], argv[1], argv[2:]
    v = subprocess.run(["git", "-C", repo, "rev-parse", "--verify", "-q", f"{sha}^{{commit}}"],
                       capture_output=True, text=True)
    if v.returncode != 0:
        print(f"repo-guards: {sha} is not a commit in {repo}", file=sys.stderr)
        return 1
    sha = v.stdout.strip()
    kind = run_kind(repo, sha, args)
    print(kind)
    if kind != "file":
        print(f"# {kind} run: not a verify run")
        return 0
    try:
        files = _tests_at(repo, sha)
        labelled = marked_labels(files)
        base, changed = (None, []) if every else _changed(repo, sha)
        if every or base is None or not changed:
            chosen = {n: "every guard" for n in labelled}
        else:
            chosen = select(files, changed)
    except SyntaxError as e:
        print(f"repo-guards: {e.filename} does not parse at {sha}: {e.msg} (line {e.lineno}); "
              "its guards cannot be listed", file=sys.stderr)
        return 1
    for node in sorted(chosen):
        if not NODE_RE.match(node):
            print(f"repo-guards: {node!r} is not a node id the lane can pass", file=sys.stderr)
            return 1
    added = sorted(n for n in chosen if not _covered(n, args))
    named = len(chosen) - len(added)
    tail = f"{len(chosen)} of {len(labelled)} marked guards, {named} already named"
    if every:
        why = f"LANE_GUARDS=all: every guard, {tail}"
    elif base is None:
        why = f"no merge base with master at {sha[:8]}: every guard, {tail}"
    elif not changed:
        why = f"no change against master at {sha[:8]} (a run of master): every guard, {tail}"
    else:
        hit = sorted({a for p in changed for a in changed_areas(p)})
        why = (f"diff {base[:8]}..{sha[:8]}: {len(changed)} paths changed "
               f"({'+'.join(hit) or 'none'}); {tail}")
    print("# " + _NOTE_OK.sub("_", why))
    for node in added:
        print(node)
        if explain:
            print(f"#   {_NOTE_OK.sub('_', chosen[node])}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
