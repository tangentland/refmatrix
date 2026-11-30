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

    scripts/repo-guards.py <repo> <sha> [pytest args...]

prints the run's kind (`file`, `node-only` or `filtered`, `run_kind`), then, for a file run, one
per line, the node id of every marked test at <sha> that the args do not already select (a node
of a file the args name, or of a directory they name, is already selected). A node-only run (a
red, mutant or seen-failing run naming node ids) and a filtered run (`-k`, `-m`, `--deselect`,
`--ignore`: pytest would drop the guards it was given) get none: verify evidence comes from an
unfiltered file run. Exit 1, naming why, when <sha> cannot be read or a marked file does not
parse; a lane run that cannot list its guards does not run. The two library halves, `marked_nodes` and `scanner_nodes`, read {path: text} and are what
the census test uses on the working tree.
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


def _is_mark(dec: ast.expr) -> bool:
    """`@pytest.mark.repo_guard` or `@pytest.mark.repo_guard(...)`."""
    if isinstance(dec, ast.Call):
        dec = dec.func
    return (isinstance(dec, ast.Attribute) and dec.attr == MARK
            and isinstance(dec.value, ast.Attribute) and dec.value.attr == "mark")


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


def _file_marked(tree: ast.Module) -> bool:
    """`pytestmark = pytest.mark.repo_guard` (or a list or tuple holding it) at module level:
    every test of the file is a guard."""
    for n in tree.body:
        if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "pytestmark"
                                             for t in n.targets):
            vals = n.value.elts if isinstance(n.value, (ast.List, ast.Tuple)) else [n.value]
            if any(_is_mark(v) for v in vals):
                return True
    return False


def marked_nodes(files: "dict[str, str]") -> "set[str]":
    """Node ids of every test marked `repo_guard` in {path: text}; a file whose `pytestmark`
    holds the mark is one node, the file."""
    out = set()
    for rel, text in files.items():
        if not rel.endswith(".py"):
            continue
        tree = ast.parse(text, filename=rel)
        if _file_marked(tree):
            out.add(rel)
            continue
        out |= {f"{rel}::{name}" for name, fn in _tests(tree)
                if any(_is_mark(d) for d in fn.decorator_list)}
    return out


def unmarked_scanners(files: "dict[str, str]") -> "dict[str, str]":
    """{node id: where it lists the tree} of every scanner (`scanner_nodes`) that carries no
    `repo_guard` mark, on itself or on its file. The census test's one question."""
    marked = marked_nodes(files)
    return {node: where for node, where in scanner_nodes(files).items()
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
    """{(stem, function): (reads the tree whatever its args -> where, {param: (where, a read)})},
    to a fixpoint over the calls between functions (a function that hands a rooted path, or its
    own parameter, to a function that lists or reads that parameter lists or reads it too)."""
    unc: "dict[tuple, str]" = {}
    pw: "dict[tuple, dict[str, str]]" = {}
    changed = True
    while changed:
        changed = False
        for stem, m in mods.items():
            for name, fn in list(m.funcs.items()) + [(f"<test>{s}", f) for s, f in _tests(m.tree)]:
                key = (stem, name)
                u, p = _analyse(fn, stem, m, mods, unc, pw)
                if u and key not in unc:
                    unc[key] = u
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
    u, pwalk = None, {}
    touches = [(c, r, "walk") for c, r in _walks(fn) if not _copy_walk(fn, c)]
    touches += list(_reads(fn))
    for call, recv, kind in touches:
        where = f"{m.rel}:{call.lineno}"
        if _rooted(recv, rooted, mods, m) and _counts(recv, kind, local, mods, m):
            u = u or where
        for p, names in taints.items():
            if _taint(recv, names, mods, m):
                pwalk.setdefault(p, (where, kind))
    nested = {d.name: d for d in ast.walk(fn)
              if isinstance(d, (ast.FunctionDef, ast.AsyncFunctionDef)) and d is not fn}
    nested_pw = {name: _analyse(d, stem, m, mods, unc, pw)[1] for name, d in nested.items()}
    for n in ast.walk(fn):
        if not isinstance(n, ast.Call):
            continue
        if isinstance(n.func, ast.Name) and n.func.id in nested:
            for q, (where, kind) in nested_pw[n.func.id].items():
                arg = _arg_for(n, nested[n.func.id], q)
                if arg is not None and _rooted(arg, rooted, mods, m):
                    if _counts(arg, kind, local, mods, m):
                        u = u or where
                elif arg is not None:
                    for p, names in taints.items():
                        if _taint(arg, names, mods, m):
                            pwalk.setdefault(p, (where, kind))
            continue
        key = _callee(n, stem, m)
        if not key:
            continue
        if key in unc:
            u = u or unc[key]
        cfn = mods[key[0]].funcs.get(key[1]) if key[0] in mods else None
        for q, (where, kind) in pw.get(key, {}).items():
            if cfn is None:
                continue
            arg = _arg_for(n, cfn, q)
            if arg is None:
                d, cm = _default_of(cfn, q), mods[key[0]]
                if d is not None and _rooted(d, cm.rooted, mods, cm) \
                        and _counts(d, kind, {}, mods, cm):
                    u = u or where
            elif _rooted(arg, rooted, mods, m):
                if _counts(arg, kind, local, mods, m):
                    u = u or where
            else:
                for p, names in taints.items():
                    if _taint(arg, names, mods, m):
                        pwalk.setdefault(p, (where, kind))
    return u, pwalk


def scanner_nodes(files: "dict[str, str]") -> "dict[str, str]":
    """{node id: where it reads the tree} of every test that reads the repo's own tree: it lists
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
    out: "dict[str, str]" = {}
    for stem, m in mods.items():
        for suffix, _fn in _tests(m.tree):
            where = unc.get((stem, f"<test>{suffix}"))
            if where:
                out[f"{m.rel}::{suffix}"] = where
    return out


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


def main(argv: "list[str]") -> int:
    if len(argv) < 2:
        print("usage: repo-guards.py <repo> <sha> [pytest args...]", file=sys.stderr)
        return 2
    repo, sha, args = argv[0], argv[1], argv[2:]
    v = subprocess.run(["git", "-C", repo, "rev-parse", "--verify", "-q", f"{sha}^{{commit}}"],
                       capture_output=True, text=True)
    if v.returncode != 0:
        print(f"repo-guards: {sha} is not a commit in {repo}", file=sys.stderr)
        return 1
    kind = run_kind(repo, sha, args)
    print(kind)
    if kind != "file":
        return 0
    r = subprocess.run(["git", "-C", repo, "grep", "-l", "-F", f"mark.{MARK}", sha, "--",
                        "tests/*.py"], capture_output=True, text=True)
    if r.returncode not in (0, 1):            # 1: no file carries the marker
        print(f"repo-guards: git grep at {sha} failed in {repo}: {r.stderr.strip()}",
              file=sys.stderr)
        return 1
    files = {}
    for line in r.stdout.splitlines():
        rel = line.split(":", 1)[1]
        files[rel] = _git(repo, "show", f"{sha}:{rel}")
    try:
        nodes = marked_nodes(files)
    except SyntaxError as e:
        print(f"repo-guards: {e.filename} does not parse at {sha}: {e.msg} (line {e.lineno}); "
              "its guards cannot be listed", file=sys.stderr)
        return 1
    for node in sorted(nodes):
        if not NODE_RE.match(node):
            print(f"repo-guards: {node!r} is not a node id the lane can pass", file=sys.stderr)
            return 1
        if not _covered(node, args):
            print(node)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
