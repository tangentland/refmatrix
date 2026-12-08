"""meas-loc (L584): shared helpers for the locator-layer measurement.

Read-only against git history: every file comes from `git show <sha>:<path>`; nothing opens a
store. Parameters live here so the pre-registration (`locator-forms-2026-12-07.md#method`)
and the code name the same numbers.
"""
from __future__ import annotations

import ast
import hashlib
import io
import random
import subprocess
import tokenize
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
BASE = "66ddc916963ef5393012878625336859964abb63"
SHAS = {  # first-parent commits back from BASE (A1)
    100: "e3a7f8ac", 300: "74051929", 1000: "341295f9", 2000: "502c2e5b"}
SITES_PER_SHA = 120
SRC = "src/refmatrix/"

# fingerprints (pre-registered)
K = 5            # token k-gram length
W = 4            # winnow window (k-grams); guarantee threshold K + W - 1 = 8 tokens
CTX = 3          # site window: lines [L-CTX, L+CTX]
THETA = 0.5      # answer when the best offset-vote share >= THETA
THETA_SENS = (0.3, 0.5, 0.7)
MINHASH_N = 128
PAIR_RATIO = 0.6  # ground-truth "changed" pairing threshold (difflib ratio)
CHAIN_MAX = 25


def git(*args: str, ok: bool = False) -> str:
    r = subprocess.run(["git", "-C", str(REPO), *args], capture_output=True, text=True)
    if r.returncode != 0 and not ok:
        raise RuntimeError(f"git {' '.join(args)}: {r.stderr.strip()}")
    return r.stdout if r.returncode == 0 else ""


@lru_cache(maxsize=4096)
def show(sha: str, path: str) -> str | None:
    r = subprocess.run(["git", "-C", str(REPO), "show", f"{sha}:{path}"], capture_output=True)
    if r.returncode != 0:
        return None
    return r.stdout.decode("utf-8", errors="replace")


@lru_cache(maxsize=64)
def py_files(sha: str) -> tuple[str, ...]:
    out = git("ls-tree", "-r", "--name-only", sha, "--", SRC)
    return tuple(p for p in out.split() if p.endswith(".py"))


# ---------------------------------------------------------------- AST: scopes and statements
SCOPE_T = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
FUNC_T = (ast.FunctionDef, ast.AsyncFunctionDef)


def _is_docstring(n: ast.AST) -> bool:
    return isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant) and isinstance(n.value.value, str)


class Parsed:
    """One file at one sha: scopes (qualname -> list of spans/nodes) and eligible statements."""

    def __init__(self, text: str):
        self.text = text
        self.lines = text.splitlines()
        self.tree = ast.parse(text)
        self.scopes: dict[str, list[dict]] = {}   # qualname -> [{node, start, end, own}]
        self.stmts: list[dict] = []               # eligible statements
        self.scopes["<module>"] = [{"node": self.tree, "start": 1, "end": len(self.lines),
                                    "kind": "module"}]
        self._walk(self.tree, "<module>", [], None)

    def _walk(self, node, qual, path, parent_qual):
        for field, value in ast.iter_fields(node):
            items = value if isinstance(value, list) else [value]
            for i, child in enumerate(items):
                if not isinstance(child, ast.AST):
                    continue
                step = (field, i if isinstance(value, list) else -1, type(child).__name__)
                if isinstance(child, SCOPE_T):
                    q = child.name if qual == "<module>" else f"{qual}.{child.name}"
                    start = min([d.lineno for d in child.decorator_list] + [child.lineno])
                    self.scopes.setdefault(q, []).append(
                        {"node": child, "start": start, "end": child.end_lineno,
                         "kind": "class" if isinstance(child, ast.ClassDef) else "func"})
                    self._walk(child, q, [], qual)
                    continue
                if isinstance(child, ast.stmt):
                    if not _is_docstring(child):
                        self.stmts.append({"line": child.lineno, "end": child.end_lineno,
                                           "type": type(child).__name__, "qual": qual,
                                           "path": path + [step]})
                if isinstance(child, (ast.stmt, ast.excepthandler, ast.match_case)) or \
                        isinstance(child, ast.AST) and field in ("body", "orelse", "finalbody",
                                                                 "handlers", "cases"):
                    self._walk(child, qual, path + [step], parent_qual)

    def scope_for(self, qual: str, line: int) -> dict | None:
        for s in self.scopes.get(qual, []):
            if s["start"] <= line <= s["end"]:
                return s
        return None

    def innermost(self, line: int) -> tuple[str, dict]:
        best = ("<module>", self.scopes["<module>"][0])
        for q, lst in self.scopes.items():
            if q == "<module>":
                continue
            for s in lst:
                if s["start"] <= line <= s["end"] and s["end"] - s["start"] <= best[1]["end"] - best[1]["start"]:
                    best = (q, s)
        return best

    def own_lines(self, qual: str, scope: dict) -> list[int]:
        """The scope's lines minus the lines of scopes nested directly or deeper inside it."""
        lo, hi = scope["start"], scope["end"]
        nested = set()
        for q, lst in self.scopes.items():
            if q == qual or q == "<module>":
                continue
            for s in lst:
                if lo <= s["start"] and s["end"] <= hi and (s["start"], s["end"]) != (lo, hi):
                    nested.update(range(s["start"], s["end"] + 1))
        return [n for n in range(lo, hi + 1) if n not in nested]


@lru_cache(maxsize=2048)
def parsed(sha: str, path: str) -> Parsed | None:
    t = show(sha, path)
    if t is None:
        return None
    try:
        return Parsed(t)
    except SyntaxError:
        return None


def resolve_struct(p: Parsed, qual: str, steps: list) -> int | None:
    """Follow a structural address (qualname + typed ast path) in a parsed file; the line of the
    statement it names, or None. Several scopes with the qualname: exactly one must resolve."""
    answers = set()
    for s in p.scopes.get(qual, []):
        node = s["node"]
        okp = True
        for field, idx, tname in steps:
            v = getattr(node, field, None)
            if idx >= 0:
                if not isinstance(v, list) or idx >= len(v):
                    okp = False
                    break
                v = v[idx]
            if not isinstance(v, ast.AST) or type(v).__name__ != tname:
                okp = False
                break
            node = v
        if okp and isinstance(node, ast.stmt):
            answers.add(node.lineno)
    return answers.pop() if len(answers) == 1 else None


# ---------------------------------------------------------------- tokens, fingerprints, MinHash
def norm_tokens(text: str, keep_names: bool = True) -> list[tuple[str, int]]:
    """Normalised tokens with their line: comments and layout dropped, strings -> S,
    numbers -> N, f-string parts -> F/S; names and operators kept (or names -> V)."""
    out = []
    try:
        toks = list(tokenize.generate_tokens(io.StringIO(text).readline))
    except (tokenize.TokenError, SyntaxError, IndentationError):
        return out
    skip = {tokenize.COMMENT, tokenize.NL, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT,
            tokenize.ENCODING, tokenize.ENDMARKER}
    fs = {getattr(tokenize, n) for n in ("FSTRING_START", "FSTRING_END", "TSTRING_START",
                                         "TSTRING_END") if hasattr(tokenize, n)}
    fm = {getattr(tokenize, n) for n in ("FSTRING_MIDDLE", "TSTRING_MIDDLE") if hasattr(tokenize, n)}
    for t in toks:
        if t.type in skip:
            continue
        if t.type == tokenize.STRING or t.type in fm:
            s = "S"
        elif t.type in fs:
            s = "F"
        elif t.type == tokenize.NUMBER:
            s = "N"
        elif t.type == tokenize.NAME and not keep_names:
            s = t.string if t.string in KEYWORDS else "V"
        else:
            s = t.string
        out.append((s, t.start[0]))
    return out


import keyword as _kw
KEYWORDS = set(_kw.kwlist) | set(getattr(_kw, "softkwlist", []))


def h64(s: str) -> int:
    return int.from_bytes(hashlib.blake2b(s.encode(), digest_size=8).digest(), "big")


def kgrams(toks: list[tuple[str, int]], k: int = K) -> list[tuple[int, int]]:
    """(hash, start line) for every k-gram."""
    return [(h64("\x1f".join(t for t, _ in toks[i:i + k])), toks[i][1])
            for i in range(len(toks) - k + 1)]


def winnow(grams: list[tuple[int, int]], w: int = W) -> list[tuple[int, int]]:
    """MOSS robust winnowing: in each window of w k-grams keep the minimum hash (rightmost on
    ties); record a fingerprint each time the selected position changes."""
    if not grams:
        return []
    if len(grams) <= w:
        i = min(range(len(grams)), key=lambda j: (grams[j][0], -j))
        return [grams[i]]
    out, last = [], -1
    for s in range(len(grams) - w + 1):
        win = range(s, s + w)
        i = min(win, key=lambda j: (grams[j][0], -j))
        if i != last:
            out.append(grams[i])
            last = i
    return out


_P = (1 << 61) - 1
_rng = random.Random(584)
_AB = [(_rng.randrange(1, _P), _rng.randrange(0, _P)) for _ in range(MINHASH_N)]


def minhash(hashes: set[int]) -> tuple[int, ...]:
    if not hashes:
        return tuple([_P] * MINHASH_N)
    return tuple(min((a * x + b) % _P for x in hashes) for a, b in _AB)


def mh_sim(a: tuple, b: tuple) -> float:
    return sum(1 for x, y in zip(a, b) if x == y) / MINHASH_N


def jaccard(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a or b else 0.0
