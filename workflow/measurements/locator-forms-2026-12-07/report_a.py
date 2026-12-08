"""meas-loc step 4: the (A) tables. Joins sites, truth and answers; scores each layer's answer
against the truth (right = the truth's path and line exactly; wrong = any other line; none =
no answer) and breaks it down by sha, truth class and how much the enclosing scope changed.
Prints run-output-refind.txt to stdout."""
from __future__ import annotations

import json
import os
import math

from common import BASE, SHAS, THETA_SENS
from layers import P, QUAL_FILES, change_bucket

LAYERS = ["L1", "L2", "L3", "L4", "L5a", "L5b"]


SET = os.environ.get("MEASLOC_SET", "")


def wilson(k, n, z=1.96):
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    r = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((c - r) / d, (c + r) / d)


def truth_point(t, mode):
    if mode == "blame":
        return (t["path"], t["line"]) if t["class"] in ("survived", "changed") else None
    if t["class"] in ("survived", "changed"):
        return (t["path"], t["line"])
    fb = t.get(mode)
    return (fb["path"], fb["line"]) if fb else None


def tclass(t, mode):
    if t["class"] in ("survived", "changed"):
        return t["class"]
    if mode != "blame" and t.get(mode):
        return "changed" if mode == "d1" else "survived"
    return "gone"


def outcome(ans, tp):
    if not ans:
        return "none"
    return "right" if tp and (ans["path"], ans["line"]) == tp else "wrong"


def counterpart(site, t, mode):
    tp = truth_point(t, mode)
    if tp and tp[0] in P:
        q, sc = P[tp[0]].innermost(tp[1])
        return (tp[0], q, sc)
    q = site["qual"]
    f = site["path"] if site["path"] in P and q in P[site["path"]].scopes else \
        (QUAL_FILES.get(q, [None])[0] if len(QUAL_FILES.get(q, [])) == 1 else None)
    if f and q in P[f].scopes and len(P[f].scopes[q]) == 1:
        return (f, q, P[f].scopes[q][0])
    return None


def bucket(r):
    if r is None:
        return "no counterpart"
    if r == 1.0:
        return "unchanged"
    if r >= 0.9:
        return "light (>=0.9)"
    if r >= 0.5:
        return "moderate (0.5-0.9)"
    return "heavy (<0.5)"


def table(rows, keyf, layers, title):
    print(f"\n## {title}")
    keys = sorted({keyf(r) for r in rows}, key=str)
    print("| group | n | " + " | ".join(f"{L} right/wrong/none" for L in layers) + " |")
    print("|---|---|" + "---|" * len(layers))
    for k in keys + ["ALL"]:
        sub = rows if k == "ALL" else [r for r in rows if keyf(r) == k]
        n = len(sub)
        cells = []
        for L in layers:
            c = {"right": 0, "wrong": 0, "none": 0}
            for r in sub:
                c[r["o"][L]] += 1
            cells.append(f"{c['right']}/{c['wrong']}/{c['none']}")
        print(f"| {k} | {n} | " + " | ".join(cells) + " |")


def main():
    sites = [json.loads(l) for l in open(f"sites{SET}.jsonl")]
    truth = {t["sid"]: t for t in map(json.loads, open(f"truth{SET}.jsonl"))}
    ans = {a["sid"]: a for a in map(json.loads, open(f"answers{SET}.jsonl"))}
    back = {v: k for k, v in SHAS.items()}
    print(f"# (A) re-find at {BASE[:8]}: {len(sites)} sites")
    for mode in ("blame", "d1", "f1", "f2"):
        rows = []
        for s in sites:
            sid = f"{s['sha']}:{s['path']}:{s['line']}"
            t, a = truth[sid], ans[sid]
            tp = truth_point(t, mode)
            o = {L: outcome(a[L], tp) for L in LAYERS}
            for th in THETA_SENS:
                o[f"L3_t{th}"] = outcome(a[f"L3_t{th}"], tp)
                o[f"L3v_t{th}"] = outcome(a[f"L3v_t{th}"], tp)
            cp = counterpart(s, t, mode)
            rows.append({"s": s, "t": t, "a": a, "o": o, "cls": tclass(t, mode),
                         "back": back[s["sha"]],
                         "bucket": bucket(change_bucket(s, cp) if cp else None)})
        print(f"\n# truth = {mode}")
        cls = {}
        for r in rows:
            cls[r["cls"]] = cls.get(r["cls"], 0) + 1
        print(f"truth classes: {cls}")
        table(rows, lambda r: r["cls"], LAYERS, f"[{mode}] by truth class")
        table(rows, lambda r: f"back {r['back']:>4}", LAYERS, f"[{mode}] by sha")
        table(rows, lambda r: r["bucket"], LAYERS, f"[{mode}] by scope change")
        table(rows, lambda r: f"{r['bucket']} / {r['cls']}", LAYERS,
              f"[{mode}] by scope change x truth class")
        sens = [f"L3_t{th}" for th in THETA_SENS] + [f"L3v_t{th}" for th in THETA_SENS]
        table(rows, lambda r: r["cls"], sens, f"[{mode}] fingerprint sensitivity (theta; v = names->V)")
        n = len(rows)
        print(f"\n[{mode}] share right with Wilson 95%, all {n} sites:")
        for L in LAYERS:
            k = sum(1 for r in rows if r["o"][L] == "right")
            w = sum(1 for r in rows if r["o"][L] == "wrong")
            lo, hi = wilson(k, n)
            print(f"  {L}: right {k}/{n} = {k/n:.3f} [{lo:.3f}, {hi:.3f}]; wrong {w} = {w/n:.3f}")
        if mode == "blame":
            print("\n[blame] L1 answers by step; L5a/L5b answers by the layer that gave them:")
            for key in ("L1", "L5a_by", "L5b_by"):
                c = {}
                for r in rows:
                    v = r["a"][key]["step"] if key == "L1" and r["a"]["L1"] else \
                        (r["a"][key] if key != "L1" else None)
                    c.setdefault(str(v), {"right": 0, "wrong": 0, "none": 0})
                    L = "L1" if key == "L1" else key[:3]
                    c[str(v)][r["o"][L]] += 1
                print(f"  {key}: {c}")
            print("\n[blame] why a layer said nothing:")
            for key in ("L1_why", "L2_why", "L3_why", "L4_why"):
                c = {}
                for r in rows:
                    c[str(r["a"][key])] = c.get(str(r["a"][key]), 0) + 1
                print(f"  {key}: {dict(sorted(c.items(), key=lambda kv: -kv[1]))}")
            print("\n[blame] gone: why the chain stopped:")
            c = {}
            for r in rows:
                if r["t"]["class"] == "gone":
                    c[r["t"]["why"]] = c.get(r["t"]["why"], 0) + 1
            print(f"  {c}")
            print("\n[blame] L3 vote share of the best candidate, by outcome (quartiles):")
            for oc in ("right", "wrong"):
                v = sorted(r["a"]["L3_score"] for r in rows
                           if outcome(r["a"]["L3_t0.3"], truth_point(r["t"], mode)) == oc)
                if v:
                    q = [v[int(len(v) * f)] for f in (0.25, 0.5, 0.75)]
                    print(f"  at theta 0.3, {oc}: n={len(v)} q1/med/q3={q}")


if __name__ == "__main__":
    main()
