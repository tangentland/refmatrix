"""A5's tables from R365_ROOT/replay-results-a5.json (written by `A5=1 replay.py`): reach per
pre-registered order at 2 and 4 KB, over all 46 in-pool rows, by class and by the prior's kind,
with Wilson intervals; prior ranks; and the per-row bits. Ids, counts and ranks only."""
from __future__ import annotations

import json
import os
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(os.environ["R365_ROOT"])
R = json.load(open(ROOT / "replay-results-a5.json"))
ORDERS = ("S0", "R1a", "R1b", "R2a", "R2b", "R3", "R4", "R5")
HEAD = "hop1-mode0-gen1-fine0"


def wilson(k, n, z=1.96):
    if n == 0:
        return float("nan"), float("nan")
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    w = z * (p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5 / d
    return max(0.0, c - w), min(1.0, c + w)


def kind(p):
    if p.startswith("bug-"):
        return "registry"
    if p.startswith(("impression_bsd_", "bsd-impressions#")):
        return "impression"
    if "pattern" in p:
        return "classfix"
    if p.startswith("feedback_"):
        return "feedback"
    if p.startswith(("project_", "reference_")):
        return "fact"
    return "other"


def authors(r):
    return [a for a in r["authors"] if "v" in a]


inpool = [r for r in R if authors(r) and any(ok for a in authors(r) for ok in a["prior_avail"].values())]
kinds = {r["id"]: {kind(p) for a in authors(r) for p, ok in a["prior_avail"].items() if ok} for r in inpool}


def hit(r, key):
    return any(a["v"][key]["hit"] for a in authors(r))


def best_rank(r, key):
    rs = [x for a in authors(r) for x in a["v"][key]["rank"].values() if x]
    return min(rs) if rs else None


groups = [("all", inpool), ("retrieval", [r for r in inpool if r["class"] == "retrieval-miss"]),
          ("salience", [r for r in inpool if r["class"] == "salience-miss"])]
for k in ("registry", "impression", "classfix", "feedback", "fact"):
    groups.append((f"kind {k}", [r for r in inpool if k in kinds[r["id"]]]))

print(f"in-pool rows {len(inpool)}; kinds", dict(Counter(k for v in kinds.values() for k in v)))
print("| order | " + " | ".join(f"{g} (n {len(rs)}) 2K / 4K" for g, rs in groups) + " | rank median |")
rows_out = [("headline", lambda b: f"{HEAD}-{b}")] + [(o, (lambda o: lambda b: f"a5-{o}-{b}")(o)) for o in ORDERS]
for name, kf in rows_out:
    cells = []
    for g, rs in groups:
        k2 = sum(hit(r, kf(2048)) for r in rs)
        k4 = sum(hit(r, kf(4096)) for r in rs)
        if g == "all":
            lo2, hi2 = wilson(k2, len(rs))
            lo4, hi4 = wilson(k4, len(rs))
            cells.append(f"{k2} [{lo2:.2f}, {hi2:.2f}] / {k4} [{lo4:.2f}, {hi4:.2f}]")
        else:
            cells.append(f"{k2} / {k4}")
    ranks = sorted(best_rank(r, kf(4096)) or 10**6 for r in inpool)
    print(f"| {name} | " + " | ".join(cells) + f" | {ranks[len(ranks) // 2]} |")
print()
for name, kf in rows_out:
    print(name, "2K:", sorted(r["id"] for r in inpool if hit(r, kf(2048))))
    print(name, "4K only:", sorted(r["id"] for r in inpool if hit(r, kf(4096)) and not hit(r, kf(2048))))
print()
best = {}
for o in ORDERS:
    s = {r["id"] for r in inpool if hit(r, f"a5-{o}-4096")}
    best[o] = s
union = set().union(*best.values())
print("union of all A5 orders at 4K:", len(union), sorted(union))
head4 = {r["id"] for r in inpool if hit(r, f"{HEAD}-4096")}
print("headline 4K not reached by any A5 order:", sorted(head4 - union))
print("never reached (any A5 order or headline, 4K):", sorted({r["id"] for r in inpool} - union - head4))
print()
diag = [a.get("a5_diag", {}) for r in inpool for a in authors(r)]
for f in ("U", "seeds", "fn_seeds", "F1", "F2"):
    v = sorted(d.get(f, 0) for d in diag)
    print(f"diag {f}: median {v[len(v) // 2]}, min {v[0]}, max {v[-1]}")
print("cue families empty:", sum(1 for d in diag if not d.get("cue_fam")), "of", len(diag),
      "; cue classes empty:", sum(1 for d in diag if not d.get("cue_cls")))
print()
print("ROWS | id | class | kinds | headline 2/4 | " + " | ".join(ORDERS) + " (2K4K bits) | best A5 rank (order)")
for r in inpool:
    bits = []
    for o in ORDERS:
        bits.append(("1" if hit(r, f"a5-{o}-2048") else "0") + ("1" if hit(r, f"a5-{o}-4096") else "0"))
    hb = ("1" if hit(r, f"{HEAD}-2048") else "0") + ("1" if hit(r, f"{HEAD}-4096") else "0")
    br = min(((best_rank(r, f"a5-{o}-4096") or 10**6), o) for o in ORDERS)
    print(f"ROW | {r['id']} | {r['class'][:3]} | {'+'.join(sorted(kinds[r['id']]))} | {hb} | "
          + " | ".join(bits) + f" | {br[0]} ({br[1]})")
