"""rep-scope's file-level code graph arms (the lead's corrections `acd9b472`, `81336164`),
pre-registered in `plan36-lexical-graph-2026-12-08.md#prereg-file` before any of them ran.

Why: the user: "the call graph creates edges between files based on called class/functions/
methods ... or imports". The function-level call graph (G2, L, H) merged every definition of a
name into one node and gave a lesson no path to code. Here the code side is one node per `src`
file: A -> B for each distinct name A calls that B defines (weight the count), or when A
imports B (weight 1 with no call), read with `ast` at each cut.

Arms: L-file, H-file (lexical kNN + PPR, as lexical.py, with file nodes), G2-file and
G2f-file (G2's structural walk with the file graph; G2f-file joins each registry row to the
`src` files its Files cell names). Inputs as lexical.py's (R365_ROOT), read-only. Prints ids,
ranks, counts and bytes only.
"""
from __future__ import annotations

import ast
import json
import re
import subprocess
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import scipy.sparse as sp

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "plan36-replay-2026-12-07"))
sys.path.insert(0, str(HERE))
import replay as R  # noqa: E402
import arms as A  # noqa: E402
import graph as G  # noqa: E402
import lexical as LX  # noqa: E402

BUDGETS = R.BUDGETS


# ---------------------------------------------------------------- the file graph at a cut
_INFO: dict = {}
PARSE_FAIL: Counter = Counter()


def file_info(blob: str, path: str, src: str) -> dict:
    if blob not in _INFO:
        defs, calls, idents, imports = set(), [], [], []
        try:
            tree = ast.parse(src)
        except SyntaxError:
            PARSE_FAIL[path] += 1
            tree = None
        if tree is not None:
            for n in ast.walk(tree):
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    defs.add(n.name)
                    idents.append(n.name)
                elif isinstance(n, ast.Call):
                    f = n.func
                    name = f.id if isinstance(f, ast.Name) else (f.attr if isinstance(f, ast.Attribute) else None)
                    if name:
                        calls.append(name)
                        idents.append(name)
                elif isinstance(n, ast.Import):
                    imports += [(a.name, 0, None) for a in n.names]
                elif isinstance(n, ast.ImportFrom):
                    imports.append((n.module or "", n.level, [a.name for a in n.names]))
        _INFO[blob] = {"defs": defs, "calls": set(calls), "idents": idents, "imports": imports}
    return _INFO[blob]


def modname(path: str) -> str:
    m = path[len("src/"):-len(".py")].replace("/", ".")
    return m[:-len(".__init__")] if m.endswith(".__init__") else m


def file_graph(sha: str) -> dict:
    out = R.git("ls-tree", "-r", sha)
    pairs = []
    for line in out.splitlines():
        meta, path = line.split("\t", 1)
        _, typ, blob = meta.split()
        if typ == "blob" and path.startswith("src/") and path.endswith(".py"):
            pairs.append((blob, path))
    todo = [(b, p) for b, p in pairs if b not in _INFO]
    if todo:
        proc = subprocess.run(["git", "-C", str(R.REPO), "cat-file", "--batch"],
                              input="".join(f"{b}\n" for b, _ in todo).encode(), capture_output=True)
        data, pos = proc.stdout, 0
        for b, p in todo:
            hdr_end = data.index(b"\n", pos)
            size = int(data[pos:hdr_end].split()[2])
            body = data[hdr_end + 1: hdr_end + 1 + size].decode(errors="replace")
            pos = hdr_end + 1 + size + 1
            file_info(b, p, body)
    info = {p: _INFO[b] for b, p in pairs}
    mod2path = {modname(p): p for p in info}
    defs_by = defaultdict(set)
    for p, i in info.items():
        for d in i["defs"]:
            defs_by[d].add(p)
    cw, imp = Counter(), set()
    for a, i in info.items():
        for n in i["calls"]:
            for b in defs_by.get(n, ()):
                if b != a:
                    cw[(a, b)] += 1
        pkg = modname(a) if a.endswith("__init__.py") else modname(a).rpartition(".")[0]
        for mod, level, names in i["imports"]:
            if level:
                parts = pkg.split(".")
                base = ".".join(parts[:len(parts) - (level - 1)]) if level - 1 else pkg
                base = f"{base}.{mod}" if mod else base
            else:
                base = mod
            targets = [base] + [f"{base}.{n}" for n in (names or [])]
            for t in targets:
                b = mod2path.get(t)
                if b and b != a:
                    imp.add((a, b))
    kinds = Counter()
    w = {}
    for e in set(cw) | imp:
        c, i = cw.get(e, 0), e in imp
        kinds["both" if c and i else ("calls" if c else "imports")] += 1
        w[e] = c if c else 1
    und = defaultdict(float)
    for (a, b), x in w.items():
        und[tuple(sorted((a, b)))] += x
    adj = defaultdict(list)
    for (a, b) in und:
        adj[f"file:{a}"].append(f"file:{b}")
        adj[f"file:{b}"].append(f"file:{a}")
    return {"info": info, "kinds": kinds, "und": und, "adj": adj}


# ---------------------------------------------------------------- the cut's lexical graph, file nodes
def build_cut(sha: str, cut_date: str, pool: list[dict]):
    pairs = G.tree_blobs(sha)
    recs = [(p, rec) for p, rec in G.blob_records(pairs) if rec]
    blob_of = {p: b for b, p in pairs}
    G.memory_records(cut_date)
    mem_recs = [(f, rec) for f, (created, rec) in G._MEM_REC.items() if created < cut_date]
    g = G.Gmd([r for _, r in recs] + [r for _, r in mem_recs])
    inv = {}
    for it in pool:
        for n in G.item_nodes(it, g):
            inv[n] = it["key"]
    names = [it["key"] for it in pool]
    texts = [it["doc"] for it in pool]
    gtext = {}
    for p, rec in recs:
        f = G.BLOBS / blob_of[p] / Path(p).name
        gtext[rec["doc"]] = (rec, LX.node_texts(f.read_text(errors="replace")))
    for f, rec in mem_recs:
        gtext.setdefault(rec["doc"], (rec, LX.node_texts(f.read_text(errors="replace"))))
    for d, (rec, nt) in gtext.items():
        for a in [""] + [x for x in sorted(set(rec["anchors"]) | set(rec["rows"])) if x != rec["h1"]]:
            n = d if not a else f"{d}#{a}"
            if n in inv or a not in nt:
                continue
            names.append("g:" + n)
            texts.append(nt[a])
    fg = file_graph(sha)
    for p in sorted(fg["info"]):
        names.append(f"file:{p}")
        texts.append(" ".join(fg["info"][p]["idents"]))
    lex = LX.Lex(names, texts)
    ids = dict(lex.index)

    def nid(x: str) -> int:
        k = inv.get(x) or (x if x.startswith("file:") else "g:" + x)
        if k not in ids:
            ids[k] = len(ids)
        return ids[k]

    si, sj, sw = [], [], []
    for u, vs in g.adj.items():
        for v in vs:
            a, b = nid(u), nid(v)
            if a != b:
                si.append(a)
                sj.append(b)
                sw.append(1.0)
    gi = len(si)
    fi, fj, fw = [], [], []
    for (a, b), x in fg["und"].items():
        ia, ib = nid(f"file:{a}"), nid(f"file:{b}")
        fi += [ia, ib]
        fj += [ib, ia]
        fw += [x, x]
    n_all = len(ids)
    Wg = sp.csr_matrix((sw, (si, sj)), shape=(n_all, n_all))
    Wg.data[:] = 1.0
    Wf = sp.csr_matrix((fw, (fi, fj)), shape=(n_all, n_all))
    Wf1 = Wf.copy()
    Wf1.data[:] = 1.0
    Wl = lex.W
    if n_all > Wl.shape[0]:
        Wl = sp.bmat([[Wl, None], [None, sp.csr_matrix((n_all - Wl.shape[0], n_all - Wl.shape[0]))]],
                     format="csr")
    return {"lex": lex, "g": g, "inv": inv, "ids": ids, "fg": fg, "n_lex": len(names), "n_all": n_all,
            "Wh": (Wl + Wg + Wf).tocsr(), "Wh1": (Wl + Wg + Wf1).tocsr(), "n_pool": len(pool),
            "gmd_entries": gi}


ARMS = ("B0", "S", "L-file", "H-file", "G2-file", "G2f-file", "G2-file-h3", "G2f-file-h3",
        "L-file-split", "H-file-split", "H-file-w1")
RULE = ("L-file", "H-file", "G2-file", "G2f-file")


def files_cell_edges(sha: str, files: set[str]):
    """G2f-file: registry row node <-> each `src` file its Files cell names, at the cut."""
    adj, rows_with = defaultdict(list), set()
    for path, doc in (("workflow/bug_registry.md", "bug_registry"), ("workflow/finished/bugs.md", "finished-bugs")):
        for d in R.registry_rows(R.show(sha, path) or ""):
            for p in R.paths_in(d["files"]):
                if p in files:
                    rn = f"{doc}#{d['id']}"
                    adj[rn].append(f"file:{p}")
                    adj[f"file:{p}"].append(rn)
                    rows_with.add(d["id"])
    return adj, rows_with


def main():
    t_start = time.time()
    reports = R.load_reports()
    mem_items = R.load_memory_items()
    gists = {k: g for k, g in R.tsv("prior_gists.tsv")}
    rows = R.tsv("rows.tsv")
    ref_arms = {r["id"]: r for r in json.load(open(R.ROOT / "arms-results.json"))["rows"]}
    repo_cache, cut_cache, results, diag = {}, {}, [], {}
    # rep-scope A3 (memory, no result changes): as lexical.py, authors run grouped by their cut
    # and a cut's graph is freed after its last author.
    jobs = []
    for ri, r in enumerate(rows):
        authors = (r + [""] * 6)[3]
        for ai, name in enumerate([a for a in authors.split(",") if a]):
            info = R.author_info(name)
            if not info or not info["ts"]:
                continue
            sha = R.commit_at(info["ts"])
            cut_date = datetime.fromtimestamp(info["ts"], timezone.utc).strftime("%Y-%m-%d")
            jobs.append((cut_date, sha, ri, ai, name, info))
    jobs.sort(key=lambda j: j[:4])

    def finalize(ck):
        """The cut's degrees, hubs and bridge, then its graph is dropped."""
        c = cut_cache.pop(ck)
        lex = c["lex"]
        deg = np.diff(lex.W.indptr)
        Wh = c["Wh"]
        dh = np.diff(Wh.indptr) + np.diff(Wh.T.tocsr().indptr)
        names_all = {v: k for k, v in c["ids"].items()}
        bridge = sum(1 for i in range(c["n_pool"]) if any(lex.names[j].startswith("file:") for j in lex.W[i].indices))
        fdeg = Counter()
        for (a, b) in c["fg"]["und"]:
            fdeg[a] += 1
            fdeg[b] += 1
        fv = [fdeg.get(p, 0) for p in c["fg"]["info"]]
        diag[ck].update({
            "L_deg": [int(np.median(deg)), int(np.percentile(deg, 99)), int(deg.max())],
            "L_hubs": [(lex.names[i], int(deg[i])) for i in np.argsort(-deg)[:10]],
            "H_deg": [int(np.median(dh)), int(np.percentile(dh, 99)), int(dh.max())],
            "H_hubs": [(names_all[i], int(dh[i])) for i in np.argsort(-dh)[:10]],
            "F_deg": [int(np.median(fv)), int(np.percentile(fv, 99)), int(max(fv))],
            "F_hubs": fdeg.most_common(10), "bridge": bridge, "pool": c["n_pool"]})
    arows = {}
    for cut_date, sha, ri, ai, name, info in jobs:
        rid, source, cls, authors, priors = (rows[ri] + [""] * 6)[:5]
        pool_priors = [p for p in priors.split("|") if p and not p.startswith("NOPOOL:")]
        for old in [k for k in cut_cache if k != (sha, cut_date)]:
            finalize(old)
        if sha not in repo_cache:
            repo_cache[sha] = R.load_repo_items(sha)
        pool = [dict(it) for it in mem_items if it["created"] < cut_date] + \
               [dict(it) for it in repo_cache[sha]
                if it["created"] < cut_date or it["created"] == "0000-00-00"]
        for it in pool:
            sight = set()
            for a in it["alias"]:
                sight |= {n for d, n in reports.get(a.lower(), ()) if d < cut_date}
            it["strength"] = it.get("seen", 1) if it["kind"] == "registry" else 1 + len(sight)
            it["areas"] = R.areas_in(it["text"])
            if it["key"] in gists:
                it["gist"] = gists[it["key"]]
            src = it.get("src", it["text"])
            it["doc"] = it["gist"] + " " + src.encode()[:600].decode(errors="ignore")
        keys = {it["key"]: it for it in pool}
        if not any(p in keys for p in pool_priors):
            continue
        ck = (sha, cut_date)
        if ck not in cut_cache:
            c = cut_cache[ck] = build_cut(sha, cut_date, pool)
            fadj, rows_with = files_cell_edges(sha, set(c["fg"]["info"]))
            c["fadj"] = fadj
            d = {"cut": cut_date, "files": len(c["fg"]["info"]), "kinds": dict(c["fg"]["kinds"]),
                 "file_pairs": len(c["fg"]["und"]), "n_lex": c["n_lex"], "n_all": c["n_all"],
                 "cell_rows": len(rows_with), "cell_edges": sum(len(v) for k, v in fadj.items()
                                                                 if not k.startswith("file:")),
                 "t_knn": round(c["lex"].t_knn, 1)}
            diag[ck] = d
            print(f"cut {cut_date} {sha[:8]}: {d}", file=sys.stderr)
        c = cut_cache[ck]
        lex, g = c["lex"], c["g"]
        by_strength = sorted(pool, key=lambda it: (-it["strength"], it["key"]))
        areas_c, _ = R.cue(name, info, True)
        sc = []
        for it in pool:
            ov = len(it["areas"] & areas_c)
            if ov or not it["areas"]:
                sc.append((0 if ov else 1, -it["strength"], -ov, it["key"], it))
        orders = {"B0": by_strength, "S": [x[4] for x in sorted(sc, key=lambda x: x[:4])]}
        cfiles, ctext = R.cue_full(name, info)
        fseeds = sorted(f"file:{p}" for p in cfiles if p in c["fg"]["info"])
        # L-file, H-file: PPR from the cue node and the cue's src files
        cv = lex.cue_vec(ctext)
        cue_edges = {}
        if cv is not None:
            sims = np.asarray((cv @ lex.X.T).todense()).ravel()
            for j in np.argsort(-sims)[:LX.K]:
                if sims[j] > 0:
                    cue_edges[int(j)] = float(sims[j])
        pool_idx = {it["key"]: c["ids"][it["key"]] for it in pool}
        arow = {"name": name, "cut": cut_date, "sha": sha[:8], "v": {}, "pool": len(pool),
                "seeds": {"files": len(fseeds), "cue_edges": len(cue_edges)}, "ceiling": {}, "scope": {}}
        for label, Wbase, split in (("L-file", lex.W, False), ("H-file", c["Wh"], False),
                                    ("L-file-split", lex.W, True), ("H-file-split", c["Wh"], True),
                                    ("H-file-w1", c["Wh1"], False)):
            W = LX.with_cue(Wbase, cue_edges)
            cue_i = W.shape[0] - 1
            fs = [c["ids"][f] for f in fseeds]
            if split and fs:
                seeds = {cue_i: 0.5}
                for i in fs:
                    seeds[i] = seeds.get(i, 0.0) + 0.5 / len(fs)
            else:
                seeds = {i: 1.0 for i in [cue_i] + fs}
            pr = LX.ppr(W, seeds)
            orders[label] = sorted(pool, key=lambda it: (-pr[pool_idx[it["key"]]], -it["strength"], it["key"]))
            if label in ("L-file", "H-file"):
                m2 = LX.hops_within(W, list(seeds), 2)
                arow["ceiling"][label] = {"items": int(sum(m2[pool_idx[k]] for k in keys)),
                                          "prior": any(m2[pool_idx[p]] for p in pool_priors if p in pool_idx)}
        # G2-file, G2f-file: G2's walk with the file graph as the code side
        seeds_doc = set()
        own = G.show_brief(name, sha)
        if own:
            rec = G.parse_text(own, f"workflow/agents/{name}.md", sha)
            if rec:
                seeds_doc.add(rec["doc"])
                for _, _, tdoc, _ in rec["rel"]:
                    seeds_doc |= G.spec_docs(g, tdoc)
                for _, tdoc, _ in rec["wl"]:
                    seeds_doc |= G.spec_docs(g, tdoc)
        for p in G.hop_specs(name, info, sha):
            if p in g.path_doc:
                seeds_doc.add(g.path_doc[p])
        for m in re.finditer(r"\[\[([^\]#|]+)(?:#[^\]|]*)?\]\]", info["prompt"]):
            seeds_doc |= G.spec_docs(g, m.group(1))
        seeds = seeds_doc | set(fseeds)
        inodes = {it["key"]: G.item_nodes(it, g) for it in pool}
        fga = c["fg"]["adj"]
        for label, cell in (("G2-file", False), ("G2f-file", True)):
            def nb(u, cell=cell):
                out = list(g.adj.get(u, [])) + fga.get(u, [])
                if cell:
                    out += c["fadj"].get(u, [])
                return out
            dist, counts = G.walk(seeds, nb, 3)
            for H, lab in ((2, label), (3, f"{label}-h3")):
                cand = []
                for it in pool:
                    ds = [dist[n] for n in inodes[it["key"]] if n in dist]
                    if ds and min(ds) <= H:
                        cand.append((-G.path_score(inodes[it["key"]], counts, H), -it["strength"], it["key"], it))
                orders[lab] = [x[3] for x in sorted(cand, key=lambda x: x[:3])]
            arow["scope"][label] = [sum(1 for it in pool if any(dist.get(n, 9) <= h for n in inodes[it["key"]]))
                                    for h in (1, 2, 3)]
        for arm in ARMS:
            for b in BUDGETS:
                inblock, used = A.fill(orders[arm], b)
                rank = {it["key"]: i + 1 for i, it in enumerate(orders[arm])}
                ks = {it["key"] for it in inblock}
                arow["v"][f"{arm}-{b}"] = {"hit": [p for p in pool_priors if p in ks], "bytes": used,
                                           "rank": {p: rank.get(p) for p in pool_priors}}
        ra = next(a for a in ref_arms[rid]["authors"] if a.get("name") == name and a.get("inpool"))
        for b in BUDGETS:
            for arm in ("B0", "S"):
                mine, other = arow["v"][f"{arm}-{b}"], ra["v"][f"{arm}-{b}"]
                if sorted(mine["hit"]) != sorted(other["hit"]) or mine["bytes"] != other["bytes"]:
                    raise SystemExit(f"{arm} differs from arms.py: {rid} {name} {b}")
        arows[(ri, ai)] = arow
    for old in list(cut_cache):
        finalize(old)
    for ri, r in enumerate(rows):
        rid, source, cls, authors, priors = (r + [""] * 6)[:5]
        names = [a for a in authors.split(",") if a]
        auths = [arows[(ri, ai)] for ai in range(len(names)) if (ri, ai) in arows]
        if auths:
            results.append({"id": rid, "class": cls, "authors": auths})
    prev = {}
    for fname, arms in (("lexical-results.json", ("L", "H")), ("graph-results.json", ("G2", "G2f"))):
        for rr in json.load(open(R.ROOT / fname))["rows"]:
            for arm in arms:
                for b in BUDGETS:
                    if any(a["v"][f"{arm}-{b}"]["hit"] for a in rr["authors"]):
                        prev.setdefault((arm, b), set()).add(rr["id"])
    diag = {f"{k[0]}|{k[1]}": v for k, v in diag.items()}
    json.dump({"rows": results, "diag": diag}, open(R.ROOT / "filegraph-results.json", "w"), indent=1, default=list)
    report(results, diag, prev)
    print(f"elapsed {time.time() - t_start:.0f}s", file=sys.stderr)


def report(results, diag, prev):
    def reached(row, arm, b):
        return any(a["v"][f"{arm}-{b}"]["hit"] for a in row["authors"])

    def rset(arm, b):
        if arm in ("L", "H", "G2", "G2f"):
            return prev.get((arm, b), set())
        return {r["id"] for r in results if reached(r, arm, b)}

    def best_rank(row, arm):
        rs = [x for a in row["authors"] for x in a["v"][f"{arm}-4096"]["rank"].values() if x]
        return min(rs) if rs else None

    n = len(results)
    print(f"in-pool rows: {n}; B0 and S equal arms.py's for every author and budget: yes")
    print()
    print("== reach per arm (Wilson 95%); -split, -w1 and -h3 are outside the rule")
    for arm in ARMS:
        cells = []
        for b in BUDGETS:
            k = sum(reached(r, arm, b) for r in results)
            lo, hi = R.wilson(k, n)
            cells.append(f"{b // 1024}K {k}/{n} [{lo:.2f},{hi:.2f}]")
        ret = [sum(reached(r, arm, b) for r in results if r["class"] == "retrieval-miss") for b in BUDGETS]
        sal = [sum(reached(r, arm, b) for r in results if r["class"] == "salience-miss") for b in BUDGETS]
        ranks = sorted(best_rank(r, arm) or 10**6 for r in results)
        print(f"  {arm:12s} " + "; ".join(cells) + f"; retrieval {'/'.join(map(str, ret))}, salience "
              f"{'/'.join(map(str, sal))}; prior rank median {ranks[n // 2] if ranks[n // 2] < 10**6 else '-'}, "
              f"in scope {sum(x < 10**6 for x in ranks)}")
    print()
    print("== pairs: both / first only / second only; exact McNemar two-sided p")
    pairs = [("B0", a) for a in RULE + ("L-file-split", "H-file-split", "H-file-w1", "G2-file-h3", "G2f-file-h3")] + \
            [("L", "L-file"), ("H", "H-file"), ("G2", "G2-file"), ("G2", "G2f-file"), ("G2-file", "G2f-file")] + \
            [("S", a) for a in RULE]
    for a1, a2 in pairs:
        for b in BUDGETS:
            x, y = rset(a1, b), rset(a2, b)
            print(f"  {a1} vs {a2} {b // 1024}K: both {len(x & y)}, {a1} only {len(x - y)}, {a2} only "
                  f"{len(y - x)}; p = {A.mcnemar(len(x - y), len(y - x)):.4f}")
            if (x ^ y) and b != 1024:
                print(f"    {a1} only: {sorted(x - y)}; {a2} only: {sorted(y - x)}")
    print()
    print("== reached rows at 2K / 4K")
    for arm in ARMS[2:]:
        for b in (2048, 4096):
            print(f"  {arm} {b // 1024}K: {sorted(r['id'] for r in results if reached(r, arm, b))}")
    print()
    blocks = {a["name"]: a for r in results for a in r["authors"]}
    pct = G.pct
    print(f"== ceiling, scope and seeds ({len(blocks)} author blocks; pool median "
          f"{pct([a['pool'] for a in blocks.values()], 0.5)})")
    for lab in ("L-file", "H-file"):
        ce = [a["ceiling"][lab] for a in blocks.values()]
        rowsp = sum(any(a["ceiling"][lab]["prior"] for a in r["authors"]) for r in results)
        print(f"  {lab}: pool items within 2 hops of the seeds, median {pct([x['items'] for x in ce], 0.5)} "
              f"(max {max(x['items'] for x in ce)}); rows whose prior is within 2 hops: {rowsp}/{n}")
    for lab in ("G2-file", "G2f-file"):
        cols = list(zip(*[a["scope"][lab] for a in blocks.values()]))
        print(f"  {lab} scope: " + "; ".join(f"{h} hop {pct(cc, 0.5)} / {max(cc)}" for h, cc in zip((1, 2, 3), cols)))
    sd = [a["seeds"] for a in blocks.values()]
    print(f"  file seeds median {pct([s['files'] for s in sd], 0.5)} (max {max(s['files'] for s in sd)}); "
          f"blocks with no file seed {sum(s['files'] == 0 for s in sd)}")
    print()
    print("== per cut: src files, file-graph edges by kind (directed pairs), undirected pairs, Files-cell rows; "
          "degree L-file, H-file (in+out), file graph [median, p99, max]; bridge (pool items with a lexical edge to a file)")
    for ck, d in sorted(diag.items(), key=lambda x: x[1]["cut"]):
        print(f"  {d['cut']} {ck[:8]} files {d['files']}, kinds {d['kinds']}, pairs {d['file_pairs']}, "
              f"cell rows {d['cell_rows']}; deg L {d['L_deg']}, H {d['H_deg']}, F {d['F_deg']}; "
              f"bridge {d['bridge']} of {d['pool']}")
    last = max(diag, key=lambda s: (diag[s]["cut"], diag[s]["n_lex"]))
    d = diag[last]
    print(f"  top hubs at {d['cut']}: file graph {d['F_hubs']}")
    print(f"    L-file {d['L_hubs']}")
    print(f"    H-file {d['H_hubs']}")
    br = sorted(x["bridge"] / x["pool"] for x in diag.values())
    print(f"  bridge share over cuts {br[0]:.0%}-{br[-1]:.0%}")
    if PARSE_FAIL:
        print(f"  src files that did not parse: {sum(PARSE_FAIL.values())}")
    print()
    print("== per row: class | B0 | S | L-file | H-file | G2-file | G2f-file (1/2/4K) | prior rank L-file / H-file / G2f-file")
    for r in results:
        bits = {arm: "".join("1" if reached(r, arm, b) else "0" for b in BUDGETS) for arm in ARMS}
        print(f"  {r['id']} | {r['class'][:3]} | {bits['B0']} | {bits['S']} | {bits['L-file']} | {bits['H-file']} | "
              f"{bits['G2-file']} | {bits['G2f-file']} | {best_rank(r, 'L-file')} / {best_rank(r, 'H-file')} / "
              f"{best_rank(r, 'G2f-file')}")


if __name__ == "__main__":
    main()
