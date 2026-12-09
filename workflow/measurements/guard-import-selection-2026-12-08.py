#!/usr/bin/env python3
"""chg-guards A1 (2026-12-08): measure repo-guard selection by each guard's import closure.

Why. chg-guards adds a `code` guard to a final run whenever the branch's diff touches any code
path outside tests/, because the code a guard runs is not traced. Almost every branch touches
src/, so almost every guard runs. The question: would tracing each guard's `refmatrix` import
closure, and adding a code guard only when the diff touches a module in it, save time without
missing a guard that has failed?

    python3 guard-import-selection-2026-12-08.py <clone> <labels-sha> <devtree> <out.json>

<clone> holds scripts/repo-guards.py and the labelled guards at <labels-sha>. <devtree> is the
repository whose master names the merged branches; the lane logs searched are
<devtree>/workflow/review-output and /Volumes/littlebig/refmatrix-*/workflow/review-output.
Read-only: git object reads (`cat-file`, `merge-base`, `diff`, `log`) and file reads only.

A closure is per test file, which over-approximates per test. It is the union of:
- every refmatrix module the file, the tests/ modules it imports (transitively), and
  tests/conftest.py import;
- the src import closure of those modules.

Two variants:
- `safe`: src edges include imports inside functions, since a lazy import runs when the guard
  calls the function, and src's calls are not traced.
- `top`: module-level imports only. Not safe; shown for what a call-graph build could reach at
  best.

A file that runs a subprocess or loads a script by path (`_runs_repo_code`), itself or through
a tests/ module it imports, gets ALL of src.
"""
from __future__ import annotations

import ast
import importlib.util
import json
import re
import statistics
import subprocess
import sys
from pathlib import Path


def git(repo: str, *a: str, check: bool = True) -> str:
    r = subprocess.run(["git", "-C", repo, *a], capture_output=True, text=True)
    if check and r.returncode != 0:
        raise SystemExit(f"git {' '.join(a)} in {repo}: {r.stderr.strip()}")
    return r.stdout if r.returncode == 0 else ""


def files_at(repo: str, sha: str, prefix: str) -> "dict[str, str]":
    names = [n for n in git(repo, "ls-tree", "-r", "--name-only", sha, "--", prefix).split("\n")
             if n.endswith(".py")]
    r = subprocess.run(["git", "-C", repo, "cat-file", "--batch"],
                       input="".join(f"{sha}:{n}\n" for n in names).encode(), capture_output=True)
    out, buf = {}, r.stdout
    for n in names:
        head, _, buf = buf.partition(b"\n")
        size = int(head.split()[2])
        out[n] = buf[:size].decode("utf-8", errors="replace")
        buf = buf[size + 1:]
    return out


# ---- src/ import graph --------------------------------------------------------------------

def _mod_name(rel: str) -> str:
    parts = rel[len("src/"):-3].split("/")
    return ".".join(parts[:-1] if parts[-1] == "__init__" else parts)


def _import_targets(tree: ast.AST, pkg: str, nodes) -> "set[str]":
    out = set()
    for n in nodes:
        if isinstance(n, ast.Import):
            out |= {a.name for a in n.names if a.name.split(".")[0] == "refmatrix"}
        elif isinstance(n, ast.ImportFrom):
            if n.level:
                base = pkg.split(".")
                base = base[:len(base) - (n.level - 1)]
                m = ".".join(base + ([n.module] if n.module else []))
            else:
                m = n.module or ""
            if m.split(".")[0] != "refmatrix":
                continue
            out.add(m)
            out |= {f"{m}.{a.name}" for a in n.names}
    return out


def _top_nodes(body) -> list:
    """Statements that run at import: everything but function bodies."""
    out = []
    for n in body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        out.append(n)
        for f in ("body", "orelse", "finalbody"):
            b = getattr(n, f, None)
            if isinstance(b, list):
                out += _top_nodes(b)
        for h in getattr(n, "handlers", []) or []:
            out += _top_nodes(h.body)
    return out


def src_graph(src: "dict[str, str]", top_only: bool) -> "dict[str, set[str]]":
    mods = {_mod_name(r): r for r in src}
    g = {}
    for m, rel in mods.items():
        t = ast.parse(src[rel])
        pkg = m if rel.endswith("__init__.py") else m.rpartition(".")[0]
        nodes = _top_nodes(t.body) if top_only else list(ast.walk(t))
        deps = set()
        for x in _import_targets(t, pkg, nodes):
            while x and x not in mods:
                x = x.rpartition(".")[0]
            if x:
                deps.add(x)
        parts = m.split(".")
        deps |= {".".join(parts[:i]) for i in range(1, len(parts))}
        g[m] = deps
    return g


def closure(g: "dict[str, set[str]]", seeds) -> "set[str]":
    seen, todo = set(), list(seeds)
    while todo:
        x = todo.pop()
        if x in seen or x not in g:
            continue
        seen.add(x)
        todo += g[x]
    return seen


# ---- tests/ side --------------------------------------------------------------------------

def _runs_repo_code(text: str) -> "str | None":
    """Why a tests/ file reaches all of src/ (code, not comments or strings): it uses
    `subprocess`, `sys.executable`, `os.system` / `os.spawn*` or `runpy`, or loads a file under
    scripts/ or bin/ by path (`spec_from_file_location`: a script may import any module). A load
    of a tests/ or tools/ file is not counted: tools/ is a code path outside src/, which adds
    every code guard anyway."""
    for n in ast.walk(ast.parse(text)):
        if isinstance(n, ast.Name) and n.id in ("subprocess", "runpy"):
            return f"uses {n.id} (line {n.lineno})"
        if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and (
                (n.value.id == "sys" and n.attr == "executable")
                or (n.value.id == "os" and (n.attr == "system" or n.attr.startswith("spawn")))):
            return f"uses {n.value.id}.{n.attr} (line {n.lineno})"
        if isinstance(n, ast.Call) and getattr(n.func, "attr", "") == "spec_from_file_location" \
                and re.search(r"scripts|\bbin\b", ast.unparse(n)):
            return f"loads a script by path (line {n.lineno})"
    return None


def _tests_imports(text: str, keys: "set[str]") -> "tuple[set[str], set[str]]":
    """(refmatrix module names, tests/ module keys) imported anywhere in a tests/ file."""
    t = ast.parse(text)
    ref, tst = set(), set()
    for n in ast.walk(t):
        if isinstance(n, ast.Import):
            for a in n.names:
                if a.name.split(".")[0] == "refmatrix":
                    ref.add(a.name)
                elif a.name.startswith("tests.") and a.name[6:] in keys:
                    tst.add(a.name[6:])
                elif a.name in keys:                  # tests/ on sys.path (rmx_sandbox)
                    tst.add(a.name)
        elif isinstance(n, ast.ImportFrom) and not n.level:
            m = n.module or ""
            if m.split(".")[0] == "refmatrix":
                ref.add(m)
                ref |= {f"{m}.{a.name}" for a in n.names}
            elif m == "tests" or m.startswith("tests."):
                pkg = m[6:]
                for a in n.names:
                    k = f"{pkg}.{a.name}" if pkg else a.name
                    tst.add(k if k in keys else pkg)
            elif m in keys:
                tst.add(m)
    return ref, {k for k in tst if k in keys}


def file_reach(tests: "dict[str, str]", rg) -> "dict[str, tuple[set[str], str | None]]":
    """{tests file: (refmatrix import seeds, the ALL reason or None)}, with its tests/ imports
    (transitive) and conftest.py folded in."""
    keyed = {rg.module_key(r): r for r in tests if rg.module_key(r)}
    keys = set(keyed)
    direct = {r: _tests_imports(t, keys) for r, t in tests.items() if rg.module_key(r)}
    conf = "tests/conftest.py"
    out, runs = {}, {}
    for rel in direct:
        seen, todo = set(), [rel] + ([conf] if conf in direct else [])
        while todo:
            x = todo.pop()
            if x in seen or x not in direct:
                continue
            seen.add(x)
            todo += [keyed[k] for k in direct[x][1]]
        refs = set().union(*(direct[x][0] for x in seen))
        why = None
        for x in sorted(seen):
            if x not in runs:
                runs[x] = _runs_repo_code(tests[x])
            if runs[x]:
                why = f"{x}: {runs[x]}"
                break
        out[rel] = (refs, why)
    return out


def guard_closures(repo: str, sha: str, rg, guards: "set[str]", variant: str):
    src = files_at(repo, sha, "src/refmatrix")
    tests = {r: t for r, t in files_at(repo, sha, "tests").items() if rg.module_key(r)}
    g = src_graph(src, top_only=(variant == "top"))
    allmods = set(g)
    reach = file_reach(tests, rg)
    out = {}
    for node in guards:
        rel = node.split("::", 1)[0]
        refs, why = reach.get(rel, (set(), "file not found"))
        if why:
            out[node] = (allmods, why)
            continue
        seeds = set()
        for x in refs:
            while x and x not in g:
                x = x.rpartition(".")[0]
            if x:
                seeds.add(x)
        out[node] = (closure(g, seeds), None)
    return out, allmods


# ---- selection ---------------------------------------------------------------------------

def mod_of(path: str) -> "str | None":
    return _mod_name(path) if path.startswith("src/refmatrix/") and path.endswith(".py") else None


def select_closure(rg, files, changed, clos, readers: "set[str]") -> "set[str]":
    """chg-guards' `select` with its code rule narrowed. A code guard is added by a changed
    src/refmatrix module in its closure; by a changed src/ file that is not a module (template
    texts, packaged data) when its closure holds a module that reads the package's data
    (`readers`); and by every other code path outside tests/ (scripts/, mod/, pyproject.toml)
    as today. Its own file, its tests/ imports, conftest.py and the process rule are
    unchanged."""
    base = rg.select(files, [p for p in changed if not rg.CODE & rg.areas((p, ""))
                             or p.startswith("tests/")])
    labelled = rg.marked_labels(files)
    out = set(base)
    for node, labels in labelled.items():
        if node in out or "code" not in labels:
            continue
        cl = clos[node][0]
        for p in changed:
            if p.startswith("tests/") or "code" not in rg.areas((p, "")) and not p.startswith("src/"):
                continue
            m = mod_of(p)
            if m is not None:
                hit = m in cl
            elif p.startswith("src/"):
                hit = bool(cl & readers)
            else:
                hit = True
            if hit:
                out.add(node)
                break
    # a process guard keeps today's rule on process paths (rg.select above covered them)
    return out


def select_built_fixed(rg, files, changed) -> "set[str]":
    """chg-guards as built, with the template fix: a changed src/ path counts for code too."""
    extra = ["src/refmatrix/__fix_marker__.py"] if any(
        p.startswith("src/") and not p.endswith(".py") for p in changed) else []
    return set(rg.select(files, changed + extra))


def main() -> int:
    clone, lsha, devtree, outp = sys.argv[1:5]
    spec = importlib.util.spec_from_file_location("rg", f"{clone}/scripts/repo-guards.py")
    rg = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rg)
    # `select` runs the census per call; the selections below call it on the same files often
    memo, census = {}, rg.scanner_reads
    rg.scanner_reads = lambda fs: memo.setdefault(tuple(sorted(fs.items())), None) or \
        memo.__setitem__(tuple(sorted(fs.items())), census(fs)) or memo[tuple(sorted(fs.items()))]
    files = rg._tests_at(clone, lsha)
    labelled = rg.marked_labels(files)
    guards = set(labelled)
    res: dict = {"labels_sha": lsha, "guards": len(guards)}

    # 1. closures at the labels sha
    src = files_at(clone, lsha, "src/refmatrix")
    readers = {_mod_name(r) for r, t in src.items()
               if re.search(r"templates|resources\.files|importlib\.resources|__file__", t)}
    clos = {}
    for variant in ("safe", "top"):
        c, allmods = guard_closures(clone, lsha, rg, guards, variant)
        clos[variant] = c
        sizes = [len(v[0]) for v in c.values()]
        res[f"closure_{variant}"] = {
            "src_modules": len(allmods),
            "all_of_src": sum(1 for v in c.values() if v[1]),
            "narrow_lt_half": sum(1 for s in sizes if s < len(allmods) / 2),
            "median": statistics.median(sizes), "min": min(sizes), "max": max(sizes),
            "outside_every_closure": sorted(allmods - set.intersection(*(v[0] for v in c.values()))),
            "all_reasons": sorted({v[1] for v in c.values() if v[1]})[:12],
        }

    # 2. selection counts on branches
    merges = [ln.split()[0] for ln in git(devtree, "log", "--first-parent", "--merges",
                                          "--format=%H %s", "-23", "master").splitlines()]
    named = {"9b4bd769": "fix-719", "0a31cacf": "fix-g23", "2db3faf3": "chg-texts"}
    picks = []
    for m in list(named) + merges:
        full = git(devtree, "rev-parse", m).strip()
        if full in [p[0] for p in picks]:
            continue
        picks.append((full, named.get(m[:8], git(devtree, "log", "-1", "--format=%s", full)[:60])))
    picks = picks[:23]
    rows = []
    for full, label in picks:
        tip = git(devtree, "rev-parse", f"{full}^2").strip()
        base = git(devtree, "merge-base", f"{full}^1", tip).strip()
        changed = [p for p in git(devtree, "diff", "--name-only", "--no-renames", base,
                                  tip).splitlines() if p]
        rows.append({
            "merge": full[:8], "branch": label, "paths": len(changed),
            "src_py": sum(1 for p in changed if mod_of(p)),
            "built": len(rg.select(files, changed)),
            "built_fixed": len(select_built_fixed(rg, files, changed)),
            "closure_safe": len(select_closure(rg, files, changed, clos["safe"], readers)),
            "closure_top": len(select_closure(rg, files, changed, clos["top"], readers)),
            "sets": {k: sorted(v) for k, v in {
                "built_fixed": select_built_fixed(rg, files, changed),
                "closure_safe": select_closure(rg, files, changed, clos["safe"], readers),
                "closure_top": select_closure(rg, files, changed, clos["top"], readers)}.items()},
        })
    res["branches"] = rows

    # 3. safety: guard failures in guarded lane logs of the last 30 days
    roots = [Path(devtree) / "workflow/review-output"] + \
        sorted(Path("/Volumes/littlebig").glob("refmatrix-*/workflow/review-output"))
    import time
    cutoff = time.time() - 30 * 86400
    fails = []
    for root in roots:
        repo = str(root.parents[1])
        for log in sorted(root.glob("*.log")):
            if log.stat().st_mtime < cutoff:
                continue
            head = log.read_text(errors="replace").splitlines()
            if len(head) < 2 or not re.search(r"repo guards added: [1-9]", head[1]):
                continue
            msha = re.search(r"sha=([0-9a-f]{40})", head[0])
            failed = sorted({ln.split()[1] for ln in head if ln.startswith(("FAILED ", "ERROR "))
                             and "::" in ln})
            if not msha or not failed:
                continue
            fails.append((repo, str(log), msha.group(1), failed))
    safety = []
    cache = {}
    for repo, log, sha, failed in fails:
        if not git(repo, "cat-file", "-t", sha, check=False).strip():
            safety.append({"log": log, "sha": sha[:8], "note": "sha not in its repo"})
            continue
        key = (repo, sha)
        if key not in cache:
            fa = rg._tests_at(repo, sha)
            marked = set(rg.marked_labels(fa))
            base = git(repo, "merge-base", "master", sha, check=False).strip()
            changed = [p for p in git(repo, "diff", "--name-only", "--no-renames", base,
                                      sha).splitlines() if p] if base else []
            cache[key] = (fa, marked, base, changed)
        fa, marked, base, changed = cache[key]
        for node in failed:
            gnode = node.split("[", 1)[0]
            owner = gnode if gnode in marked else (gnode.split("::", 1)[0]
                                                    if gnode.split("::", 1)[0] in marked else None)
            if owner is None:
                continue
            row = {"log": log.replace("/Volumes/littlebig/", ""), "sha": sha[:8],
                   "node": node, "base": base[:8], "paths": len(changed)}
            if not base or base == sha or not changed:
                row["rule"] = "every guard (no base or empty diff)"
                safety.append(row)
                continue
            # judge with today's labels and closures: the guard as it is now
            cur = owner if owner in labelled else None
            if cur is None:
                row["rule"] = "guard gone or renamed since; judged by its file"
                cur = next((n for n in labelled if n.split("::", 1)[0] ==
                            owner.split("::", 1)[0]), None)
            if cur is None:
                safety.append(row)
                continue
            row["judged_as"] = cur
            for name, sel in (("built", set(rg.select(files, changed))),
                              ("built_fixed", select_built_fixed(rg, files, changed)),
                              ("closure_safe", select_closure(rg, files, changed, clos["safe"],
                                                              readers)),
                              ("closure_top", select_closure(rg, files, changed, clos["top"],
                                                             readers))):
                row[name] = cur in sel
            row["src_py_changed"] = [p for p in changed if mod_of(p)][:6]
            safety.append(row)
    res["safety"] = safety
    Path(outp).write_text(json.dumps(res, indent=1, default=sorted))
    print(json.dumps({k: v for k, v in res.items() if k.startswith("closure")}, indent=1,
                     default=sorted)[:3000])
    return 0


if __name__ == "__main__":
    sys.exit(main())
