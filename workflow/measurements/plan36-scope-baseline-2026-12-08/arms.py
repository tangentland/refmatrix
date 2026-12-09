"""rep-scope's arms on plan 36.5's replay (the user, 2026-12-08): does the scoped block beat an
unscoped one of the same bytes, and do stale marks or a stale demotion change what it holds?

Why: plan-36's scope work (36.9, 36.10) and the read-time-drift proposal rest on the scoped
block being better than no scope at all. rep-365's replay measured the scoped block alone
(11 and 13 of 46 at 2 and 4 KB). This script adds, on the same harness and the same pool:
B0 (every pool item by strength, no area filter), S+M (S with a 24 B drift mark on each stale
item, inside the budget) and S+D (S with stale items after fresh ones in each tier), under the
pre-registration in `plan36-scope-baseline-2026-12-08.md#prereg`.

It imports `replay.py` (pool, strength, cue, areas, fill) rather than copying it, and checks
that its S equals `replay.py`'s headline row for row from `R365_ROOT/replay-results.json`.
Inputs as replay.py's (R365_ROOT/mem, R365_ROOT/prompts.json), read-only. Prints ids, ranks,
counts and bytes only.
"""
from __future__ import annotations

import json
import math
import re
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "plan36-replay-2026-12-07"))
import replay as R  # noqa: E402

BUDGETS = R.BUDGETS
HEADER = len("Lessons for this brief's areas (gist, id):\n".encode())
MARK_BYTES = 24
ARMS = ("B0", "S", "S+M", "S+D", "S+Ds")
# S+Ds is POST-HOC (added after the pre-registered arms ran): S+D demoting only the strict
# diagnostic's stale items (a path gone by the cut, a site recorded before it), because the
# literal rule's top stale items name paths this repo never tracked.
CODE_PREFIX = ("src/", "tests/", "scripts/", "mod/", "tools/", "eval/", ".claude/")

# ---------------------------------------------------------------- the stale proxy
QUAL = re.compile(r"((?:[\w.\-~/]+/)?[\w.\-]+\.(?:py|sh|ts|js))::([A-Za-z_<][\w.<>]*)")
SHA_SITE = re.compile(r"`([0-9a-f]{7,40}):((?:[\w.\-~]+/)*[\w.\-]+\.\w+):(\d+)`"
                      r"(?:,?\s*\(`([^`]+)`\))?(?:,?\s*\"((?:[^\"\\]|\\.)*)\")?")


def strip(p: str) -> str:
    return R.PREFIX.sub("", p)


def is_code(p: str) -> bool:
    return p.startswith(CODE_PREFIX)


@lru_cache(None)
def parse_code(text: str):
    """(code paths, sites) named in an item's text. A site is (kind, path, sha, qualname,
    locator lines)."""
    paths = {p for p in R.paths_in(text) if is_code(p)}
    sites = []
    for m in SHA_SITE.finditer(text):
        p = strip(m.group(2))
        if is_code(p):
            loc = m.group(5)
            lines = tuple(x.strip() for x in loc.replace('\\"', '"').split("⏎")) if loc else ()
            sites.append(("sha", p, m.group(1), m.group(4), tuple(x for x in lines if x)))
    for m in QUAL.finditer(text):
        p = strip(m.group(1))
        if is_code(p):
            sites.append(("qual", p, None, m.group(2), ()))
    return frozenset(paths), tuple(sites)


@lru_cache(None)
def tree_set(sha: str) -> frozenset:
    return frozenset(R.tree(sha))


@lru_cache(None)
def first_add_ts(path: str) -> float | None:
    """Earliest commit time that added `path` in this clone's history, or None."""
    out = R.git("log", "--all", "--diff-filter=A", "--format=%ct", "--", path, ok=True) or ""
    ts = [int(x) for x in out.split()]
    return float(min(ts)) if ts else None


@lru_cache(None)
def is_ancestor(a: str, b: str) -> bool:
    """True when commit `a` is an ancestor of `b`; a sha this clone lacks is counted, not hidden."""
    r = subprocess.run(["git", "-C", str(R.REPO), "merge-base", "--is-ancestor", a, b],
                       capture_output=True)
    if r.returncode not in (0, 1):
        UNKNOWN_SHA[a] += 1
    return r.returncode == 0


def defined(text: str, path: str, qual: str) -> bool:
    if qual == "<module>":
        return True
    name = qual.split(".")[-1]
    if path.endswith(".py"):
        return re.search(rf"^\s*(?:async\s+)?(?:def|class)\s+{re.escape(name)}\b", text, re.M) is not None
    return name in text


@lru_cache(None)
def stale_of(text: str, sha: str, cut_ts: float):
    """(type or None, strict) for an item's text at the cut. type: 'path' when a named code
    path is absent at the cut, else 'site' when a site no longer resolves. strict (the
    diagnostic): a stale path that existed before the cut (gone), or a sha site recorded at an
    ancestor of the cut that no longer resolves."""
    paths, sites = parse_code(text)
    tr = tree_set(sha)
    typ, strict = None, False
    for p in paths:
        if p not in tr:
            typ = "path"
            fa = first_add_ts(p)
            if fa is not None and fa < cut_ts:
                strict = True
    for kind, p, ssha, qual, lines in sites:
        if p not in tr:
            bad = True
        else:
            ft = R.show(sha, p) or ""
            if lines:
                bad = any(x not in ft for x in lines)
            elif qual:
                bad = not defined(ft, p, qual)
            else:
                bad = False
        if bad:
            typ = typ or "site"
            if kind == "sha" and is_ancestor(ssha, sha):
                strict = True
            elif p not in tr:
                fa = first_add_ts(p)
                if fa is not None and fa < cut_ts:
                    strict = True
    return typ, strict


UNKNOWN_SHA: Counter = Counter()


# ---------------------------------------------------------------- the fill
def line_of(it, marked: bool) -> bytes:
    s = f"- {it['gist']} ({it['key'].replace('impression_bsd_', '')})"
    if marked and it["stale"]:
        mark = f" [drift {it['stale']} {it['at']}]"
        assert len(mark.encode()) == MARK_BYTES, mark
        s += mark
    return (s + "\n").encode()


def fill(cands, b: int, marked: bool = False):
    used, inblock = HEADER, []
    for it in cands:
        n = len(line_of(it, marked))
        if used + n > b:
            break
        used += n
        inblock.append(it)
    return inblock, used


def mcnemar(b: int, c: int) -> float:
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n)


# ---------------------------------------------------------------- main
def main():
    reports = R.load_reports()
    mem_items = R.load_memory_items()
    rows = R.tsv("rows.tsv")
    gists = {k: g for k, g in R.tsv("prior_gists.tsv")}
    ref = {r["id"]: r for r in json.load(open(R.ROOT / "replay-results.json"))}
    repo_cache, results, cut_stats = {}, [], {}
    for r in rows:
        rid, source, cls, authors, priors = (r + [""] * 6)[:5]
        priors = [p for p in priors.split("|") if p]
        pool_priors = [p for p in priors if not p.startswith("NOPOOL:")]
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
            for it in pool:  # replay.py's final strength rule, verbatim in effect
                sight = set()
                for a in it["alias"]:
                    sight |= {n for d, n in reports.get(a.lower(), ()) if d < cut_date}
                it["strength"] = it.get("seen", 1) if it["kind"] == "registry" else 1 + len(sight)
                it["areas"] = R.areas_in(it["text"])
                if it["key"] in gists:
                    it["gist"] = gists[it["key"]]
                typ, strict = stale_of(it["text"] + "\n" + it.get("src", ""), sha, info["ts"])
                it["stale"], it["strict"] = typ, strict
                it["at"] = it["created"] if it["created"] != "0000-00-00" else cut_date
            keys = {it["key"] for it in pool}
            if not any(p in keys for p in pool_priors):
                row["authors"].append({"name": name, "inpool": False})
                continue
            if sha not in cut_stats:
                kinds = Counter(it["kind"] for it in pool)
                st = Counter(it["kind"] for it in pool if it["stale"])
                ss = Counter(it["kind"] for it in pool if it["strict"])
                cut_stats[sha] = {"cut": cut_date, "pool": len(pool), "stale": sum(st.values()),
                                  "strict": sum(ss.values()), "kinds": dict(kinds),
                                  "stale_kinds": dict(st), "strict_kinds": dict(ss),
                                  "types": dict(Counter(it["stale"] for it in pool if it["stale"]))}
            areas_c, _ = R.cue(name, info, True)
            scand = []
            for it in pool:
                ov = len(it["areas"] & areas_c)
                if ov:
                    tier = 0
                elif not it["areas"]:
                    tier = 1
                else:
                    continue
                scand.append((tier, -it["strength"], -ov, it["key"], it))
            orders = {
                "B0": sorted(pool, key=lambda it: (-it["strength"], it["key"])),
                "S": [c[4] for c in sorted(scand, key=lambda c: c[:4])],
                "S+D": [c[4] for c in sorted(scand, key=lambda c: (c[0], bool(c[4]["stale"]), c[1], c[2], c[3]))],
                "S+Ds": [c[4] for c in sorted(scand, key=lambda c: (c[0], c[4]["strict"], c[1], c[2], c[3]))],
            }
            orders["S+M"] = orders["S"]
            arow = {"name": name, "cut": cut_date, "sha": sha[:8], "inpool": True, "v": {},
                    "pool": len(pool), "cand_S": len(scand)}
            for arm in ARMS:
                rank = {it["key"]: i + 1 for i, it in enumerate(orders[arm])}
                for b in BUDGETS:
                    inblock, used = fill(orders[arm], b, marked=(arm == "S+M"))
                    ks = {it["key"] for it in inblock}
                    nst = sum(1 for it in inblock if it["stale"])
                    arow["v"][f"{arm}-{b}"] = {
                        "hit": [p for p in pool_priors if p in ks], "items": len(inblock),
                        "bytes": used, "stale": nst,
                        "strict": sum(1 for it in inblock if it["strict"]),
                        "mark_bytes": MARK_BYTES * nst if arm == "S+M" else 0,
                        "stale_ids": sorted(f"{it['key']}:{it['stale']}{'*' if it['strict'] else ''}"
                                            for it in inblock if it["stale"]),
                        "rank": {p: rank.get(p) for p in pool_priors}}
            # S must equal replay.py's headline for this author
            refa = next((a for a in ref[rid]["authors"] if a.get("name") == name and "v" in a), None)
            for b in BUDGETS:
                hv = refa["v"][f"hop1-mode0-gen1-fine0-{b}"]
                mine = arow["v"][f"S-{b}"]
                if (sorted(hv["hit"]) != sorted(mine["hit"]) or hv["items"] != mine["items"]
                        or hv["bytes"] != mine["bytes"]):
                    raise SystemExit(f"S differs from replay.py's headline: {rid} {name} {b}")
            row["authors"].append(arow)
        results.append(row)
    json.dump({"rows": results, "cuts": cut_stats}, open(R.ROOT / "arms-results.json", "w"),
              indent=1, default=list)
    report(results, cut_stats)


def report(results, cut_stats):
    def auth(row):
        return [a for a in row["authors"] if a.get("inpool")]

    inpool = [r for r in results if auth(r)]

    def reached(row, arm, b):
        return any(a["v"][f"{arm}-{b}"]["hit"] for a in auth(row))

    def best_rank(row, arm):
        rs = [x for a in auth(row) for x in a["v"][f"{arm}-4096"]["rank"].values() if x]
        return min(rs) if rs else None

    print(f"in-pool rows: {len(inpool)} (retrieval {sum(r['class'] == 'retrieval-miss' for r in inpool)}, "
          f"salience {sum(r['class'] == 'salience-miss' for r in inpool)})")
    print("S equals replay.py's headline (hop1-mode0-gen1-fine0) for every author and budget: yes")
    print()
    print("== reach per arm (Wilson 95%; S+Ds is post-hoc, not pre-registered)")
    for arm in ARMS:
        for label, sub in (("all", inpool),
                           ("retrieval", [r for r in inpool if r["class"] == "retrieval-miss"]),
                           ("salience", [r for r in inpool if r["class"] == "salience-miss"])):
            cells = []
            for b in BUDGETS:
                k = sum(reached(r, arm, b) for r in sub)
                lo, hi = R.wilson(k, len(sub))
                cells.append(f"{b // 1024}K {k}/{len(sub)} [{lo:.2f},{hi:.2f}]")
            print(f"  {arm:4s} {label:9s} " + "; ".join(cells))
        ranks = sorted(best_rank(r, arm) or 10**6 for r in inpool)
        print(f"  {arm:4s} prior best rank median {ranks[len(ranks) // 2]}; <= 16: "
              f"{sum(x <= 16 for x in ranks)}, <= 32: {sum(x <= 32 for x in ranks)}, unranked "
              f"{sum(x == 10**6 for x in ranks)}")
    print()
    print("== pairs: both / first only / second only; exact McNemar two-sided p")
    for a1, a2 in (("B0", "S"), ("S", "S+M"), ("S", "S+D"), ("B0", "S+D"), ("S", "S+Ds")):
        for b in BUDGETS:
            x = {r["id"] for r in inpool if reached(r, a1, b)}
            y = {r["id"] for r in inpool if reached(r, a2, b)}
            p = mcnemar(len(x - y), len(y - x))
            print(f"  {a1} vs {a2} {b // 1024}K: both {len(x & y)}, {a1} only {len(x - y)}, "
                  f"{a2} only {len(y - x)}; p = {p:.4f}")
            if x ^ y:
                print(f"    {a1} only: {sorted(x - y)}; {a2} only: {sorted(y - x)}")
    print()
    print("== reached rows per arm at 2K and 4K")
    for arm in ARMS:
        for b in (2048, 4096):
            print(f"  {arm} {b // 1024}K: {sorted(r['id'] for r in inpool if reached(r, arm, b))}")
    print()
    print("== stale items in the blocks (distinct author blocks of the in-pool rows)")
    blocks = {}
    for r in inpool:
        for a in auth(r):
            blocks[a["name"]] = a
    print(f"  author blocks: {len(blocks)}")
    for arm in ARMS:
        for b in BUDGETS:
            vs = [a["v"][f"{arm}-{b}"] for a in blocks.values()]
            items = sum(v["items"] for v in vs)
            st = sum(v["stale"] for v in vs)
            sx = sum(v["strict"] for v in vs)
            mb = sorted(v["mark_bytes"] for v in vs)
            share_b = sorted(v["mark_bytes"] / v["bytes"] for v in vs)
            line = (f"  {arm:4s} {b // 1024}K items {items}, stale {st} ({st / items:.1%}), strict {sx} "
                    f"({sx / items:.1%}); blocks with any stale {sum(v['stale'] > 0 for v in vs)}")
            if arm == "S+M":
                line += (f"; mark bytes median {mb[len(mb) // 2]}, max {mb[-1]}, total {sum(mb)}; "
                         f"share of block median {share_b[len(share_b) // 2]:.1%}, max {share_b[-1]:.1%}")
            print(line)
    ids = Counter()
    for a in blocks.values():
        for s in a["v"]["S-4096"]["stale_ids"]:
            ids[s] += 1
    print("  stale ids in S's 4K blocks (blocks holding it; * = strict):")
    for k, n in ids.most_common():
        print(f"    {n:3d} {k}")
    print()
    print("== the pool's stale count at each cut (literal rule; strict in brackets)")
    for sha, c in sorted(cut_stats.items(), key=lambda x: x[1]["cut"]):
        print(f"  {c['cut']} {sha[:8]} pool {c['pool']}, stale {c['stale']} ({c['stale'] / c['pool']:.1%}) "
              f"[{c['strict']} ({c['strict'] / c['pool']:.1%})]; types {c['types']}; by kind "
              + ", ".join(f"{k} {c['stale_kinds'].get(k, 0)}/{n} [{c['strict_kinds'].get(k, 0)}]"
                          for k, n in sorted(c["kinds"].items())))
    sh = sorted(c["stale"] / c["pool"] for c in cut_stats.values())
    ss = sorted(c["strict"] / c["pool"] for c in cut_stats.values())
    print(f"  cuts {len(sh)}; stale share median {sh[len(sh) // 2]:.1%} (range {sh[0]:.1%}-{sh[-1]:.1%}); "
          f"strict median {ss[len(ss) // 2]:.1%} (range {ss[0]:.1%}-{ss[-1]:.1%})")
    if UNKNOWN_SHA:
        print(f"  site shas not in this clone (counted as not ancestors): {sum(UNKNOWN_SHA.values())} "
              f"uses of {len(UNKNOWN_SHA)} shas")
    print()
    print("== per row: class | S 1/2/4K | B0 | S+M | S+D | S+Ds (post-hoc) | best rank S / B0 / S+D")
    for r in inpool:
        bits = {arm: "".join("1" if reached(r, arm, b) else "0" for b in BUDGETS) for arm in ARMS}
        print(f"  {r['id']} | {r['class'][:3]} | {bits['S']} | {bits['B0']} | {bits['S+M']} | "
              f"{bits['S+D']} | {bits['S+Ds']} | {best_rank(r, 'S')} / {best_rank(r, 'B0')} / {best_rank(r, 'S+D')}")


if __name__ == "__main__":
    main()
