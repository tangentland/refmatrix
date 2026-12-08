"""meas-loc (B) post-hoc split, NOT pre-registered: a true pair whose two site sets share a
function (same path and qualname, at any tree) is found by the qualname itself, with no
similarity; only pairs with disjoint sites test what MinHash adds. AUC of the disjoint true
pairs against random disjoint registry pairs. Reads bug-sites.json (written by siblings.py)."""
import json
import random

from siblings import PAIRS, auc, pair_scores

S = json.load(open("bug-sites.json"))
site = {b: {"tier": v["tier"], "tree": v["tree"], "funcs": {tuple(f) for f in v["funcs"]}}
        for b, v in S.items()}
key = lambda b: {(p, q) for p, q in site[b]["funcs"]}
shared, disjoint = [], []
for d, ps in PAIRS:
    if not site.get(d, {}).get("funcs"):
        continue
    for p in ps:
        if not site[p]["funcs"]:
            continue
        sc = pair_scores(site[d], site[p])
        (shared if key(d) & key(p) else disjoint).append((d, p, sc, sorted(key(d) & key(p))))
print("pairs sharing a function (path, qualname):")
for d, p, sc, k in shared:
    print(f"  {d} ~ {p}: MinHash {sc['mh']:.3f}; shared {[q for _, q in k]}")
print("pairs with disjoint sites:")
for d, p, sc, _ in disjoint:
    print(f"  {d} ~ {p}: MinHash {sc['mh']:.3f}, fp {sc['fp']:.3f}")
res = sorted(b for b in S if site[b]["funcs"] and b.startswith("bug-"))
rng = random.Random("meas-loc:posthoc")
null = []
while len(null) < 2000:
    a, b = rng.sample(res, 2)
    if key(a) & key(b):
        continue
    null.append(pair_scores(site[a], site[b]))
for k in ("mh", "fp"):
    a, lo, hi = auc([s[k] for _, _, s, _ in disjoint], [s[k] for s in null])
    print(f"disjoint true pairs ({len(disjoint)}) vs 2000 random disjoint registry pairs, {k}: "
          f"AUC {a:.3f} [{lo:.2f}, {hi:.2f}]; null median {sorted(s[k] for s in null)[1000]:.3f}")
