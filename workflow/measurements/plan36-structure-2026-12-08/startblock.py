"""meas-struct A1-A3 (the lead; L619, L620): the start block at 1, 2, 4, 6 and 8 KB on the 89
rows, pre-registered in `plan36-structure-2026-12-08.md#prereg-a3` before any 6 or 8 KB arm or
SP-36.1 ran.

Why: 36.5 builds the split block with 36.1's area table (SP-36.1), and the user asked whether
the start block should be bigger (4, 6 or 8 KB). Arms: SP gist and relational (the harness's SP
and lessonfmt's relational lines), SP-36.1 (SP with 36.1's starting table and D6 brief mapping
in place of replay.py's area_of and cue; `process`, `gmd-docs` and the table's `shared` files
give no area), and B0 (every pool item by strength).

How: pool, strength, gists, R1u, the fills and the relational lines are imported from the
harness and `lessonfmt.py`. The 36.1 table is read from the spec's Appendix A at this clone's
HEAD. Inputs as the harness's (R365_ROOT), read-only. Prints ids, counts and bytes only.
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import lessonfmt as LF  # noqa: E402  (puts the harness on sys.path, wraps confirm's rows)
import replay as R  # noqa: E402
import arms as A  # noqa: E402
import lexical as LX  # noqa: E402
import confirm as C  # noqa: E402

BUDGETS = (1024, 2048, 4096, 6144, 8192)
SPEC = R.REPO / "workflow/plans/plan-36-context-exposure-tasks/task-36.1-code-areas.md"
NO_AREA = {"process", "gmd-docs"}


# ---------------------------------------------------------------- 36.1's table and matcher
def load_table():
    t = SPEC.read_text()
    blk = t[t.index("````markdown", t.index("{#starting-table}")):]
    blk = blk[: blk.index("\n````", 12)]
    shared = re.search(r"shared:\s*\[(.*?)\]", blk, re.S).group(1)
    shared = [s.strip() for s in shared.replace("\n", " ").split(",") if s.strip()]
    specs = re.findall(r'"([^"]+)"', re.search(r"specs:\s*\[(.*?)\]", blk, re.S).group(1))
    globs, area = [], None
    for line in blk.split("\n---", 2)[-1].splitlines():
        m = re.match(r"^## .*\{#([a-z0-9-]+)\}\s*$", line)
        if m:
            area = m.group(1)
            continue
        if area and line.startswith("- `"):
            globs += [(g, area) for g in re.findall(r"`([^`]+)`", line)]
    return globs, shared, specs


def glob_re(g: str):
    out, i, segs = "", 0, g.split("/")
    parts = []
    for s in segs:
        if s == "**":
            parts.append(None)
        else:
            parts.append(re.escape(s).replace(r"\*", "[^/]*").replace(r"\?", "[^/]"))
    rx = ""
    for k, p in enumerate(parts):
        if p is None:
            rx += "(?:[^/]+/)*" if k < len(parts) - 1 else ".*"
        else:
            rx += p + ("/" if k < len(parts) - 1 else "")
    return re.compile("^" + rx + "$")


GLOBS, SHARED, SPECS = load_table()
GRX = [(glob_re(g), g, a, len(re.split(r"[*?]", g, 1)[0])) for g, a in GLOBS]
SHARED_RX = [glob_re(g) for g in SHARED]
SPEC_RX = [glob_re(g) for g in SPECS]


@lru_cache(None)
def area36(path: str) -> str | None:
    """D2: the most specific matching glob's area; a tie goes to neither (None); shared files,
    `process` and `gmd-docs` give no area (A1)."""
    if any(r.match(path) for r in SHARED_RX):
        return None
    best, ties = None, set()
    for rx, g, a, spec in GRX:
        if rx.match(path):
            if best is None or spec > best[0]:
                best, ties = (spec, a), {a}
            elif spec == best[0]:
                ties.add(a)
    if best is None or len(ties) > 1:
        return None
    return None if best[1] in NO_AREA else best[1]


BASENAME = re.compile(r"(?<![\w/.-])([\w.-]+\.(?:py|md|sh|ts|js|json|toml|ya?ml))\b")
MODREF36 = re.compile(r"\b([a-z_][a-z0-9_]*)\.([A-Za-z_]\w*)")


@lru_cache(None)
def tracked(sha: str):
    paths = R.tree(sha)
    by_base, mod_stem = {}, {}
    for p in paths:
        by_base.setdefault(Path(p).name, []).append(p)
        if p.startswith("src/") and p.endswith(".py"):
            mod_stem.setdefault(Path(p).stem, []).append(p)
    return set(paths), by_base, mod_stem


def named36(text: str, sha: str) -> set[str]:
    """D6 step 3 and 5 at the cut: replay's path tokens, a bare basename that is one tracked file,
    and a `<stem>.<Name>` whose stem is one module."""
    tset, by_base, mod_stem = tracked(sha)
    out = {p for p in R.paths_in(text) if p in tset}
    for b in BASENAME.findall(text):
        if len(by_base.get(b, ())) == 1:
            out.add(by_base[b][0])
    for stem, attr in MODREF36.findall(text):
        if attr not in R.NOT_ATTR and len(mod_stem.get(stem, ())) == 1:
            out.add(mod_stem[stem][0])
    return out


def cue36(name: str, info: dict) -> set[str]:
    """D6: the prompt and its brief at the cut, one hop to every named file matching `specs`."""
    sha = R.commit_at(info["ts"])
    text = info["prompt"]
    own = R.show(sha, f"workflow/agents/{name}.md")
    if own:
        text += "\n" + own
    files = named36(text, sha)
    for p in list(files):
        if any(r.match(p) for r in SPEC_RX):
            st = R.show(sha, p)
            if st:
                files |= named36(st, sha)
    files.discard(f"workflow/agents/{name}.md")
    return {a for a in (area36(p) for p in files) if a}


@lru_cache(None)
def item_areas36(text: str) -> frozenset:
    return frozenset(a for a in (area36(p) for p in R.paths_in(text)) if a)


def main():
    reports = R.load_reports()
    mem_items = R.load_memory_items()
    gists = {k: g for k, g in R.tsv("prior_gists.tsv")}
    rows = R.tsv("rows.tsv")
    repo_cache, results = {}, []
    for r in rows:
        rid, source, cls, authors, priors = (r + [""] * 6)[:5]
        pool_priors = [p for p in priors.split("|") if p and not p.startswith("NOPOOL:")]
        auths = []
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
                src = it.get("src", it["text"])
                it["doc"] = it["gist"] + " " + src.encode()[:600].decode(errors="ignore")
            keys = {it["key"] for it in pool}
            if not any(p in keys for p in pool_priors):
                continue
            areas_c, _ = R.cue(name, info, True)

            def s_order(areas_of, cue_areas):
                sc = []
                for it in pool:
                    ia = areas_of(it)
                    ov = len(ia & cue_areas)
                    if ov or not ia:
                        sc.append((0 if ov else 1, -it["strength"], -ov, it["key"], it))
                return [x[4] for x in sorted(sc, key=lambda x: x[:4])]
            S = s_order(lambda it: it["areas"], areas_c)
            S36 = s_order(lambda it: item_areas36(it["text"]), cue36(name, info))
            _, ctext = R.cue_full(name, info)
            R1u = LX.bm25_order(pool, keys, ctext)
            B0 = sorted(pool, key=lambda it: (-it["strength"], it["key"]))
            a = {"name": name, "cut": cut_date, "v": {}}
            for b in BUDGETS:
                for arm, fn in (("SP", lambda: LX.fill_split(S, R1u, b)),
                                ("SP-rel", lambda: LF.fill_split_with(S, R1u, b, LF.rel_lines)),
                                ("SP-36.1", lambda: LX.fill_split(S36, R1u, b)),
                                ("B0", lambda: A.fill(B0, b))):
                    inblock, used = fn()
                    ks = {it["key"] for it in inblock}
                    a["v"][f"{arm}-{b}"] = {"hit": [p for p in pool_priors if p in ks],
                                             "items": len(inblock), "bytes": used}
            auths.append(a)
        if auths:
            results.append({"id": rid, "class": cls, "authors": auths})
    json.dump(results, open(R.ROOT / "startblock-results.json", "w"), indent=1)
    report(results)


ARMS = ("SP", "SP-rel", "SP-36.1", "B0")


def report(results):
    ext = C.ext_rows()
    ids = [r["id"] for r in results]
    new = {i for i in ids if i in ext}
    n = len(ids)
    reach = {}
    for r in results:
        for k in r["authors"][0]["v"]:
            reach.setdefault(k, set())
            if any(a["v"][k]["hit"] for a in r["authors"]):
                reach[k].add(r["id"])
    print(f"rows in pool {n} (new {len(new)})")
    print("== reach (Wilson 95%); new rows; mean bytes filled per author-block; mean items")
    for arm in ARMS:
        for b in BUDGETS:
            k = f"{arm}-{b}"
            lo, hi = R.wilson(len(reach[k]), n)
            by = [a["v"][k]["bytes"] for r in results for a in r["authors"]]
            it = [a["v"][k]["items"] for r in results for a in r["authors"]]
            print(f"  {arm:8s} {b // 1024}K: {len(reach[k])}/{n} [{lo:.2f},{hi:.2f}]; new {len(reach[k] & new)}/{len(new)}; "
                  f"bytes mean {sum(by) / len(by):.0f}; items mean {sum(it) / len(it):.1f}")
    print("== check: SP and SP-rel at 1/2/4K against run-output-lessonfmt.txt, B0 against the confirmation's 5/11/17")
    for arm, want in (("B0", (5, 11, 17)), ("SP", (11, 15, 32)), ("SP-rel", (5, 8, 15))):
        got = tuple(len(reach[f"{arm}-{b}"]) for b in BUDGETS[:3])
        print(f"  {arm}: {got} expected {want} -> {'same' if got == want else 'DIFFERENT'}")
    print("== B family (pre-registered A3), Holm at 0.05: larger vs smaller budget, same arm")
    fam = [(f"{arm} {hi // 1024}K vs {lo // 1024}K", arm, hi, lo) for arm in ARMS
           for hi, lo in ((6144, 4096), (8192, 6144), (8192, 4096))]
    tests, det = [], {}
    for name, arm, hi, lo in fam:
        x, y = reach[f"{arm}-{hi}"], reach[f"{arm}-{lo}"]
        bb, cc = len(x - y), len(y - x)
        p = C.mcnemar(bb, cc)
        tests.append((name, p, bb > cc))
        det[name] = (len(x), len(y), bb, cc, len(x & y))
    h = C.holm(tests)
    for name, *_ in fam:
        p, bar, rej, ok = h[name]
        nx, ny, bb, cc, com = det[name]
        print(f"  {name}: {nx} vs {ny}; larger only {bb}, smaller only {cc}, both {com}; p = {p:.5f}, bar {bar:.4f} -> "
              f"{'larger beats' if ok else ('rejected, smaller ahead' if rej else 'not rejected')}")
    for arm in ("SP-36.1", "SP"):
        beaten = {4096: h[f"{arm} 6K vs 4K"][3] or h[f"{arm} 8K vs 4K"][3], 6144: h[f"{arm} 8K vs 6K"][3], 8192: False}
        B = next(b for b in (4096, 6144, 8192) if not beaten[b])
        print(f"== B ({arm}{', deciding' if arm == 'SP-36.1' else ', beside it'}): {B // 1024} KB "
              f"(4K beaten {beaten[4096]}, 6K beaten {beaten[6144]})")
    print("== SP-36.1 vs SP, paired exact McNemar, descriptive (A1)")
    for b in BUDGETS:
        x, y = reach[f"SP-36.1-{b}"], reach[f"SP-{b}"]
        print(f"  {b // 1024}K: SP-36.1 {len(x)} vs SP {len(y)}; SP-36.1 only {len(x - y)}, SP only {len(y - x)}, "
              f"both {len(x & y)}; p = {C.mcnemar(len(x - y), len(y - x)):.5f}")
        print(f"    SP-36.1 only: {sorted(x - y)}; SP only: {sorted(y - x)}")
    print("== relational vs gist at 6 and 8 KB, descriptive")
    for b in (6144, 8192):
        x, y = reach[f"SP-rel-{b}"], reach[f"SP-{b}"]
        print(f"  {b // 1024}K: rel {len(x)} vs gist {len(y)}; rel only {len(x - y)}, gist only {len(y - x)}; "
              f"p = {C.mcnemar(len(x - y), len(y - x)):.5f}")
    print("== per row: SP | SP-rel | SP-36.1 | B0 (1/2/4/6/8K)")
    for i in ids:
        print(f"  {i} | " + " | ".join("".join("1" if i in reach[f"{a}-{b}"] else "0" for b in BUDGETS) for a in ARMS))


if __name__ == "__main__":
    if sys.argv[1:] == ["report"]:
        report(json.load(open(R.ROOT / "startblock-results.json")))
    else:
        main()
