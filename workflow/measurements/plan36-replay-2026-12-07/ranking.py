"""A5 (rep-365, the lead; the user: "do it, but have it evaluate 2k and 4k limits"): the ranking
round on the replay harness. Each order ranks one candidate set U (the glob scope with the
area-free tier, unioned with A1's walk) and fills the block at 2 and 4 KB.

Why: the replay found strength order, not scope, is what keeps priors out of the block (median
prior rank 121-134). These orders are the rules pre-registered in the artifact's
`#ranking-prereg` (commit e59ba3af) before any of them ran: S0 strength, R1a BM25, R1b dense
(bge-small), R2a/R2b mechanism tags, R3 typed paths, R4 call graph, R5 RRF. Store edges come
from a COPY of the dev store's read snapshot (`R365_ROOT/catalog-copy.duckdb`, opened
read-only), so R3, R4 and the walk are today's graph: an upper bound.
"""
from __future__ import annotations

import json
import math
import re
from collections import defaultdict
from pathlib import Path

STOP = set("""the and for with that this from are was were not but its into than then them they
their there these those what when where which while who whom why how all any each few more most
other some such only own same too very can will just should now also may might must shall would
could has have had does did doing done been being per via its it's our out off over under again
further once here both nor yes one two three four five six seven eight nine ten use used uses
using new old get set run runs see let lets make made like any every none none's about after
before between during through above below each own".""".split())
TOKEN = re.compile(r"[a-z0-9_]+")
ORDERS = ("S0", "R1a", "R1b", "R2a", "R2b", "R3", "R4", "R5")
HUB_EXCLUDE = None  # set by setup(): replay.area_of-style hub test for cue file matching


def tokens(text: str) -> list[str]:
    out = []
    for t in TOKEN.findall(text.lower()):
        t = t.lstrip("_")
        if len(t) >= 3 and t not in STOP:
            out.append(t)
    return out


def canon(name: str) -> str:
    n = name.strip().lower().lstrip("_")
    m = re.fullmatch(r"(?:bug_registry#|finished-bugs#)?bug[-_ ](\d+)", n)
    return f"bug-{m.group(1)}" if m else n


IDENT = re.compile(r"\b_*([A-Za-z][A-Za-z0-9_]{3,})\b")


def idents(text: str) -> set[str]:
    return {m.lower() for m in IDENT.findall(text)}


# ---------------------------------------------------------------- the store copy
class Store:
    """Read-only views of the store copy that R3 and R4 need."""

    def __init__(self, path: Path, pattern_ids: dict[str, str]):
        import duckdb
        c = duckdb.connect(str(path), read_only=True)
        rows = c.execute("""
            select e.name, e.path, e.kind, ce.name
            from entity_links l
            join linkage_types lt on lt.id = l.linkage_id
            join entities e on e.id = l.entity_id
            join entities ce on ce.id = l.concept_id
            where e.partition_id = 4 and lt.name not in ('is_a', 'co-occurs')
              and (e.kind = 'memory' or e.name like 'impression_bsd_%' or e.name like 'feedback_%'
                   or e.name like 'project_%' or e.name like 'reference_%'
                   or e.name like 'bug_registry#%' or e.name like 'finished-bugs#%'
                   or e.name like 'bsd-impressions#%' or e.name like 'spec-lessons#%'
                   or e.path like '%/workflow/bullshit/%PATTERN%')""").fetchall()
        self.links = defaultdict(set)  # pool key -> canonical concept names
        for name, path, kind, cname in rows:
            key = self._key(name, path, pattern_ids)
            if key:
                cn = canon(cname)
                self.links[key].add(cn)
                if "#" in cn:
                    self.links[key].add(canon(cn.split("#", 1)[0]))
        fn = c.execute("""
            select e.name, lt.name, ce.name
            from entity_links l
            join linkage_types lt on lt.id = l.linkage_id
            join entities e on e.id = l.entity_id
            join entities ce on ce.id = l.concept_id
            where e.partition_id = 4 and e.kind = 'code' and e.name like '%::%'
              and lt.name in ('defines', 'calls', 'called_by')""").fetchall()
        defs, nbrs = defaultdict(set), defaultdict(set)
        for ename, lt, cname in fn:
            if lt == "defines":
                defs[ename].add(canon(cname))
            else:
                nbrs[ename].add(canon(cname))
        self.functions = set()
        self.adj = defaultdict(set)
        self.files_of = defaultdict(set)  # function -> repo paths defining it
        for ename, fs in defs.items():
            path = ename.split("::", 1)[0]
            for f in fs:
                self.functions.add(f)
                self.adj[f] |= nbrs.get(ename, set())
                self.files_of[f].add(path)
        self.defined_in = defaultdict(set)  # repo path -> functions
        for f, ps in self.files_of.items():
            for p in ps:
                self.defined_in[p].add(f)

    @staticmethod
    def _key(name: str, path: str | None, pattern_ids: dict[str, str]) -> str | None:
        if path and "/workflow/bullshit/" in path and "PATTERN" in path:
            return pattern_ids.get(Path(path).name)
        doc, _, anc = name.partition("#")
        if doc in ("bug_registry", "finished-bugs"):
            m = re.fullmatch(r"bug-(\d+)", anc)
            return f"bug-{m.group(1)}" if m else None
        if doc in ("bsd-impressions", "spec-lessons"):
            return name if anc else None
        if doc.startswith("impression_bsd_ledger_"):
            return name if anc.startswith("imp-") else None
        if doc.startswith(("impression_bsd_", "feedback_", "project_", "reference_")):
            return doc
        return None


# ---------------------------------------------------------------- facets
def load_classes(m9: Path, mem: Path) -> dict[str, str]:
    """{lesson key or impression id: class}: M9's labels, else reference_impression_classes."""
    cls = {}
    for line in open(m9 / "classes.jsonl"):
        d = json.loads(line)
        cls[d["id"]] = d["class"]
    for line in open(m9 / "lessons-all.jsonl"):
        d = json.loads(line)
        cls[d["lesson"]] = d["class"]
    ref = next(iter(mem.rglob("reference_impression_classes.md")), None)
    if ref:
        cur = None
        for line in ref.read_text().splitlines():
            h = re.match(r"^## (SA-\d+)", line)
            if h:
                cur = h.group(1)
                continue
            for k in re.findall(r"\[\[([^\]]+)\]\]", line):
                key = k if k.startswith("impression_bsd_") else "impression_bsd_" + k
                if cur and key not in cls:
                    cls[key] = cur
    return cls


LESSON_REF = re.compile(r"(impression_bsd_\w+(?:#imp-[\w-]+)?|bsd-impressions#imp-[\w-]+)")


# ---------------------------------------------------------------- the orders
class Ranker:
    def __init__(self, store: Store, classes: dict, head_family: dict, embed):
        self.store, self.classes, self.family, self.embed = store, classes, head_family, embed
        self.vec = {}

    def _vecs(self, texts: list[str]):
        miss = [t for t in dict.fromkeys(texts) if t not in self.vec]
        if miss:
            for t, v in zip(miss, self.embed(miss)):
                self.vec[t] = v
        return [self.vec[t] for t in texts]

    def rank_all(self, pool: list[dict], U: set[str], cue_text: str, cue_files: set[str],
                 seeds_mod: set[str], reg_at_cut: dict, paths_in, is_hub) -> dict[str, list[str]]:
        items = [it for it in pool if it["key"] in U]
        strength = {it["key"]: it["strength"] for it in items}

        def order(score: dict) -> list[str]:
            return sorted(strength, key=lambda k: (-score.get(k, 0.0), -strength[k], k))

        out = {"S0": sorted(strength, key=lambda k: (-strength[k], k))}
        # R1a BM25: IDF over the whole pool at the cut
        docs = {it["key"]: tokens(it["doc"]) for it in pool}
        N = len(docs)
        df = defaultdict(int)
        for ts in docs.values():
            for t in set(ts):
                df[t] += 1
        avg = sum(len(ts) for ts in docs.values()) / max(1, N)
        q = set(tokens(cue_text))
        bm = {}
        for k in strength:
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
        out["R1a"] = order(bm)
        # R1b dense: max cosine over 1,200-character cue chunks
        chunks, cur = [], ""
        for w in cue_text.split():
            if len(cur) + len(w) + 1 > 1200 and cur:
                chunks.append(cur)
                cur = w
            else:
                cur = f"{cur} {w}" if cur else w
        if cur:
            chunks.append(cur)
        import numpy as np
        dn = {}
        if chunks:
            cv = np.array(self._vecs(chunks))
            iv = np.array(self._vecs([it["doc"] for it in items]))
            sims = (iv @ cv.T).max(axis=1)
            dn = {it["key"]: float(x) for it, x in zip(items, sims)}
        out["R1b"] = order(dn)
        # R2: z-scores plus 1.0 per facet match
        named = {p for p in cue_files if not is_hub(p)}
        cue_rows = [d for d in reg_at_cut.values() if paths_in(d["files"]) & named]
        cue_fam = {self.family.get(d["id"]) for d in cue_rows} - {None}
        refs = set(LESSON_REF.findall(cue_text))
        for d in cue_rows:
            refs |= set(LESSON_REF.findall(d.get("full", "")))
        cue_cls = set()
        for r in refs:
            c = self.classes.get(r) or self.classes.get(r.split("#")[0])
            if c:
                cue_cls.add(c)

        def facet_boost(k: str) -> float:
            b = 0.0
            if k.startswith("bug-") and self.family.get(k) in cue_fam:
                b += 1.0
            c = self.classes.get(k) or (self.classes.get(k.split("#")[0]) if "#imp-" not in k else None)
            if c and c in cue_cls:
                b += 1.0
            return b

        for name, base in (("R2a", bm), ("R2b", dn)):
            vals = [base[k] for k in strength]
            mu = sum(vals) / len(vals)
            sd = (sum((v - mu) ** 2 for v in vals) / len(vals)) ** 0.5 or 1.0
            out[name] = order({k: (base[k] - mu) / sd + facet_boost(k) for k in strength})
        # R3 typed paths
        pool_keys = {it["key"] for it in pool}
        L = {it["key"]: set(self.store.links.get(it["key"], set())) | it["derived_mods"]
             | ({it["key"]} if it["key"].startswith("bug-") else set()) for it in pool}
        inv = defaultdict(set)
        for k, ns in L.items():
            for n in ns:
                inv[n].add(k)
        names = {k: {canon(k)} for k in pool_keys}
        name_idx = defaultdict(set)
        for k in pool_keys:
            name_idx[canon(k)].add(k)
        sib = defaultdict(set)
        bypath = defaultdict(set)
        for d in reg_at_cut.values():
            for p in paths_in(d["files"]):
                if not is_hub(p):
                    bypath[p].add(d["id"])
        for ids in bypath.values():
            for a in ids:
                for b in ids:
                    if a != b and self.family.get(a) and self.family.get(a) == self.family.get(b):
                        sib[a].add(b)
        fn_seeds = {i for i in idents(cue_text) if len(i) >= 4 and i in self.store.functions}
        bug_seeds = {f"bug-{n}" for n in re.findall(r"\bbug-(\d+)\b", cue_text)}
        seeds = {canon(m) for m in seeds_mod} | fn_seeds | bug_seeds
        r3 = defaultdict(float)
        for s in seeds:
            first = inv.get(s, set())
            for k in first:
                if k in strength:
                    r3[k] += 1.0
            for X in first:
                reach2 = set()
                for nm in names[X]:
                    reach2 |= {("cites", k) for k in inv.get(nm, set())}  # items that link X
                for n in L[X]:
                    reach2 |= {("cited", k) for k in name_idx.get(n, ())}  # items X links
                reach2 |= {("sibling", k) for k in sib.get(X, set()) if k in pool_keys}
                for src, k in reach2:
                    if k != X and k in strength:
                        r3[k] += 0.5
        out["R3"] = order_scored(r3, strength)
        # R4 call graph
        F0 = fn_seeds
        F1 = set().union(*[self.store.adj.get(f, set()) for f in F0]) - F0 if F0 else set()
        F2 = set().union(*[self.store.adj.get(f, set()) for f in F1]) - F0 - F1 if F1 else set()
        hop = {**{f: 0.25 for f in F2}, **{f: 0.5 for f in F1}, **{f: 1.0 for f in F0}}
        r4 = defaultdict(float, r3)
        for it in items:
            k = it["key"]
            for f in it["idents"]:
                if len(f) >= 5 and "_" in f and f in hop:
                    r4[k] += hop[f]
            if k.startswith("bug-") and k in reg_at_cut:
                for p in paths_in(reg_at_cut[k]["files"]):
                    ws = [hop[f] for f in self.store.defined_in.get(p, ()) if f in hop]
                    if ws:
                        r4[k] += max(ws)
        out["R4"] = order_scored(r4, strength)
        # R5 reciprocal rank fusion of R2a, R2b, R4
        rrf = defaultdict(float)
        for name in ("R2a", "R2b", "R4"):
            for i, k in enumerate(out[name]):
                rrf[k] += 1.0 / (60 + i + 1)
        out["R5"] = order(rrf)
        self.last = {"seeds": len(seeds), "fn_seeds": len(fn_seeds), "F1": len(F1), "F2": len(F2),
                     "cue_fam": sorted(cue_fam), "cue_cls": sorted(cue_cls), "U": len(strength)}
        return out


def order_scored(score: dict, strength: dict) -> list[str]:
    """Scored items first by score, then the rest by strength (the pre-registered tail)."""
    return sorted(strength, key=lambda k: (0 if score.get(k, 0) > 0 else 1, -score.get(k, 0.0),
                                           -strength[k], k))
