"""meas-struct arm 1 (L616 (2)): the split block SP on the confirmation's 89 rows, in gist form
(it must reproduce [[plan36-confirm-2026-12-08]]'s 32 of 89 at 4 KB) and in relational form,
pre-registered in `plan36-structure-2026-12-08.md#prereg`.

Why: the user asked for "context in relational form" (typed edges, one per line). The lesson
block's content stays the same items in the same orders; only each item's rendering changes, so
the reach difference is what the form costs or saves in bytes.

How: the pool, strength, gists, the S order, R1u's BM25 order and the split fill are the
harness's own (`replay.py`, `arms.py`, `lexical.bm25_order` and `lexical.fill_split`, imported,
not copied); `confirm.py`'s wrapper supplies the 89 rows. The relational fill is `fill_split`
with the line function swapped. No lexical or call graph is built (SP needs neither). Inputs as
the harness's (R365_ROOT), read-only. Prints ids, counts, ranks and bytes only.
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "plan36-scope-baseline-2026-12-08"
sys.path.insert(0, str(HERE.parent / "plan36-replay-2026-12-07"))
sys.path.insert(0, str(BASE))
import confirm as C  # noqa: E402  (wraps replay.tsv: the 89 rows and both gist files)
import replay as R  # noqa: E402
import arms as A  # noqa: E402
import lexical as LX  # noqa: E402

REL = re.compile(r"^rel:\s*([\w-]+)\s*->\s*\[\[([^\]\n]+)\]\]", re.M)
MAX_REL, MAX_PATHS = 2, 2


def sid(it) -> str:
    return it["key"].replace("impression_bsd_", "")


def ordered_paths(text: str) -> list[str]:
    """Repo paths and module references in first-occurrence order (replay.paths_in is a set)."""
    hits = []
    for m in R.PATH.finditer(text):
        hits.append((m.start(), R.PREFIX.sub("", m.group(0))))
    for m in R.MODREF.finditer(text):
        if m.group(1) in R.MOD_AREA and m.group(2) not in R.NOT_ATTR:
            hits.append((m.start(), R.SRC + m.group(1) + ".py"))
    for m in R.TESTREF.finditer(text):
        hits.append((m.start(), "tests/" + m.group(1) + ".py"))
    return list(dict.fromkeys(p for _, p in sorted(hits)))


def rel_lines(it) -> bytes:
    """The item as typed edges, one per line: `<id> rule <gist>`, then up to two `rel:` edges of
    its own text (`<id> <verb> <target>`), then up to two `<id> applies-to <path>` (the paths its
    text names; a registry row's are its Files cell's)."""
    s = sid(it)
    out = [f"{s} rule {it['gist']}"]
    for verb, tgt in REL.findall(it.get("text", ""))[:MAX_REL]:
        out.append(f"{s} {verb} {tgt}")
    for p in ordered_paths(it.get("text", ""))[:MAX_PATHS]:
        out.append(f"{s} applies-to {p}")
    return ("\n".join(out) + "\n").encode()


def fill_split_with(first, second, b: int, line_of):
    """lexical.fill_split with the line function as a parameter (same header, same halves, same
    stop at the first item that does not fit)."""
    used, inblock, ks = A.HEADER, [], set()
    for it in first:
        n = len(line_of(it))
        if used + n > b // 2:
            break
        used += n
        inblock.append(it)
        ks.add(it["key"])
    for it in second:
        if it["key"] in ks:
            continue
        n = len(line_of(it))
        if used + n > b:
            break
        used += n
        inblock.append(it)
        ks.add(it["key"])
    return inblock, used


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
            sc = []
            for it in pool:
                ov = len(it["areas"] & areas_c)
                if ov or not it["areas"]:
                    sc.append((0 if ov else 1, -it["strength"], -ov, it["key"], it))
            S = [x[4] for x in sorted(sc, key=lambda x: x[:4])]
            _, ctext = R.cue_full(name, info)
            R1u = LX.bm25_order(pool, keys, ctext)
            a = {"name": name, "cut": cut_date, "v": {}}
            for b in R.BUDGETS:
                for form, fn in (("gist", None), ("rel", rel_lines)):
                    if fn is None:
                        inblock, used = LX.fill_split(S, R1u, b)
                    else:
                        inblock, used = fill_split_with(S, R1u, b, fn)
                    ks = {it["key"] for it in inblock}
                    a["v"][f"SP-{form}-{b}"] = {"hit": [p for p in pool_priors if p in ks],
                                                 "items": len(inblock), "bytes": used}
            auths.append(a)
        if auths:
            results.append({"id": rid, "class": cls, "authors": auths})
    json.dump(results, open(R.ROOT / "lessonfmt-results.json", "w"), indent=1)
    report(results)


def report(results):
    ext = C.ext_rows()
    ids = [r["id"] for r in results]
    new = {i for i in ids if i in ext}
    reach = {}
    for r in results:
        for k in r["authors"][0]["v"]:
            if any(a["v"][k]["hit"] for a in r["authors"]):
                reach.setdefault(k, set()).add(r["id"])
    n = len(ids)
    print(f"rows in pool {n} (new {len(new)})")
    print("== reach (Wilson 95%), items and median bytes per block")
    for form in ("gist", "rel"):
        for b in R.BUDGETS:
            k = f"SP-{form}-{b}"
            got = reach.get(k, set())
            lo, hi = R.wilson(len(got), n)
            its = sorted(a["v"][k]["items"] for r in results for a in r["authors"])
            by = sorted(a["v"][k]["bytes"] for r in results for a in r["authors"])
            print(f"  SP {form:4s} {b // 1024}K: {len(got)}/{n} [{lo:.2f},{hi:.2f}]; new rows {len(got & new)}/{len(new)}; "
                  f"items median {its[len(its) // 2]}; bytes median {by[len(by) // 2]}")
    print("== reproduction: SP gist against the confirmation's per-row SP bits (run-output-confirm-lexical.txt)")
    pub = {}
    for line in open(BASE / "run-output-confirm-lexical.txt"):
        f = [x.strip() for x in line.split("|")]
        if len(f) >= 6 and re.fullmatch(r"[01]{3}", f[5] or ""):
            pub[f[0]] = f[5]
    diff = 0
    for i in ids:
        mine = "".join("1" if i in reach.get(f"SP-gist-{b}", set()) else "0" for b in R.BUDGETS)
        if pub.get(i) != mine:
            diff += 1
            print(f"  DIFF {i}: published {pub.get(i)} mine {mine}")
    print(f"  published rows {len(pub)}; rows differing {diff}")
    print("== relational vs gist, paired (exact McNemar), not gated")
    for b in R.BUDGETS:
        g, rl = reach.get(f"SP-gist-{b}", set()), reach.get(f"SP-rel-{b}", set())
        p = C.mcnemar(len(rl - g), len(g - rl))
        print(f"  {b // 1024}K: rel {len(rl)} vs gist {len(g)}; rel only {len(rl - g)}, gist only {len(g - rl)}; "
              f"p = {p:.5f}; common {len(g & rl)}")
        print(f"    rel only: {sorted(rl - g)}")
        print(f"    gist only: {sorted(g - rl)}")
    print("== per row: SP gist 1/2/4K | SP rel 1/2/4K")
    for i in ids:
        bits = lambda f: "".join("1" if i in reach.get(f"SP-{f}-{b}", set()) else "0" for b in R.BUDGETS)
        print(f"  {i} | {bits('gist')} | {bits('rel')}")


if __name__ == "__main__":
    if sys.argv[1:] == ["report"]:
        report(json.load(open(R.ROOT / "lessonfmt-results.json")))
    else:
        main()
