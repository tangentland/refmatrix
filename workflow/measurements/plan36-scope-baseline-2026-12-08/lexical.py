"""rep-scope's lexical arms (the lead's A2, 2026-12-08), pre-registered in
`plan36-lexical-graph-2026-12-08.md#prereg` before any of them ran.

Why: on the 46-row replay no scope beat the unscoped strength block B0, and A5 found that BM25
relevance reaches a different set of priors (registry rows) than strength order does
(cross-cutting lessons). The structural graph G2 had no bridge from a lesson to code. These
arms ask whether term weights do better: BM25 over the whole pool (R1u), the split block (SP,
A5's post-hoc 19 of 46 as a pre-registered run), a lexical kNN graph (L) ranked by personalised
PageRank from the cue, and its union with G2's structural edges (H).

Imports replay.py, ranking.py, arms.py and graph.py; inputs as theirs (R365_ROOT), read-only.
Prints ids, ranks, counts and bytes only.
"""
from __future__ import annotations

import ast
import json
import math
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
import ranking as RK  # noqa: E402
import arms as A  # noqa: E402
import graph as G  # noqa: E402

BUDGETS = R.BUDGETS
K = 8                 # neighbours kept per node (fixed before running)
DAMPING = 0.85        # PPR continuation probability
ITERS = 50            # PPR power iterations
TEXT_CAP = 600        # bytes of a node's own text after its label (A5's item text cap)
FN_CAP = 1200         # bytes of a merged function node's text
CODE_ROOTS = ("src/", "tests/", "scripts/", "tools/")
IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
SPLIT = re.compile(r"_+|(?<=[a-z0-9])(?=[A-Z])")


# ---------------------------------------------------------------- tokens and texts
def tokens(text: str) -> list[str]:
    """A5's tokens plus identifier parts: a snake_case or CamelCase name is kept whole (A5's
    tokens already hold it, lowercased) and each part of it is added."""
    out = RK.tokens(text)
    for m in IDENT.finditer(text):
        w = m.group(0)
        core = w.strip("_")
        if "_" in core or re.search(r"[a-z0-9][A-Z]", core):
            for p in SPLIT.split(core):
                p = p.lower()
                if len(p) >= 3 and p not in RK.STOP and p != core.lower():
                    out.append(p)
    return out


def capb(s: str, n: int) -> str:
    return s.encode()[:n].decode(errors="ignore")


def node_texts(text: str) -> dict[str, str]:
    """anchor ("" = the doc) -> label + the first TEXT_CAP bytes of the node's own text: a doc
    its title and the body before its first H2; a heading anchor its heading and section; an
    inline anchor its block; a registry table row `| bug-N |` its row."""
    lines = text.splitlines()
    start = 0
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                start = i + 1
                break
    title = R.fm(text, "title") or ""
    out, fence = {}, False
    heads = []
    for i in range(start, len(lines)):
        s = lines[i]
        if s.lstrip().startswith("```"):
            fence = not fence
        elif not fence and re.match(r"^#{1,6}\s", s):
            heads.append(i)
    clean = lambda ls: G.ANCHOR.sub("", " ".join(x.strip() for x in ls)).strip()
    first_h2 = next((i for i in heads if lines[i].startswith("## ")), len(lines))
    out[""] = f"{title} " + capb(clean(lines[start:first_h2]), TEXT_CAP)
    for j, i in enumerate(heads):
        a = re.search(r"\{#([^}\s]+)\}\s*$", lines[i])
        if a:
            end = heads[j + 1] if j + 1 < len(heads) else len(lines)
            label = G.ANCHOR.sub("", lines[i].lstrip("#")).strip()
            out[a.group(1)] = f"{label} " + capb(clean(lines[i + 1:end]), TEXT_CAP)
    # blocks with inline anchors, and registry table rows
    block, fence = [], False

    def flush():
        if block:
            t = " ".join(lines[k] for k in block)
            body = capb(clean([lines[k] for k in block]), TEXT_CAP)
            for a in G.ANCHOR.findall(t):
                out.setdefault(a, body)
            row = re.match(r"^\|\s*(bug-\d+)\s*\|", lines[block[0]])
            if row:
                out.setdefault(row.group(1), body)
            block.clear()

    for i in range(start, len(lines)):
        s = lines[i]
        if s.lstrip().startswith("```"):
            flush()
            fence = not fence
            continue
        if fence or re.match(r"^#{1,6}\s", s) or not s.strip():
            flush()
            continue
        if s.startswith("|") or re.match(r"^\s*(?:[-*+]|\d+\.)\s", s):
            flush()
            block.append(i)
            if s.startswith("|"):
                flush()
            continue
        block.append(i)
    flush()
    return out


# ---------------------------------------------------------------- code functions at the cut
_FN_BLOB: dict = {}


def fn_defs(blob: str, path: str, src: str):
    if blob not in _FN_BLOB:
        defs = []
        try:
            tree = ast.parse(src)
        except SyntaxError:
            FN_FAIL[path] += 1
            tree = None

        def visit(node, prefix):
            for ch in ast.iter_child_nodes(node):
                if isinstance(ch, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    q = f"{prefix}{ch.name}"
                    seg = ast.get_source_segment(src, ch) or ""
                    defs.append((q, ch.name, capb(seg, TEXT_CAP)))
                    visit(ch, q + ".")
                elif isinstance(ch, ast.ClassDef):
                    visit(ch, f"{prefix}{ch.name}.")
        if tree is not None:
            visit(tree, "")
        _FN_BLOB[blob] = defs
    return _FN_BLOB[blob]


FN_FAIL: Counter = Counter()


def functions_at(sha: str):
    """{fn:<canon name>: text}, {path: {canon names}} for the .py files under CODE_ROOTS."""
    out = R.git("ls-tree", "-r", sha)
    pairs = []
    for line in out.splitlines():
        meta, path = line.split("\t", 1)
        _, typ, blob = meta.split()
        if typ == "blob" and path.endswith(".py") and path.startswith(CODE_ROOTS):
            pairs.append((blob, path))
    todo = [(b, p) for b, p in pairs if b not in _FN_BLOB]
    if todo:
        proc = subprocess.run(["git", "-C", str(R.REPO), "cat-file", "--batch"],
                              input="".join(f"{b}\n" for b, _ in todo).encode(), capture_output=True)
        data, pos = proc.stdout, 0
        for b, p in todo:
            hdr_end = data.index(b"\n", pos)
            size = int(data[pos:hdr_end].split()[2])
            body = data[hdr_end + 1: hdr_end + 1 + size].decode(errors="replace")
            pos = hdr_end + 1 + size + 1
            fn_defs(b, p, body)
    per = defaultdict(list)
    defined_in = defaultdict(set)
    for b, p in sorted(pairs, key=lambda x: x[1]):
        for q, name, seg in _FN_BLOB[b]:
            c = RK.canon(name)
            per[c].append(f"{p}::{q} {seg}")
            defined_in[p].add(c)
    return {f"fn:{c}": capb(" ".join(ts), FN_CAP) for c, ts in per.items()}, defined_in


# ---------------------------------------------------------------- the lexical graph at a cut
class Lex:
    def __init__(self, names: list[str], texts: list[str]):
        t0 = time.time()
        self.names = names
        self.index = {n: i for i, n in enumerate(names)}
        vocab, rows, cols, vals = {}, [], [], []
        df = Counter()
        toks = []
        for i, t in enumerate(texts):
            c = Counter(tokens(t))
            toks.append(c)
            df.update(c.keys())
        N = len(names)
        self.idf = {w: math.log((1 + N) / (1 + d)) + 1.0 for w, d in df.items()}
        for w in df:
            vocab[w] = len(vocab)
        self.vocab = vocab
        for i, c in enumerate(toks):
            for w, f in c.items():
                rows.append(i)
                cols.append(vocab[w])
                vals.append(f * self.idf[w])
        X = sp.csr_matrix((np.array(vals, dtype=np.float32), (rows, cols)), shape=(N, len(vocab)))
        norms = np.sqrt(np.asarray(X.multiply(X).sum(axis=1)).ravel())
        norms[norms == 0] = 1.0
        self.X = sp.diags(1.0 / norms).dot(X).tocsr().astype(np.float32)
        self.t_vec = time.time() - t0
        t0 = time.time()
        XT = self.X.T.tocsr()
        ei, ej, ew = [], [], []
        CH = 1000
        for i0 in range(0, N, CH):
            S = (self.X[i0:i0 + CH] @ XT).toarray()
            for r in range(S.shape[0]):
                S[r, i0 + r] = -1.0
            kk = min(K, N - 1)
            top = np.argpartition(-S, kk, axis=1)[:, :kk]
            for r in range(S.shape[0]):
                for j in top[r]:
                    w = S[r, j]
                    if w > 0:
                        ei.append(i0 + r)
                        ej.append(int(j))
                        ew.append(float(w))
        W = sp.csr_matrix((ew, (ei, ej)), shape=(N, N))
        self.W = W.maximum(W.T).tocsr()  # kept if either end chose it; weight the cosine
        self.t_knn = time.time() - t0

    def cue_vec(self, text: str):
        c = Counter(t for t in tokens(text) if t in self.vocab)
        if not c:
            return None
        cols = [self.vocab[w] for w in c]
        vals = np.array([f * self.idf[w] for w, f in c.items()], dtype=np.float32)
        v = sp.csr_matrix((vals, ([0] * len(cols), cols)), shape=(1, len(self.vocab)))
        n = math.sqrt(float(v.multiply(v).sum()))
        return v / n if n else None


def with_cue(W: sp.csr_matrix, cue_edges: dict[int, float]) -> sp.csr_matrix:
    """W plus one node (the cue, index N) joined both ways to its top K by cosine."""
    N = W.shape[0]
    idx = list(cue_edges)
    col = sp.csr_matrix((list(cue_edges.values()), (idx, [0] * len(idx))), shape=(N, 1))
    return sp.bmat([[W, col], [col.T, None]], format="csr")


def ppr(W: sp.csr_matrix, seeds: dict[int, float]) -> np.ndarray:
    """Personalised PageRank by power iteration: r <- (1-d) s + d (P^T r + dangling mass s)."""
    n = W.shape[0]
    out = np.asarray(W.sum(axis=1)).ravel()
    inv = np.zeros(n)
    inv[out > 0] = 1.0 / out[out > 0]
    PT = (sp.diags(inv) @ W).T.tocsr()
    s = np.zeros(n)
    tot = sum(seeds.values())
    for i, w in seeds.items():
        s[i] += w / tot
    r = s.copy()
    dangling = out == 0
    for _ in range(ITERS):
        r = (1 - DAMPING) * s + DAMPING * (PT @ r + r[dangling].sum() * s)
    return r


def hops_within(W: sp.csr_matrix, seeds: list[int], h: int) -> np.ndarray:
    """Boolean mask of nodes within h unweighted hops (out-edges) of the seeds."""
    n = W.shape[0]
    B = (W > 0).astype(np.int32).T.tocsr()
    m = np.zeros(n, dtype=bool)
    m[seeds] = True
    cur = m.copy()
    for _ in range(h):
        cur = (B @ cur.astype(np.int32)) > 0
        m |= cur
    return m


# ---------------------------------------------------------------- orders and fills
def bm25_order(pool: list[dict], keys: set[str], cue_text: str) -> list[dict]:
    """ranking.py's R1a, verbatim in effect: IDF over the whole pool at the cut, k1 1.2, b 0.75,
    each distinct cue token a query term; ties by strength, then id."""
    docs = {it["key"]: RK.tokens(it["doc"]) for it in pool}
    N = len(docs)
    df = defaultdict(int)
    for ts in docs.values():
        for t in set(ts):
            df[t] += 1
    avg = sum(len(ts) for ts in docs.values()) / max(1, N)
    q = set(RK.tokens(cue_text))
    bm = {}
    for it in pool:
        k = it["key"]
        if k not in keys:
            continue
        ts = docs[k]
        tf = defaultdict(int)
        for t in ts:
            tf[t] += 1
        s = 0.0
        for t in q & tf.keys():
            idf = math.log(1 + (N - df[t] + 0.5) / (df[t] + 0.5))
            f = tf[t]
            s += idf * f * 2.2 / (f + 1.2 * (0.25 + 0.75 * len(ts) / avg))
        bm[k] = s
    return sorted((it for it in pool if it["key"] in keys),
                  key=lambda it: (-bm[it["key"]], -it["strength"], it["key"]))


def fill_split(first: list[dict], second: list[dict], b: int):
    """One header; the first order fills to b/2 (header counted), then the second order fills to
    b, skipping items already in the block. Each half stops at its first line that does not
    fit, as the headline's fill does."""
    used, inblock, ks = A.HEADER, [], set()
    for it in first:
        n = len(A.line_of(it, False))
        if used + n > b // 2:
            break
        used += n
        inblock.append(it)
        ks.add(it["key"])
    for it in second:
        if it["key"] in ks:
            continue
        n = len(A.line_of(it, False))
        if used + n > b:
            break
        used += n
        inblock.append(it)
        ks.add(it["key"])
    return inblock, used


# ---------------------------------------------------------------- main
ARMS = ("B0", "S", "R1aU", "R1u", "SP", "SPu", "L", "H", "L-split", "H-split", "H-g2seeds")
RULE_ARMS = ("R1u", "SP", "SPu", "L", "H")


def build_cut(sha: str, cut_date: str, pool: list[dict], code: "G.Code"):
    """The cut's node set (pool items, other GMD nodes, functions), its lexical graph, and G2's
    structural edges mapped onto the same node ids."""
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
    names, texts = [], []
    for it in pool:
        names.append(it["key"])
        texts.append(it["doc"])
    gtext = {}
    for p, rec in recs:
        f = G.BLOBS / blob_of[p] / Path(p).name
        nt = node_texts(f.read_text(errors="replace"))
        gtext[rec["doc"]] = (rec, nt)
    for f, rec in mem_recs:
        gtext.setdefault(rec["doc"], (rec, node_texts(f.read_text(errors="replace"))))
    for d, (rec, nt) in gtext.items():
        for a in [""] + [x for x in sorted(set(rec["anchors"]) | set(rec["rows"])) if x != rec["h1"]]:
            n = d if not a else f"{d}#{a}"
            if n in inv or a not in nt:
                continue
            names.append("g:" + n)
            texts.append(nt[a])
    fns, defined_in = functions_at(sha)
    for n, t in sorted(fns.items()):
        names.append(n)
        texts.append(t)
    lex = Lex(names, texts)
    # G2's edges on the same ids (weight 1.0); a node with no text joins as a new id
    ids = dict(lex.index)
    extra = []

    def nid(x: str) -> int:
        k = inv.get(x) or (x if x.startswith("fn:") else "g:" + x)
        if k not in ids:
            ids[k] = len(ids)
            extra.append(k)
        return ids[k]

    si, sj = [], []
    for u, vs in g.adj.items():
        for v in vs:
            a, b = nid(u), nid(v)
            if a != b:
                si.append(a)
                sj.append(b)
    for f, vs in code.adj.items():
        for v in vs:
            si.append(nid(f"fn:{f}"))
            sj.append(nid(f"fn:{v}"))
    n_all = len(ids)
    Ws = sp.csr_matrix((np.ones(len(si)), (si, sj)), shape=(n_all, n_all))
    Ws.data[:] = 1.0  # duplicate edges stay weight 1.0
    Wl = sp.csr_matrix((lex.W.data, lex.W.indices, lex.W.indptr), shape=(lex.W.shape[0], lex.W.shape[1]))
    Wl = sp.bmat([[Wl, None], [None, sp.csr_matrix((n_all - Wl.shape[0], n_all - Wl.shape[0]))]], format="csr") \
        if n_all > Wl.shape[0] else Wl
    Wh = (Wl + Ws).tocsr()
    return {"lex": lex, "g": g, "inv": inv, "defined_in": defined_in, "ids": ids, "Wh": Wh,
            "n_lex": len(names), "n_all": n_all, "struct_edges": len(si), "n_pool": len(pool)}


def main():
    t_start = time.time()
    reports = R.load_reports()
    mem_items = R.load_memory_items()
    gists = {k: g for k, g in R.tsv("prior_gists.tsv")}
    rows = R.tsv("rows.tsv")
    ref_arms = {r["id"]: r for r in json.load(open(R.ROOT / "arms-results.json"))["rows"]}
    graph_map = R.load_graph()
    code = G.Code()
    only_cut = sys.argv[sys.argv.index("--size") + 1] if "--size" in sys.argv else None
    repo_cache, cut_cache, results, diag = {}, {}, [], {}
    # rep-scope A3 (memory, no result changes): authors run grouped by their cut, and a cut's
    # graph is freed after its last author, so one cut's graph is held at a time. The 89-row
    # run held every cut and reached 10.6 GB. Rows and authors keep their order in the results.
    jobs = []
    for ri, r in enumerate(rows):
        authors = (r + [""] * 6)[3]
        for ai, name in enumerate([a for a in authors.split(",") if a]):
            info = R.author_info(name)
            if not info or not info["ts"]:
                continue
            sha = R.commit_at(info["ts"])
            if only_cut and not sha.startswith(only_cut):
                continue
            cut_date = datetime.fromtimestamp(info["ts"], timezone.utc).strftime("%Y-%m-%d")
            jobs.append((cut_date, sha, ri, ai, name, info))
    jobs.sort(key=lambda j: j[:4])

    def finalize(ck):
        """The cut's degree, hubs and bridge, then its graph is dropped."""
        c = cut_cache.pop(ck)
        lex = c["lex"]
        deg = np.diff(lex.W.indptr)
        dh = np.diff(c["Wh"].indptr) + np.diff(c["Wh"].T.tocsr().indptr)
        pool_keys = [n for n in lex.names[:c["n_pool"]]]
        bridge = 0
        for k in pool_keys:
            row_i = lex.W[lex.index[k]]
            if any(lex.names[j].startswith("fn:") for j in row_i.indices):
                bridge += 1
        names_all = {v: k for k, v in c["ids"].items()}
        diag[ck].update({
            "L_deg": [int(np.median(deg)), int(np.percentile(deg, 99)), int(deg.max())],
            "L_hubs": [(lex.names[i], int(deg[i])) for i in np.argsort(-deg)[:10]],
            "H_deg": [int(np.median(dh)), int(np.percentile(dh, 99)), int(dh.max())],
            "H_hubs": [(names_all[i], int(dh[i])) for i in np.argsort(-dh)[:10]],
            "bridge": bridge, "pool": c["n_pool"],
            "fn_nodes": sum(1 for n in lex.names if n.startswith("fn:"))})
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
            cut_cache[ck] = build_cut(sha, cut_date, pool, code)
            c = cut_cache[ck]
            diag[ck] = {"cut": cut_date, "n_lex": c["n_lex"], "n_all": c["n_all"],
                         "vocab": len(c["lex"].vocab), "lex_edges": int(c["lex"].W.nnz // 2),
                         "struct_edges": c["struct_edges"], "t_vec": round(c["lex"].t_vec, 1),
                         "t_knn": round(c["lex"].t_knn, 1)}
            print(f"cut {cut_date} {sha[:8]}: {diag[ck]}", file=sys.stderr)
            if only_cut:
                lex = c["lex"]
                bridge = sum(1 for it in pool if any(lex.names[j].startswith("fn:")
                             for j in lex.W[lex.index[it["key"]]].indices))
                print(f"  lessons with a lexical edge to a function: {bridge} of {len(pool)}", file=sys.stderr)
                return
        c = cut_cache[ck]
        lex = c["lex"]
        by_strength = sorted(pool, key=lambda it: (-it["strength"], it["key"]))
        areas_c, areas_f = R.cue(name, info, True)
        sc = []
        for it in pool:
            ov = len(it["areas"] & areas_c)
            if ov or not it["areas"]:
                sc.append((0 if ov else 1, -it["strength"], -ov, it["key"], it))
        orders = {"B0": by_strength, "S": [x[4] for x in sorted(sc, key=lambda x: x[:4])]}
        cfiles, ctext = R.cue_full(name, info)
        g1 = set().union(*[graph_map.get(cc, set()) for cc in R.graph_concepts(areas_f)])
        U = {x[3] for x in sc} | g1
        orders["R1aU"] = bm25_order(pool, U, ctext)          # A5's R1a, the port's check
        orders["R1u"] = bm25_order(pool, set(keys), ctext)
        orders["SP"] = ("split", orders["S"], orders["R1u"])
        orders["SPu"] = ("split", orders["B0"], orders["R1u"])
        # L and H: PPR from the cue node and the cue's src files' functions
        cv = lex.cue_vec(ctext)
        cue_edges = {}
        if cv is not None:
            sims = np.asarray((cv @ lex.X.T).todense()).ravel()
            for j in np.argsort(-sims)[:K]:
                if sims[j] > 0:
                    cue_edges[int(j)] = float(sims[j])
        fseeds = sorted({f"fn:{f}" for p in cfiles if p.startswith("src/")
                         for f in c["defined_in"].get(p, ())} & set(lex.index))
        g2doc = set()
        own = G.show_brief(name, sha)
        if own:
            rec = G.parse_text(own, f"workflow/agents/{name}.md", sha)
            if rec:
                for _, _, tdoc, _ in rec["rel"]:
                    g2doc |= G.spec_docs(c["g"], tdoc)
                for _, tdoc, _ in rec["wl"]:
                    g2doc |= G.spec_docs(c["g"], tdoc)
                g2doc.add(rec["doc"])
        for p in G.hop_specs(name, info, sha):
            if p in c["g"].path_doc:
                g2doc.add(c["g"].path_doc[p])
        arow = {"name": name, "cut": cut_date, "sha": sha[:8], "v": {}, "pool": len(pool),
                "seeds": {"cue_edges": len(cue_edges), "fns": len(fseeds), "g2docs": len(g2doc)}}
        pool_idx = {it["key"]: c["ids"][it["key"]] for it in pool}
        for label, Wbase, split, extra_docs in (("L", lex.W, False, False), ("H", c["Wh"], False, False),
                                                ("L-split", lex.W, True, False),
                                                ("H-split", c["Wh"], True, False),
                                                ("H-g2seeds", c["Wh"], False, True)):
            W = with_cue(Wbase, cue_edges)
            cue_i = W.shape[0] - 1
            fs = [c["ids"][f] for f in fseeds]
            ds = [c["ids"]["g:" + d] for d in g2doc if "g:" + d in c["ids"]] if extra_docs else []
            if split and fs:
                seeds = {cue_i: 0.5}
                for i in fs:
                    seeds[i] = seeds.get(i, 0.0) + 0.5 / len(fs)
            else:
                seeds = {i: 1.0 for i in [cue_i] + fs + ds}
            pr = ppr(W, seeds)
            orders[label] = sorted(pool, key=lambda it: (-pr[pool_idx[it["key"]]], -it["strength"], it["key"]))
            if label in ("L", "H"):
                m2 = hops_within(W, list(seeds), 2)
                arow.setdefault("ceiling", {})[label] = {
                    "items": int(sum(m2[pool_idx[k]] for k in keys)),
                    "prior": any(m2[pool_idx[p]] for p in pool_priors if p in pool_idx)}
        for arm in ARMS:
            o = orders[arm]
            for b in BUDGETS:
                if isinstance(o, tuple):
                    inblock, used = fill_split(o[1], o[2], b)
                    rank = {}
                else:
                    inblock, used = A.fill(o, b)
                    rank = {it["key"]: i + 1 for i, it in enumerate(o)}
                ks = {it["key"] for it in inblock}
                arow["v"][f"{arm}-{b}"] = {"hit": [p for p in pool_priors if p in ks],
                                           "items": len(inblock), "bytes": used,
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
    diag = {f"{k[0]}|{k[1]}": v for k, v in diag.items()}
    json.dump({"rows": results, "diag": diag}, open(R.ROOT / "lexical-results.json", "w"), indent=1, default=list)
    report(results, diag)
    print(f"elapsed {time.time() - t_start:.0f}s", file=sys.stderr)


def report(results, diag):
    def reached(row, arm, b):
        return any(a["v"][f"{arm}-{b}"]["hit"] for a in row["authors"])

    def best_rank(row, arm):
        rs = [x for a in row["authors"] for x in a["v"][f"{arm}-4096"]["rank"].values() if x]
        return min(rs) if rs else None

    n = len(results)
    print(f"in-pool rows: {n}; B0 and S equal arms.py's for every author and budget: yes")
    print()
    print("== reach per arm (Wilson 95%); R1aU = A5's R1a over U (the port check); "
          "L-split, H-split, H-g2seeds are pre-registered sensitivities outside the rule")
    for arm in ARMS:
        cells = []
        for b in BUDGETS:
            k = sum(reached(r, arm, b) for r in results)
            lo, hi = R.wilson(k, n)
            cells.append(f"{b // 1024}K {k}/{n} [{lo:.2f},{hi:.2f}]")
        ret = [sum(reached(r, arm, b) for r in results if r["class"] == "retrieval-miss") for b in BUDGETS]
        sal = [sum(reached(r, arm, b) for r in results if r["class"] == "salience-miss") for b in BUDGETS]
        ranks = sorted(best_rank(r, arm) or 10**6 for r in results)
        print(f"  {arm:9s} " + "; ".join(cells) + f"; retrieval {'/'.join(map(str, ret))}, salience "
              f"{'/'.join(map(str, sal))}; prior rank median {ranks[n // 2] if ranks[n // 2] < 10**6 else '-'}")
    print()
    print("== pairs: both / first only / second only; exact McNemar two-sided p")
    pairs = [("B0", a) for a in RULE_ARMS + ("L-split", "H-split", "H-g2seeds")] + \
            [("S", a) for a in RULE_ARMS] + [("R1u", "SP"), ("R1u", "SPu"), ("L", "H"), ("R1u", "L")]
    for a1, a2 in pairs:
        for b in BUDGETS:
            x = {r["id"] for r in results if reached(r, a1, b)}
            y = {r["id"] for r in results if reached(r, a2, b)}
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
    print(f"== ceiling and seeds ({len(blocks)} author blocks)")
    for lab in ("L", "H"):
        ce = [a["ceiling"][lab] for a in blocks.values()]
        rowsp = sum(any(a["ceiling"][lab]["prior"] for a in r["authors"]) for r in results)
        print(f"  {lab}: pool items within 2 hops of the seeds, median {pct([x['items'] for x in ce], 0.5)} "
              f"(max {max(x['items'] for x in ce)}, pool median {pct([a['pool'] for a in blocks.values()], 0.5)}); "
              f"rows whose prior is within 2 hops: {rowsp}/{n}")
    sd = [a["seeds"] for a in blocks.values()]
    print(f"  seeds: cue edges median {pct([s['cue_edges'] for s in sd], 0.5)}; function seeds median "
          f"{pct([s['fns'] for s in sd], 0.5)}; G2 doc seeds (H-g2seeds) median {pct([s['g2docs'] for s in sd], 0.5)}")
    print()
    print("== per cut: nodes (lexical / with structural-only), vocab, lexical edges, structural edges, "
          "degree L and H [median, p99, max], lessons with a lexical edge to a function")
    for sha, d in sorted(diag.items(), key=lambda x: x[1]["cut"]):
        print(f"  {d['cut']} {sha[:8]} nodes {d['n_lex']} / {d['n_all']}, fn nodes {d['fn_nodes']}, vocab {d['vocab']}, "
              f"lexical edges {d['lex_edges']}, structural {d['struct_edges']}; deg L {d['L_deg']}, H {d['H_deg']}; "
              f"bridge {d['bridge']} of {d['pool']} pool items")
    last = max(diag, key=lambda s: (diag[s]["cut"], diag[s]["n_lex"]))
    print(f"  top hubs at {diag[last]['cut']} {last[:8]}: L {diag[last]['L_hubs']}")
    print(f"    H {diag[last]['H_hubs']}")
    br = sorted(d["bridge"] for d in diag.values())
    print(f"  bridge median over cuts {br[len(br) // 2]} (range {br[0]}-{br[-1]})")
    if FN_FAIL:
        print(f"  python files that did not parse (no functions taken): {sum(FN_FAIL.values())}")
    print()
    print("== per row: class | B0 | S | R1u | SP | SPu | L | H (1/2/4K) | prior rank R1u / L / H")
    for r in results:
        bits = {arm: "".join("1" if reached(r, arm, b) else "0" for b in BUDGETS) for arm in ARMS}
        print(f"  {r['id']} | {r['class'][:3]} | {bits['B0']} | {bits['S']} | {bits['R1u']} | {bits['SP']} | "
              f"{bits['SPu']} | {bits['L']} | {bits['H']} | {best_rank(r, 'R1u')} / {best_rank(r, 'L')} / "
              f"{best_rank(r, 'H')}")


if __name__ == "__main__":
    main()
