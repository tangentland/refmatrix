"""meas-loc (B): do the replay's earlier-bug pairs score higher on MinHash or fingerprint
similarity than random pairs; and what share of registry rows name a resolvable code site.

A bug's site is a set of functions, found in this order (pre-registered in #method):
  1. L578 sites in its text: `<sha>:<path>:<line>` -> the innermost function there.
  2. identifiers its text names (in backticks, or followed by `(`) that are a function's name or
     qualname in a src file its text names at its tree (at most 3 matches per identifier), or,
     with no named file holding it, the one function in src with that name.
  3. else the functions its fix commit changed, at the fix's first parent (restricted to the
     named files when any are named): a registry row's earliest non-merge commit whose message
     names it and touches src/refmatrix (else the earliest merge); a ch-bsd row's first sha in
     its evidence cell.
A bug's tree: a registry row's last first-parent commit on its Opened date; a ch-bsd row's
audited sha (the report id's hex), else its fix's parent.
Prints run-output-siblings.txt to stdout.
"""
from __future__ import annotations

import bisect
import json
import math
import random
import re
import sys
from functools import lru_cache

from common import (BASE, FUNC_T, REPO, SRC, git, jaccard, kgrams, mh_sim, minhash, norm_tokens,
                    parsed, py_files, winnow)

PAIRS = [  # (defect row, [earlier registry rows]) from plan36-replay #ranking-rows, prior kind registry
    ("31a-spec-r1-B1", ["bug-214"]), ("cah-r1-b-1", ["bug-103"]), ("cah-r1-b-2", ["bug-103"]),
    ("t02-r1-S3", ["bug-051"]), ("b318-r1-B1", ["bug-103", "bug-307"]), ("i1e-r1-B2", ["bug-253"]),
    ("h1c2-r1-B1", ["bug-387"]), ("0904-B2", ["bug-080"]), ("0902-r1-B1", ["bug-418"]),
    ("bug-285", ["bug-268"]), ("bug-208", ["bug-142"]), ("bug-199", ["bug-050"]),
    ("bug-253", ["bug-127"]), ("bug-563", ["bug-414"]), ("bug-565", ["bug-333"]),
    ("bug-575", ["bug-561"]), ("bug-634", ["bug-626"]), ("bug-649", ["bug-253"])]
NULL_N = 2000
SITE_RX = re.compile(r"`([0-9a-f]{7,40}):((?:src|tests|scripts|mod)/[^`:]+):(\d+)`")
PATH_RX = re.compile(r"(?<![\w/.])((?:[\w-]+/)*[\w-]+\.py)\b")
TICK_RX = re.compile(r"`([^`]+)`")
IDENT_RX = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*")
CALL_RX = re.compile(r"([A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*)\(")


def registry() -> dict[str, dict]:
    rows = {}
    for f in ("workflow/bug_registry.md", "workflow/finished/bugs.md"):
        t = open(REPO / f).read()
        for m in re.finditer(r"^### (bug-\d+) \{#bug-\d+\}\n(.*?)(?=^### |^## |\Z)", t, re.M | re.S):
            sec = m.group(2)
            g = lambda k: (re.search(rf"^- \*\*{k}:\*\*\s*(.*)$", sec, re.M) or [None, ""])[1]
            rows[m.group(1)] = {"id": m.group(1), "opened": g("Opened")[:10], "files": g("Files"),
                                "fix": g("Fix"), "text": sec}
    return rows


def bsd_rows() -> dict[str, dict]:
    out = {}
    for f in ("workflow/bullshit/CLOSED.md", "workflow/bullshit/OPEN.md"):
        for line in open(REPO / f):
            m = re.match(r"^\| (\S+) \|", line)
            if m:
                c = [x.strip() for x in line.strip().strip("|").split("|")]
                out[m.group(1)] = {"id": m.group(1), "text": line, "report": c[1],
                                   "finding": c[7], "evidence": c[9] if len(c) > 9 else ""}
    return out


@lru_cache(maxsize=None)
def commit_on(date: str) -> str | None:
    if not re.match(r"\d{4}-\d{2}-\d{2}$", date):
        return None
    s = git("rev-list", "--first-parent", "-1", f"--before={date} 23:59:59", BASE, ok=True).strip()
    return s or None


@lru_cache(maxsize=None)
def rev(s: str) -> str | None:
    out = git("rev-parse", "--verify", "-q", f"{s}^{{commit}}", ok=True).strip()
    return out or None


@lru_cache(maxsize=None)
def funcs_at(sha: str) -> dict:
    """(path, qualname) -> (start, end) for every function in src at sha."""
    out = {}
    for f in py_files(sha):
        p = parsed(sha, f)
        if p is None:
            continue
        for q, lst in p.scopes.items():
            for s in lst:
                if s["kind"] == "func":
                    out.setdefault((f, q), (s["start"], s["end"]))
    return out


def innermost_func(sha, path, line):
    p = parsed(sha, path)
    if p is None:
        return None
    best = None
    for q, lst in p.scopes.items():
        for s in lst:
            if s["kind"] == "func" and s["start"] <= line <= s["end"]:
                if best is None or s["end"] - s["start"] < best[1][1] - best[1][0]:
                    best = (q, (s["start"], s["end"]))
    return (path, best[0]) if best else None


def named_paths(text, sha):
    files = py_files(sha)
    out = set()
    for m in PATH_RX.finditer(text):
        p = m.group(1)
        hits = [f for f in files if f == p or f.endswith("/" + p)]
        if len(hits) == 1:
            out.add(hits[0])
    return out


def idents(text):
    ids = set()
    for m in TICK_RX.finditer(text):
        ids.update(IDENT_RX.findall(m.group(1)))
    ids.update(CALL_RX.findall(text))
    return {i for i in ids if len(i) >= 3}


def fix_funcs(fix: str, paths: set[str]):
    par = git("rev-parse", f"{fix}^1", ok=True).strip()
    if not par:
        return par, set()
    out = git("diff", "-U0", "--no-color", par, fix, "--", SRC, ok=True)
    found, cur = set(), None
    for ln in out.splitlines():
        if ln.startswith("--- "):
            cur = ln[6:] if ln.startswith("--- a/") else None
        elif ln.startswith("@@ ") and cur and cur.endswith(".py") and (not paths or cur in paths):
            m = re.match(r"@@ -(\d+)(?:,(\d+))?", ln)
            a, b = int(m.group(1)), int(m.group(2) or 1)
            for line in (range(a, a + b) if b > 0 else [a]):
                f = innermost_func(par, cur, line)
                if f:
                    found.add(f)
    return par, found


@lru_cache(maxsize=1)
def _bug_commits() -> dict:
    """bug id -> [(sha, is_merge)] newest first, for every commit touching src/refmatrix whose
    message names it (one `git log` instead of one per row; same rule as `--grep`)."""
    out = git("log", "--format=%x1e%H %P%x1f%B", BASE, "--", SRC)
    m: dict = {}
    for rec in out.split("\x1e")[1:]:
        head, _, body = rec.partition("\x1f")
        ids = head.split()
        for b in set(re.findall(r"bug-\d+(?!\d)", body)):
            m.setdefault(b, []).append((ids[0], len(ids) > 2))
    return m


def fix_commit(bid: str):
    cs = _bug_commits().get(bid, [])
    if not cs:
        return None
    nm = [c for c, merge in cs if not merge]
    return nm[-1] if nm else cs[-1][0]


def site_of(row: dict, kind: str) -> dict:
    """{'tier', 'tree', 'funcs': {(path, qual)}, 'paths'}"""
    text = row["text"]
    if kind == "registry":
        tree = commit_on(row["opened"]) or BASE
    else:
        m = re.search(r"-([0-9a-f]{7,40})\]\]", row["report"])
        tree = rev(m.group(1)) if m else None
    # 1. L578 sites
    fs, t1 = set(), None
    for m in SITE_RX.finditer(text):
        sha = rev(m.group(1))
        if sha and m.group(2).startswith(SRC) and m.group(2).endswith(".py"):
            f = innermost_func(sha, m.group(2), int(m.group(3)))
            if f:
                fs.add(f)
                t1 = sha
    if fs:
        return {"tier": "l578", "tree": t1, "funcs": fs, "paths": {f for f, _ in fs}}
    fix = None
    if kind != "registry":
        m = re.search(r"`([0-9a-f]{7,40})`", row["evidence"])
        fix = rev(m.group(1)) if m else None
        if tree is None and fix:
            tree = git("rev-parse", f"{fix}^1", ok=True).strip() or None
    tree = tree or BASE
    paths = named_paths(text, tree)
    # 2. named functions
    fa = funcs_at(tree)
    for i in idents(text):
        last = i.split(".")[-1]
        inp = [k for k in fa if k[0] in paths and (k[1] == i or k[1].split(".")[-1] == last)]
        if 0 < len(inp) <= 3:
            fs.update(inp)
            continue
        if not inp:
            anyw = [k for k in fa if k[1] == i or k[1].split(".")[-1] == last]
            if len(anyw) == 1 and len(last) >= 5:
                fs.update(anyw)
    if fs:
        return {"tier": "text", "tree": tree, "funcs": fs, "paths": paths}
    # 3. fix commit
    if kind == "registry":
        fix = fix_commit(row["id"])
    if fix:
        par, ff = fix_funcs(fix, paths)
        if not ff and paths:
            par, ff = fix_funcs(fix, set())
        if ff:
            return {"tier": "fix", "tree": par, "funcs": ff, "paths": paths}
    return {"tier": "path-only" if paths else "none", "tree": tree, "funcs": set(), "paths": paths}


@lru_cache(maxsize=4096)
def file_tokens(sha: str, path: str):
    return norm_tokens(parsed(sha, path).text)


@lru_cache(maxsize=4096)
def file_lines(sha: str, path: str):
    return [ln for _, ln in file_tokens(sha, path)]


@lru_cache(maxsize=None)
def feats(sha: str, path: str, qual: str):
    p = parsed(sha, path)
    s = next(x for x in p.scopes[qual] if x["kind"] == "func")
    ft = file_tokens(sha, path)
    lines = file_lines(sha, path)
    toks = ft[bisect.bisect_left(lines, s["start"]):bisect.bisect_right(lines, s["end"])]
    g = kgrams(toks)
    sh = frozenset(h for h, _ in g)
    fp = frozenset(h for h, _ in winnow(g))
    return sh, fp


@lru_cache(maxsize=None)
def mh(sha: str, path: str, qual: str):
    """The MinHash, computed only where a pair score needs it (ranks use the exact Jaccard)."""
    return minhash(set(feats(sha, path, qual)[0]))


def pair_scores(sa, sb):
    best = {"mh": 0.0, "jac": 0.0, "fp": 0.0}
    for fa in sa["funcs"]:
        for fb in sb["funcs"]:
            A, B = feats(sa["tree"], *fa), feats(sb["tree"], *fb)
            best["mh"] = max(best["mh"], mh_sim(mh(sa["tree"], *fa), mh(sb["tree"], *fb)))
            best["jac"] = max(best["jac"], jaccard(A[0], B[0]))
            best["fp"] = max(best["fp"], jaccard(A[1], B[1]))
    return best


def auc(pos, neg):
    """Mann-Whitney AUC (ties 0.5) with a Hanley-McNeil 95% interval."""
    n1, n2 = len(pos), len(neg)
    s = 0.0
    negs = sorted(neg)
    import bisect
    for x in pos:
        lo, hi = bisect.bisect_left(negs, x), bisect.bisect_right(negs, x)
        s += lo + 0.5 * (hi - lo)
    a = s / (n1 * n2)
    q1, q2 = a / (2 - a), 2 * a * a / (1 + a)
    se = math.sqrt(max(a * (1 - a) + (n1 - 1) * (q1 - a * a) + (n2 - 1) * (q2 - a * a), 0) / (n1 * n2))
    return a, max(0.0, a - 1.96 * se), min(1.0, a + 1.96 * se)


def main():
    reg, bsd = registry(), bsd_rows()
    sites = {}
    for bid, row in reg.items():
        sites[bid] = site_of(row, "registry")
    for did, _ in PAIRS:
        if not did.startswith("bug-"):
            sites[did] = site_of(bsd[did], "bsd")
    # ---- resolvability over the registry
    tiers = {}
    any_path = 0
    for bid in reg:
        tiers[sites[bid]["tier"]] = tiers.get(sites[bid]["tier"], 0) + 1
        if sites[bid]["paths"] or sites[bid]["tier"] == "l578":
            any_path += 1
    n = len(reg)
    print(f"# Registry rows: {n} (open {sum(1 for l in open(REPO / 'workflow/bug_registry.md') if l.startswith('### bug-'))}"
          f" + finished)")
    print(f"  site tier counts: {tiers}")
    own = tiers.get("l578", 0) + tiers.get("text", 0)
    print(f"  rows whose own text names a function in src: {own}/{n} = {own / n:.3f}")
    print(f"  rows with a function by text or fix commit: {own + tiers.get('fix', 0)}/{n} = "
          f"{(own + tiers.get('fix', 0)) / n:.3f}")
    print(f"  rows naming a src .py path that resolves (any tier): {any_path}/{n} = {any_path / n:.3f}")
    # ---- the pairs
    print("\n# The replay's earlier-bug pairs")
    print("| defect | tier | funcs | prior | tier | funcs | MinHash | exact Jaccard | fp Jaccard |")
    print("|---|---|---|---|---|---|---|---|---|")
    true_scores = []
    for did, priors in PAIRS:
        sd = sites[did]
        best, bp = None, None
        for pid in priors:
            sp = sites[pid]
            if not sd["funcs"] or not sp["funcs"]:
                continue
            sc = pair_scores(sd, sp)
            if best is None or sc["mh"] > best["mh"]:
                best, bp = sc, pid
        pid = bp or priors[0]
        sp = sites[pid]
        fmt = lambda s: ";".join(sorted(f"{p.split('/')[-1]}:{q}" for p, q in s["funcs"]))[:90] or "-"
        if best:
            true_scores.append((did, pid, best))
        print(f"| {did} | {sd['tier']} | {fmt(sd)} | {pid} | {sp['tier']} | {fmt(sp)} | "
              + (f"{best['mh']:.3f} | {best['jac']:.3f} | {best['fp']:.3f} |" if best else "- | - | - |"))
    print(f"\nscorable pairs: {len(true_scores)} of {len(PAIRS)}")
    # ---- nulls
    rng = random.Random("meas-loc:null")
    resolvable = sorted(b for b in reg if sites[b]["funcs"])
    true_set = {(d, p) for d, ps in PAIRS for p in ps} | {(p, d) for d, ps in PAIRS for p in ps}
    null_bug, null_same = [], []
    while len(null_bug) < NULL_N:
        a, b = rng.sample(resolvable, 2)
        if (a, b) in true_set:
            continue
        null_bug.append(pair_scores(sites[a], sites[b]))
    same = [(a, b) for i, a in enumerate(resolvable) for b in resolvable[i + 1:]
            if {f for f, _ in sites[a]["funcs"]} & {f for f, _ in sites[b]["funcs"]}
            and (a, b) not in true_set]
    for a, b in rng.sample(same, min(NULL_N, len(same))):
        null_same.append(pair_scores(sites[a], sites[b]))
    fb = sorted(funcs_at(BASE))
    null_fn = []
    for _ in range(NULL_N):
        x, y = rng.sample(fb, 2)
        A, B = feats(BASE, *x), feats(BASE, *y)
        null_fn.append({"mh": mh_sim(mh(BASE, *x), mh(BASE, *y)), "jac": jaccard(A[0], B[0]), "fp": jaccard(A[1], B[1])})
    print(f"\n# AUC of the {len(true_scores)} true pairs against each null (Hanley-McNeil 95%)")
    print(f"resolvable registry rows {len(resolvable)}; same-file pool {len(same)} pairs")
    print("| null | n | MinHash AUC | exact Jaccard AUC | fp Jaccard AUC | null median MinHash |")
    print("|---|---|---|---|---|---|")
    for name, nl in (("random bug pairs", null_bug), ("same-file bug pairs", null_same),
                     ("random function pairs (base)", null_fn)):
        cells = []
        for k in ("mh", "jac", "fp"):
            a, lo, hi = auc([s[k] for _, _, s in true_scores], [s[k] for s in nl])
            cells.append(f"{a:.3f} [{lo:.2f}, {hi:.2f}]")
        med = sorted(s["mh"] for s in nl)[len(nl) // 2]
        print(f"| {name} | {len(nl)} | " + " | ".join(cells) + f" | {med:.3f} |")
    tm = sorted(s["mh"] for _, _, s in true_scores)
    print(f"true pairs MinHash: median {tm[len(tm) // 2]:.3f}, min {tm[0]:.3f}, max {tm[-1]:.3f}")
    # ---- rank of the true sibling among all functions in src at the defect's tree
    print("\n# Rank of the prior's function among all src functions at the defect's tree "
          "(exact shingle Jaccard; fp Jaccard), and among the registry's resolvable rows (MinHash)")
    print("| defect | prior | corpus | rank (Jaccard) | rank (fp) | prior mapped | registry rank / rows |")
    print("|---|---|---|---|---|---|---|")
    ranks = []
    for did, pid, _ in true_scores:
        sd, sp = sites[did], sites[pid]
        T = sd["tree"]
        corpus = funcs_at(T)
        fa = funcs_at(T)
        tgt, mapped = set(), "same"
        for f, q in sp["funcs"]:
            if (f, q) in fa:
                tgt.add((T, f, q))
            else:
                alt = [k for k in fa if k[1] == q]
                if len(alt) == 1:
                    tgt.add((T,) + alt[0])
                    mapped = "moved"
                else:
                    tgt.add((sp["tree"], f, q))
                    mapped = "own"
        qf = [feats(T, *f) for f in sd["funcs"]]
        def score(key, ix):
            F = feats(*key)
            return max(jaccard(Q[ix], F[ix]) for Q in qf)
        rk = []
        for ix in (0, 1):
            ts = max(score(k, ix) for k in tgt)
            others = [k for k in corpus if (T,) + k not in tgt and k not in sd["funcs"]]
            rk.append(1 + sum(1 for k in others if score((T,) + k, ix) > ts))
        earlier = [b for b in resolvable if b != did and b not in [x for x in [pid]]]
        rs = pair_scores(sd, sp)["mh"]
        rr = 1 + sum(1 for b in earlier if pair_scores(sd, sites[b])["mh"] > rs)
        ranks.append((rk[0], rk[1], rr))
        print(f"| {did} | {pid} | {len(corpus)} | {rk[0]} | {rk[1]} | {mapped} | {rr} / {len(earlier) + 1} |")
    for i, nm in enumerate(("Jaccard", "fp", "registry MinHash")):
        v = sorted(r[i] for r in ranks)
        print(f"{nm}: median rank {v[len(v) // 2]}; top 1 {sum(x <= 1 for x in v)}, top 10 "
              f"{sum(x <= 10 for x in v)}, top 50 {sum(x <= 50 for x in v)} of {len(v)}")
    json.dump({b: {"tier": s["tier"], "tree": s["tree"], "funcs": sorted(map(list, s["funcs"]))}
               for b, s in sites.items()}, open("bug-sites.json", "w"), indent=0)


if __name__ == "__main__":
    main()
