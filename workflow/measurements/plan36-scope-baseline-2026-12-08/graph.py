"""rep-scope's graph arms (the lead's A1 and its two corrections, 2026-12-08), pre-registered in
`plan36-scope-baseline-2026-12-08.md#prereg-a1` before any of them ran.

Why: the user asked whether a structural graph (GMD edges node to node, and tldr's call graph)
scopes the agent-start block better than the store's current graph, whose `mentions` linkage
makes every lesson that names a module a neighbour of it ("an un-overloaded graph to
traverse"). Each arm is held to the scoping rule against B0 (McNemar p < 0.05 at 2 or 4 KB).

- G1: rep-365's A1 walk (`mentions:<module>`), read from a store copy by SQL into
  `R365_ROOT/graph_map.tsv` (`python graph.py --map`); `replay.py`, unchanged, then computes it
  and this script checks its own G1 against that, author by author.
- G1s: G1 plus the cue's function names as seeds.
- G2: GMD `rel:` / wikilink / imports edges node to node from the files at the cut
  (`tools/gmd/lint.py` `parse_doc`), containment doc -> node one way, and the store copy's
  call graph; seeds are the brief's doc, its specs, and the functions of its named src files.
- G2f: G2 plus registry `Files` sites (`sha:path:line (qualname)`) as row -> function edges.

Inputs (read-only): R365_ROOT/mem, prompts.json, catalog-copy.duckdb (a copy of the dev store's
read snapshot), this clone's git history. Prints ids, ranks, counts and bytes only.
"""
from __future__ import annotations

import ast
import json
import re
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "plan36-replay-2026-12-07"))
sys.path.insert(0, str(HERE))
import replay as R  # noqa: E402
import ranking as RK  # noqa: E402
import arms as A  # noqa: E402

sys.path.insert(0, str(R.REPO / "tools" / "gmd"))
import lint as GL  # noqa: E402

STORE = R.ROOT / "catalog-copy.duckdb"
BLOBS = R.ROOT / "blobs"
BUDGETS = R.BUDGETS
SPEC_PREFIX = ("workflow/plans/", "workflow/finished/plans/", "docs/adr/")
NAME_RE = re.compile(r"^(bug_registry#bug-[0-9]+|finished-bugs#bug-[0-9]+|impression_bsd[^ ]*|"
                     r"feedback_[^ ]*|project_[^ ]*|reference_[^ ]*|bsd-pattern[^ ]*|"
                     r"[0-9-]*pattern[^ ]*|bsd-impressions#imp-[^ ]*)")
ALWAYS = {"daemon", "hub", "store", "stm", "hooks", "verbs"}  # graph_pull.sh's fixed set


def db():
    import duckdb
    return duckdb.connect(str(STORE), read_only=True)


def lesson_key(name: str) -> str | None:
    """graph_pull.sh's name filter, then replay.load_graph's mapping to a pool key."""
    m = NAME_RE.match(name)
    if not m:
        return None
    name = m.group(1)
    doc, _, anc = name.partition("#")
    if doc in ("bug_registry", "finished-bugs") and anc.startswith("bug-"):
        return anc
    if doc == "bsd-impressions" and anc.startswith("imp-"):
        return name
    if doc.startswith("impression_bsd_ledger_"):
        return name if anc.startswith("imp-") else None
    if doc.startswith(("impression_bsd_", "feedback_", "project_", "reference_")):
        return doc
    if "pattern" in doc.lower():
        return doc.lower()
    return None


# ---------------------------------------------------------------- G1: the store's mentions graph
def write_map():
    """graph_map.tsv for replay.py: one line per (module concept, lesson entity name)."""
    res = json.load(open(R.ROOT / "replay-results.json"))
    mods = set()
    for r in res:
        for a in r["authors"]:
            mods |= set(a.get("mods", [])) | set(a.get("mods_hop", []))
    concepts = {m.replace("cli/", "").replace("__init__", "cli") for m in mods} | ALWAYS
    c = db()
    rows = c.execute("""
        select ce.name, e.name from entity_links l
        join linkage_types lt on lt.id = l.linkage_id
        join entities e on e.id = l.entity_id
        join entities ce on ce.id = l.concept_id
        where e.partition_id = 4 and lt.name = 'mentions' and ce.name in (select unnest(?))""",
                     [sorted(concepts)]).fetchall()
    out = set()
    for cn, en in rows:
        m = NAME_RE.match(en)
        if m:
            out.add((cn, m.group(1)))
    with open(R.ROOT / "graph_map.tsv", "w") as f:
        for cn, en in sorted(out):
            f.write(f"{cn}\t{en}\n")
    print(f"graph_map.tsv: {len(concepts)} concepts, {len(out)} lines", file=sys.stderr)


class Mentions:
    """The mentions graph (partition 4) as ids, for G1s, degrees and hop counts."""

    def __init__(self):
        c = db()
        el = c.execute("""select l.entity_id, l.concept_id from entity_links l
            join linkage_types lt on lt.id = l.linkage_id join entities e on e.id = l.entity_id
            where e.partition_id = 4 and lt.name = 'mentions'""").fetchall()
        self.ent_c, self.c_ent = defaultdict(set), defaultdict(set)
        for e, cc in el:
            self.ent_c[e].add(cc)
            self.c_ent[cc].add(e)
        ids = list(self.c_ent)
        self.cname = dict(c.execute("select id, name from entities where id in (select unnest(?))",
                                    [ids]).fetchall())
        self.by_canon = defaultdict(set)
        for i, n in self.cname.items():
            self.by_canon[RK.canon(n)].add(i)
        self.by_name = defaultdict(set)
        for i, n in self.cname.items():
            self.by_name[n].add(i)
        ents = list(self.ent_c)
        self.ename = dict(c.execute("select id, name from entities where id in (select unnest(?))",
                                    [ents]).fetchall())
        self.ekey = {i: k for i, n in self.ename.items() if (k := lesson_key(n))}
        self.edges = len(el)

    def lessons_of(self, cids) -> set[str]:
        out = set()
        for cc in cids:
            for e in self.c_ent.get(cc, ()):
                k = self.ekey.get(e)
                if k:
                    out.add(k)
        return out

    def hops(self, seeds: set[int]):
        """Entities at hop 1 and hop 3 from concept seeds (hop 2 is concepts)."""
        h1 = set().union(*[self.c_ent.get(s, set()) for s in seeds]) if seeds else set()
        h2 = set()
        for e in h1:
            h2 |= self.ent_c[e]
        h3 = set()
        for cc in h2:
            h3 |= self.c_ent[cc]
        return h1, h2, h3


# ---------------------------------------------------------------- the call graph (store copy)
class Code:
    def __init__(self):
        c = db()
        fn = c.execute("""select e.name, lt.name, ce.name from entity_links l
            join linkage_types lt on lt.id = l.linkage_id join entities e on e.id = l.entity_id
            join entities ce on ce.id = l.concept_id
            where e.partition_id = 4 and e.kind = 'code' and e.name like '%::%'
              and lt.name in ('defines', 'calls', 'called_by')""").fetchall()
        defs, nbrs = defaultdict(set), defaultdict(set)
        for en, lt, cn in fn:
            (defs if lt == "defines" else nbrs)[en].add(RK.canon(cn))
        self.functions, self.adj, self.defined_in = set(), defaultdict(set), defaultdict(set)
        for en, fs in defs.items():
            path = en.split("::", 1)[0]
            for f in fs:
                self.functions.add(f)
                self.defined_in[path].add(f)
                for g in nbrs.get(en, ()):
                    if g != f:
                        self.adj[f].add(g)
        for f in list(self.adj):  # calls and called_by both ways: an undirected call graph
            for g in self.adj[f]:
                self.adj[g].add(f)
        self.pairs = sum(len(v) for v in self.adj.values()) // 2


# ---------------------------------------------------------------- GMD records, node to node
def norm_doc(d: str) -> str:
    d = d.strip()
    return d[len("refmatrix/"):] if d.startswith("refmatrix/") else d


ANCHOR = re.compile(r"\{#([^}\s]+)\}")


def block_owners(lines: list[str], start: int) -> dict[int, str]:
    """line (1-based) -> its enclosing node's anchor: the block's last inline `{#id}` (list
    item, paragraph or table row), a `| bug-N |` table row's id, else the nearest anchored
    heading above ("" = the doc root)."""
    owner, cur, fence, block = {}, "", False, []

    def flush():
        if not block:
            return
        text = " ".join(lines[j - 1] for j in block)
        ms = ANCHOR.findall(text)
        row = re.match(r"^\|\s*(bug-\d+)\s*\|", lines[block[0] - 1])
        o = ms[-1] if ms else (row.group(1) if row else cur)
        for j in block:
            owner[j] = o
        block.clear()

    for idx in range(start, len(lines)):
        ln, s = idx + 1, lines[idx]
        if s.lstrip().startswith("```"):
            flush()
            fence = not fence
            owner[ln] = cur
            continue
        if fence:
            owner[ln] = cur
            continue
        if re.match(r"^#{1,6}\s", s):
            flush()
            a = re.search(r"\{#([^}\s]+)\}\s*$", s)
            if a:
                cur = a.group(1)
            owner[ln] = cur
            continue
        if not s.strip():
            flush()
            continue
        if s.startswith("|") or re.match(r"^\s*(?:[-*+]|\d+\.)\s", s):
            flush()
            block.append(ln)
            if s.startswith("|"):
                flush()
            continue
        block.append(ln)
    flush()
    return owner


def parse_file(fpath: Path, repo_path: str):
    """A compact record of one GMD doc, or None for a non-GMD file."""
    try:
        doc, _ = GL.parse_doc(fpath)
    except Exception as e:  # counted, never silent
        PARSE_FAIL[repo_path] = repr(e)[:80]
        return None
    if not doc.gmd_version or not isinstance(doc.doc_id, str):
        return None
    h1 = next((a for (_, lvl, a, _t) in doc.headings if lvl == 1 and a), None)
    owners = block_owners(doc.lines, doc.body_start)
    verb_at = {ln: v for ln, v, _ in doc.rels}
    rel, wl = [], []
    for ln, raw, tdoc, tanc, in_rel in doc.refs:
        if in_rel:
            rel.append((doc.rel_owner.get(ln, ""), verb_at.get(ln, "?"), tdoc, tanc or ""))
        else:
            wl.append((owners.get(ln, ""), tdoc, tanc or ""))
    rows = sorted({m.group(1) for ln in doc.lines for m in [re.match(r"^\|\s*(bug-\d+)\s*\|", ln)] if m})
    return {"doc": norm_doc(doc.doc_id), "path": repo_path, "h1": h1, "anchors": sorted(doc.node_ids),
            "imports": [norm_doc(i) for i in doc.imports if isinstance(i, str)], "rel": rel, "wl": wl,
            "rows": rows}


PARSE_FAIL: dict = {}
_BLOB_REC: dict = {}


def tree_blobs(sha: str) -> list[tuple[str, str]]:
    out = R.git("ls-tree", "-r", sha)
    res = []
    for line in out.splitlines():
        meta, path = line.split("\t", 1)
        _, typ, blob = meta.split()
        if typ == "blob" and path.endswith(".md"):
            res.append((blob, path))
    return res


def blob_records(pairs: list[tuple[str, str]]):
    todo = [(b, p) for b, p in pairs if (b, Path(p).name) not in _BLOB_REC]
    if todo:
        proc = subprocess.run(["git", "-C", str(R.REPO), "cat-file", "--batch"],
                              input="".join(f"{b}\n" for b, _ in todo).encode(), capture_output=True)
        data, pos = proc.stdout, 0
        for b, p in todo:
            hdr_end = data.index(b"\n", pos)
            size = int(data[pos:hdr_end].split()[2])
            body = data[hdr_end + 1: hdr_end + 1 + size]
            pos = hdr_end + 1 + size + 1
            d = BLOBS / b
            d.mkdir(parents=True, exist_ok=True)
            f = d / Path(p).name
            if not f.exists():
                f.write_bytes(body)
            _BLOB_REC[(b, Path(p).name)] = parse_file(f, p)
    return [(p, _BLOB_REC[(b, Path(p).name)]) for b, p in pairs]


_MEM_REC: dict = {}


def memory_records(cut_date: str):
    if not _MEM_REC:
        for p in sorted(R.MEM.rglob("*.md")):
            if p.name == "MEMORY.md" or "savestates" in p.parts:
                continue
            t = p.read_text(errors="replace")
            rec = parse_file(p, "mem/" + str(p.relative_to(R.MEM)))
            if rec:
                _MEM_REC[p] = (R.fm(t, "created") or "0000-00-00", rec)
    return [rec for created, rec in _MEM_REC.values() if created < cut_date]


class Gmd:
    """The GMD graph at a cut: undirected rel/wikilink/import edges, containment one way."""

    def __init__(self, recs: list[dict], hub_paths: set[str] = frozenset()):
        self.recs = recs
        self.by_id, self.path_doc, self.h1 = {}, {}, {}
        for r in recs:
            self.by_id.setdefault(r["doc"], r)
            self.by_id.setdefault(r["doc"].lower(), r)
            self.by_id.setdefault(Path(r["path"]).stem, r)
            self.path_doc[r["path"]] = r["doc"]
            self.h1[r["doc"]] = r["h1"]
        self.adj = defaultdict(list)
        self.types = Counter()
        for r in recs:
            d = r["doc"]
            for owner, verb, tdoc, tanc in r["rel"]:
                self._edge(self._node(d, owner), self._target(d, tdoc, tanc), f"rel:{verb}")
            for owner, tdoc, tanc in r["wl"]:
                self._edge(self._node(d, owner), self._target(d, tdoc, tanc), "wikilink")
            for i in r["imports"]:
                self._edge(d, self._target(d, i, ""), "import")
            if r["path"] in hub_paths:
                continue
            for a in set(r["anchors"]) | set(r["rows"]):
                if a != r["h1"]:
                    self.adj[d].append(f"{d}#{a}")
                    self.types["contains"] += 1

    def _node(self, d: str, owner: str) -> str:
        return d if (not owner or owner == self.h1.get(d)) else f"{d}#{owner}"

    def _target(self, d: str, tdoc: str | None, tanc: str) -> str:
        if tdoc:
            t = norm_doc(tdoc)
            r = self.by_id.get(t) or self.by_id.get(t.lower())
            t = r["doc"] if r else t
        else:
            t = d
        return self._node(t, tanc)

    def _edge(self, u: str, v: str, typ: str):
        if u == v:
            return
        self.adj[u].append(v)
        self.adj[v].append(u)
        self.types[typ] += 1


# ---------------------------------------------------------------- G2f: Files sites
_DEF_AT: dict = {}


def def_at(ssha: str, path: str, line: int) -> str | None:
    """The innermost function or class defined around `line` of `path` at `ssha`."""
    k = (ssha, path, line)
    if k not in _DEF_AT:
        src = R.git("show", f"{ssha}:{path}", ok=True)
        best = None
        if src and path.endswith(".py"):
            try:
                for n in ast.walk(ast.parse(src)):
                    if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                        if n.lineno <= line <= (n.end_lineno or n.lineno):
                            if best is None or n.lineno >= best[0]:
                                best = (n.lineno, n.name)
            except SyntaxError:
                SITE_FAIL["syntax"] += 1
        _DEF_AT[k] = best[1] if best else None
    return _DEF_AT[k]


SITE_FAIL: Counter = Counter()


def files_edges(sha: str, code: "Code"):
    """[(row node, function)] from the registry Files cells at the cut, and the rows with any."""
    out, rows_with = [], set()
    for path, doc in (("workflow/bug_registry.md", "bug_registry"), ("workflow/finished/bugs.md", "finished-bugs")):
        for d in R.registry_rows(R.show(sha, path) or ""):
            for m in A.SHA_SITE.finditer(d["files"]):
                ssha, spath, line, qual = m.group(1), A.strip(m.group(2)), int(m.group(3)), m.group(4)
                name = qual.split(".")[-1] if qual else def_at(ssha, spath, line)
                f = RK.canon(name) if name else None
                if f and f in code.functions:
                    out.append((f"{doc}#{d['id']}", f))
                    rows_with.add(d["id"])
                else:
                    SITE_FAIL["unresolved"] += 1
    return out, rows_with


def files_edges_cell(sha: str, code: "Code"):
    """POST-HOC (G2f-cell, added after the pre-registered arms ran, because no registry row at
    any cut carries a `sha:path:line` site): each row's Files cell -> the functions it names
    that the store copy says are defined in a code path the same cell names."""
    out, rows_with = [], set()
    for path, doc in (("workflow/bug_registry.md", "bug_registry"), ("workflow/finished/bugs.md", "finished-bugs")):
        for d in R.registry_rows(R.show(sha, path) or ""):
            cell = d["files"]
            names = {RK.canon(x) for x in RK.idents(cell)}
            for fp in R.paths_in(cell):
                for f in code.defined_in.get(fp, set()) & names:
                    out.append((f"{doc}#{d['id']}", f))
                    rows_with.add(d["id"])
    return out, rows_with


# ---------------------------------------------------------------- the walk
def walk(seeds: set[str], nbrs, H: int):
    """(dist, counts): min hop per node up to H, and per length L the number of walks of
    length L from the seeds to each node."""
    dist = {s: 0 for s in seeds}
    counts = []
    cur = {s: 1.0 for s in seeds}
    for L in range(1, H + 1):
        nxt = defaultdict(float)
        for u, w in cur.items():
            for v in nbrs(u):
                nxt[v] += w
        for v in nxt:
            if v not in dist:
                dist[v] = L
        counts.append(nxt)
        cur = nxt
    return dist, counts


def path_score(nodes, counts, H: int) -> float:
    """Sum over L = 1..H of 0.5^(L-1) x walks of length L ending at the item's nodes."""
    return sum(0.5 ** L * counts[L].get(n, 0.0) for L in range(H) for n in nodes)


def reachable(seeds: set[str], nbrs) -> set[str]:
    seen, todo = set(seeds), list(seeds)
    while todo:
        u = todo.pop()
        for v in nbrs(u):
            if v not in seen:
                seen.add(v)
                todo.append(v)
    return seen


def item_nodes(it: dict, g: "Gmd") -> set[str]:
    k = it["key"]
    if it["kind"] == "registry":
        return {f"bug_registry#{k}", f"finished-bugs#{k}"}
    if "#" in k:
        return {k}
    r = g.by_id.get(k) or g.by_id.get(k.lower())
    d = r["doc"] if r else k
    return {d} | ({f"{d}#{a}" for a in r["anchors"]} if r else set())


# ---------------------------------------------------------------- main
ARMS = ("B0", "S", "G1", "G1s", "G2", "G2-h3", "G2f", "G2f-h3", "G2-nohub", "G2f-nohub", "G2f-cell")
# G2f-cell is POST-HOC (files_edges_cell).


def main():
    if "--map" in sys.argv:
        write_map()
        return
    reports = R.load_reports()
    mem_items = R.load_memory_items()
    gists = {k: g for k, g in R.tsv("prior_gists.tsv")}
    rows = R.tsv("rows.tsv")
    ref = {r["id"]: r for r in json.load(open(R.ROOT / "replay-results.json"))}
    ref_arms = {r["id"]: r for r in json.load(open(R.ROOT / "arms-results.json"))["rows"]}
    graph_map = R.load_graph()
    men, code = Mentions(), Code()
    print(f"store copy: mentions edges {men.edges}, functions {len(code.functions)}, call pairs {code.pairs}",
          file=sys.stderr)
    hub_paths = set(R.HUB_FILES)
    repo_cache, gmd_cache, results, diag = {}, {}, [], {}
    for r in rows:
        rid, source, cls, authors, priors = (r + [""] * 6)[:5]
        pool_priors = [p for p in priors.split("|") if p and not p.startswith("NOPOOL:")]
        row = {"id": rid, "class": cls, "authors": []}
        for name in [a for a in authors.split(",") if a]:
            info = R.author_info(name)
            if not info or not info["ts"]:
                continue
            sha = R.commit_at(info["ts"])
            cut_date = datetime.fromtimestamp(info["ts"], timezone.utc).strftime("%Y-%m-%d")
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
            keys = {it["key"]: it for it in pool}
            if not any(p in keys for p in pool_priors):
                continue
            by_strength = sorted(pool, key=lambda it: (-it["strength"], it["key"]))
            arow = {"name": name, "cut": cut_date, "sha": sha[:8], "v": {}, "pool": len(pool), "scope": {}}
            orders = {"B0": by_strength}
            # S (the headline), recomputed to check the pool
            areas_c, areas_f = R.cue(name, info, True)
            sc = []
            for it in pool:
                ov = len(it["areas"] & areas_c)
                if ov or not it["areas"]:
                    sc.append((0 if ov else 1, -it["strength"], -ov, it["key"], it))
            orders["S"] = [c[4] for c in sorted(sc, key=lambda c: c[:4])]
            # G1 and G1s
            g1 = set().union(*[graph_map.get(c, set()) for c in R.graph_concepts(areas_f)])
            orders["G1"] = [it for it in by_strength if it["key"] in g1]
            cfiles, ctext = R.cue_full(name, info)
            fn_seeds = {i for i in RK.idents(ctext) if len(i) >= 4 and i in code.functions}
            g1s = g1 | men.lessons_of(set().union(*[men.by_canon.get(f, set()) for f in fn_seeds]))
            orders["G1s"] = [it for it in by_strength if it["key"] in g1s]
            mod_c = set().union(*[men.by_name.get(c, set()) for c in R.graph_concepts(areas_f)])
            h1, _, h3 = men.hops(mod_c)
            k1 = {men.ekey[e] for e in h1 if e in men.ekey} & set(keys)
            k3 = k1 | ({men.ekey[e] for e in h3 if e in men.ekey} & set(keys))
            arow["scope"]["G1"] = [len(k1), len(k1), len(k3)]
            arow["scope"]["G1s"] = [len(g1s & set(keys))] * 3
            # G2 / G2f
            if sha not in gmd_cache:
                recs = [rec for _, rec in blob_records(tree_blobs(sha)) if rec] + memory_records(cut_date)
                fe, rows_with = files_edges(sha, code)
                fe2, rows_with2 = files_edges_cell(sha, code)
                gmd_cache[sha] = {"g": Gmd(recs), "gh": Gmd(recs, hub_paths), "fe": fe, "rows_with": rows_with,
                                  "fe2": fe2}
                diag[sha] = {"cut": cut_date, "docs": len(recs), "edge_types": dict(gmd_cache[sha]["g"].types),
                             "files_edges": len(fe), "rows_with_sites": len(rows_with),
                             "cell_edges": len(fe2), "rows_with_cell": len(rows_with2)}
            gc = gmd_cache[sha]
            g = gc["g"]
            own = show_brief(name, sha)
            seeds_doc = set()
            brief_doc = None
            if own:
                rec = parse_text(own, f"workflow/agents/{name}.md", sha)
                if rec:
                    brief_doc = rec["doc"]
                    seeds_doc.add(brief_doc)
                    for owner, verb, tdoc, tanc in rec["rel"]:
                        seeds_doc |= spec_docs(g, tdoc)
                    for owner, tdoc, tanc in rec["wl"]:
                        seeds_doc |= spec_docs(g, tdoc)
            for p in hop_specs(name, info, sha):
                if p in g.path_doc:
                    seeds_doc.add(g.path_doc[p])
            for m in re.finditer(r"\[\[([^\]#|]+)(?:#[^\]|]*)?\]\]", info["prompt"]):
                seeds_doc |= spec_docs(g, m.group(1))
            seeds_fn = {f"fn:{f}" for p in cfiles if p.startswith("src/") for f in code.defined_in.get(p, ())}
            arow["seeds"] = {"brief_doc": bool(brief_doc), "docs": len(seeds_doc), "fns": len(seeds_fn),
                             "fn_seeds_g1s": len(fn_seeds)}
            fe_adj, fe2_adj = defaultdict(list), defaultdict(list)
            for rn, f in gc["fe"]:
                fe_adj[rn].append(f"fn:{f}")
                fe_adj[f"fn:{f}"].append(rn)
            for rn, f in gc["fe2"]:
                fe2_adj[rn].append(f"fn:{f}")
                fe2_adj[f"fn:{f}"].append(rn)

            def nb(gg, files):
                def f(u):
                    out = gg.adj.get(u, [])
                    if u.startswith("fn:"):
                        out = list(out) + [f"fn:{x}" for x in code.adj.get(u[3:], ())]
                    if files:
                        out = list(out) + (fe2_adj if files == "cell" else fe_adj).get(u, [])
                    return out
                return f

            inodes = {it["key"]: item_nodes(it, g) for it in pool}
            seeds = seeds_doc | seeds_fn
            for label, gg, files, H in (("G2", g, False, 2), ("G2-h3", g, False, 3), ("G2f", g, True, 2),
                                        ("G2f-h3", g, True, 3), ("G2-nohub", gc["gh"], False, 2),
                                        ("G2f-nohub", gc["gh"], True, 2), ("G2f-cell", g, "cell", 2)):
                dist, counts = walk(seeds, nb(gg, files), 3)
                sc2 = []
                for it in pool:
                    ds = [dist[n] for n in inodes[it["key"]] if n in dist]
                    if ds and min(ds) <= H:
                        s = path_score(inodes[it["key"]], counts, H)
                        sc2.append((-s, -it["strength"], it["key"], it, min(ds)))
                orders[label] = [x[3] for x in sorted(sc2, key=lambda x: x[:3])]
                if label in ("G2", "G2f", "G2f-cell"):
                    arow["scope"][label] = [sum(1 for it in pool if any(dist.get(n, 9) <= h for n in inodes[it["key"]]))
                                            for h in (1, 2, 3)]
                    reach_all = reachable(seeds, nb(gg, files))
                    arow.setdefault("ceiling", {})[label] = {
                        "items": sum(1 for it in pool if inodes[it["key"]] & reach_all),
                        "prior": any(inodes[p] & reach_all for p in pool_priors if p in inodes),
                        "nodes": len(reach_all)}
            for arm in ARMS:
                rank = {it["key"]: i + 1 for i, it in enumerate(orders[arm])}
                for b in BUDGETS:
                    inblock, used = A.fill(orders[arm], b)
                    ks = {it["key"] for it in inblock}
                    arow["v"][f"{arm}-{b}"] = {"hit": [p for p in pool_priors if p in ks],
                                               "items": len(inblock), "bytes": used,
                                               "rank": {p: rank.get(p) for p in pool_priors},
                                               "cand": len(orders[arm])}
            check(rid, name, arow, ref, ref_arms)
            row["authors"].append(arow)
        if row["authors"]:
            results.append(row)
    json.dump({"rows": results, "diag": diag}, open(R.ROOT / "graph-results.json", "w"), indent=1, default=list)
    report(results, diag, men, code, gmd_cache)


def hop_specs(name: str, info: dict, sha: str) -> set[str]:
    """The original's hop list: spec, plan and ADR paths the prompt or brief names, and the
    `task-...` ids they name that are a spec's stem, at the cut."""
    text = info["prompt"] + "\n" + (show_brief(name, sha) or "")
    out = {p for p in R.paths_in(text) if p.startswith(SPEC_PREFIX) and p.endswith(".md")}
    for sid in set(re.findall(r"\b(task-[\w.\-]+?)(?:#|\b)", text)):
        out |= {p for p in R.tree(sha) if p.startswith(SPEC_PREFIX) and Path(p).stem == sid}
    return out


def show_brief(name: str, sha: str) -> str | None:
    return R.show(sha, f"workflow/agents/{name}.md")


_TXT_REC: dict = {}


def parse_text(text: str, repo_path: str, sha: str):
    k = (repo_path, sha)
    if k not in _TXT_REC:
        d = BLOBS / "briefs" / sha[:8]
        d.mkdir(parents=True, exist_ok=True)
        f = d / Path(repo_path).name
        f.write_text(text)
        _TXT_REC[k] = parse_file(f, repo_path)
    return _TXT_REC[k]


def spec_docs(g: "Gmd", tdoc: str | None) -> set[str]:
    if not tdoc:
        return set()
    t = norm_doc(tdoc)
    r = g.by_id.get(t) or g.by_id.get(t.lower())
    return {r["doc"]} if r and r["path"].startswith(SPEC_PREFIX) else set()


def check(rid, name, arow, ref, ref_arms):
    """B0 and S must equal arms.py's; G1 must equal replay.py's graph-hop1 variant."""
    ra = next(a for a in ref_arms[rid]["authors"] if a.get("name") == name and a.get("inpool"))
    rr = next(a for a in ref[rid]["authors"] if a.get("name") == name and "v" in a)
    for b in BUDGETS:
        for arm, other in (("B0", ra["v"][f"B0-{b}"]), ("S", ra["v"][f"S-{b}"]),
                           ("G1", rr["v"][f"graph-hop1-{b}"])):
            mine = arow["v"][f"{arm}-{b}"]
            if sorted(mine["hit"]) != sorted(other["hit"]) or mine["items"] != other["items"] \
                    or mine["bytes"] != other["bytes"]:
                raise SystemExit(f"{arm} differs from its reference: {rid} {name} {b}")


def pct(xs, q):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(q * len(xs)))]


def report(results, diag, men, code, gmd_cache):
    def reached(row, arm, b):
        return any(a["v"][f"{arm}-{b}"]["hit"] for a in row["authors"])

    def best_rank(row, arm):
        rs = [x for a in row["authors"] for x in a["v"][f"{arm}-4096"]["rank"].values() if x]
        return min(rs) if rs else None

    print(f"in-pool rows: {len(results)}")
    print("B0 and S equal arms.py's, and G1 equals replay.py's graph-hop1 variant, for every author and budget: yes")
    print()
    print("== reach per arm (Wilson 95%; G2f-cell is post-hoc)")
    for arm in ARMS:
        cells = []
        for b in BUDGETS:
            k = sum(reached(r, arm, b) for r in results)
            lo, hi = R.wilson(k, len(results))
            cells.append(f"{b // 1024}K {k}/{len(results)} [{lo:.2f},{hi:.2f}]")
        ret = [sum(reached(r, arm, b) for r in results if r["class"] == "retrieval-miss") for b in BUDGETS]
        sal = [sum(reached(r, arm, b) for r in results if r["class"] == "salience-miss") for b in BUDGETS]
        ranks = sorted(best_rank(r, arm) or 10**6 for r in results)
        print(f"  {arm:9s} " + "; ".join(cells) + f"; retrieval {'/'.join(map(str, ret))}, salience "
              f"{'/'.join(map(str, sal))}; prior rank median {ranks[len(ranks) // 2]}, in scope "
              f"{sum(x < 10**6 for x in ranks)}")
    print()
    print("== pairs: both / first only / second only; exact McNemar two-sided p")
    pairs = [("B0", a) for a in ("G1", "G1s", "G2", "G2f", "G2-h3", "G2f-h3", "G2-nohub", "G2f-nohub")] + \
            [("G1", "G2"), ("G1", "G2f"), ("G2", "G2f"), ("S", "G1"), ("S", "G2"), ("B0", "G2f-cell"),
             ("G2", "G2f-cell"), ("G1", "G2f-cell")]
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
    print(f"== scope size per author block ({len(blocks)} blocks), pool items within 1 / 2 / 3 hops: median, max")
    for lab in ("G1", "G1s", "G2", "G2f", "G2f-cell"):
        cols = list(zip(*[a["scope"][lab] for a in blocks.values()]))
        print(f"  {lab}: " + "; ".join(f"{h} hop {pct(c, 0.5)} / {max(c)}" for h, c in zip((1, 2, 3), cols))
              + f"  (pool median {pct([a['pool'] for a in blocks.values()], 0.5)})")
    print("  (G1 is bipartite: hop 1 = lessons that mention a seed module, hop 2 = their concepts, hop 3 = "
          "lessons sharing a concept with them; G1s is reported at its one scope)")
    for lab in ("G2", "G2f", "G2f-cell"):
        ce = [a["ceiling"][lab] for a in blocks.values()]
        rowsp = sum(any(a["ceiling"][lab]["prior"] for a in r["authors"]) for r in results)
        print(f"  ceiling {lab}: pool items with any path to the seeds, median {pct([c['items'] for c in ce], 0.5)} "
              f"(max {max(c['items'] for c in ce)}); graph nodes reachable median {pct([c['nodes'] for c in ce], 0.5)}; "
              f"rows whose prior has any path: {rowsp}/{len(results)}")
    sd = [a["seeds"] for a in blocks.values()]
    print(f"  seeds: brief doc found {sum(s['brief_doc'] for s in sd)}/{len(sd)}; doc seeds median "
          f"{pct([s['docs'] for s in sd], 0.5)}; function seeds median {pct([s['fns'] for s in sd], 0.5)} "
          f"(G1s name seeds median {pct([s['fn_seeds_g1s'] for s in sd], 0.5)})")
    print()
    print("== the structural graph per cut: docs parsed, edges by type, Files-site edges (G2f)")
    for sha, d in sorted(diag.items(), key=lambda x: x[1]["cut"]):
        et = d["edge_types"]
        rel = sum(v for k, v in et.items() if k.startswith("rel:"))
        print(f"  {d['cut']} {sha[:8]} docs {d['docs']}; rel {rel}, wikilink {et.get('wikilink', 0)}, import "
              f"{et.get('import', 0)}, contains {et.get('contains', 0)}; Files-site edges {d['files_edges']} "
              f"from {d['rows_with_sites']} rows; post-hoc Files-cell edges {d['cell_edges']} from "
              f"{d['rows_with_cell']} rows")
    if PARSE_FAIL:
        print(f"  parse failures: {len(PARSE_FAIL)} files (counted, left out)")
    print(f"  Files sites unresolved to a known function: {SITE_FAIL['unresolved']}; syntax errors {SITE_FAIL['syntax']}")
    print()
    print("== degree")
    deg_m = [len(v) for v in men.ent_c.values()] + [len(v) for v in men.c_ent.values()]
    hubs_m = sorted(((len(v), men.cname.get(c, str(c))) for c, v in men.c_ent.items()), reverse=True)[:10]
    print(f"  mentions graph (store copy, partition 4): nodes {len(deg_m)}, edges {men.edges}; degree median "
          f"{pct(deg_m, 0.5)}, p99 {pct(deg_m, 0.99)}, max {max(deg_m)}")
    print(f"    top 10 hubs: {[(n, d) for d, n in hubs_m]}")
    last = max(diag, key=lambda s: diag[s]["cut"])
    g = gmd_cache[last]["g"]
    deg = Counter()
    for u, vs in g.adj.items():
        for v in vs:
            deg[u] += 1
            deg[v] += 1
    for rn, f in gmd_cache[last]["fe"]:
        deg[rn] += 1
        deg[f"fn:{f}"] += 1
    for f, vs in code.adj.items():
        deg[f"fn:{f}"] += len(vs)
    dv = list(deg.values())
    print(f"  structural graph G2f at the last cut {diag[last]['cut']}: nodes {len(dv)}; degree median {pct(dv, 0.5)}, "
          f"p99 {pct(dv, 0.99)}, max {max(dv)}")
    print(f"    top 10 hubs: {deg.most_common(10)}")
    gd = Counter()
    for u, vs in g.adj.items():
        for v in vs:
            gd[u] += 1
            gd[v] += 1
    gv = list(gd.values())
    print(f"    GMD part only: nodes {len(gv)}; degree median {pct(gv, 0.5)}, p99 {pct(gv, 0.99)}, max {max(gv)}")
    cv = [len(v) for v in code.adj.values()]
    print(f"    call graph part only: functions with a call edge {len(cv)}; degree median {pct(cv, 0.5)}, "
          f"p99 {pct(cv, 0.99)}, max {max(cv)}; undirected pairs {code.pairs}")
    print()
    print("== per row: class | B0 | S | G1 | G1s | G2 | G2f | G2-h3 | G2f-h3 | G2f-cell (post-hoc) (1/2/4K) | "
          "prior rank G1 / G2 / G2f")
    for r in results:
        bits = {arm: "".join("1" if reached(r, arm, b) else "0" for b in BUDGETS) for arm in ARMS}
        print(f"  {r['id']} | {r['class'][:3]} | {bits['B0']} | {bits['S']} | {bits['G1']} | {bits['G1s']} | "
              f"{bits['G2']} | {bits['G2f']} | {bits['G2-h3']} | {bits['G2f-h3']} | {bits['G2f-cell']} | "
              f"{best_rank(r, 'G1')} / {best_rank(r, 'G2')} / {best_rank(r, 'G2f')}")


if __name__ == "__main__":
    main()
