"""meas-loc adjudication (pre-registered in #method-adjudication before any label): S's text
truth calls a rewritten statement gone when its new text is < 0.6 like the old
(`with d._store_lock:` -> `with _daemon_bind(d):`). 40 S sites drawn uniformly
(`random.Random("meas-loc-adj")`); for each, the candidate base lines are the union of the
blame truth, the D1 truth and the L1, L2, L3 answers, shuffled and lettered, the source of each
kept in adj-key.json (not read until scoring). The labeller picks the candidate that is the
old statement's successor (the statement that does the same job in the descendant of the
enclosing scope, arguments or names possibly changed), or `none`.

  python3 adjudicate.py packet   -> adj-packet.txt, adj-key.json
  python3 adjudicate.py score    -> reads adj-labels.tsv, prints each layer against it
"""
from __future__ import annotations

import json
import random
import sys

from common import BASE, parsed, show

N = 40
LAYERS = ["L1", "L2", "L3", "L4", "L5a", "L5b"]


def ctx(sha, path, line, r):
    t = show(sha, path)
    if t is None:
        return ["  (file absent)"]
    ls = t.splitlines()
    return [f"{'>>' if i == line else '  '} {i:5d} {ls[i - 1].rstrip()[:110]}"
            for i in range(max(1, line - r), min(len(ls), line + r) + 1)]


def packet():
    S = [json.loads(l) for l in open("sites-s.jsonl")]
    T = {t["sid"]: t for t in map(json.loads, open("truth-s.jsonl"))}
    A = {a["sid"]: a for a in map(json.loads, open("answers-s.jsonl"))}
    rng = random.Random("meas-loc-adj")
    pick = rng.sample(S, N)
    key, out = {}, []
    for k, s in enumerate(pick, 1):
        sid = f"{s['sha']}:{s['path']}:{s['line']}"
        t, a = T[sid], A[sid]
        cands = {}
        def add(src, p, l):
            cands.setdefault((p, l), []).append(src)
        if t["class"] in ("survived", "changed"):
            add("truth", t["path"], t["line"])
        if t.get("d1"):
            add("d1", t["d1"]["path"], t["d1"]["line"])
        for L in ("L1", "L2", "L3"):
            if a[L]:
                add(L, a[L]["path"], a[L]["line"])
        items = list(cands.items())
        rng.shuffle(items)
        key[str(k)] = {"sid": sid, "cands": {chr(65 + i): [p, l, src] for i, ((p, l), src) in enumerate(items)}}
        out.append(f"=== {k}  {s['sha']}  {s['path']}  ({s['qual']})")
        out += ctx(s["sha"], s["path"], s["line"], 4)
        for i, ((p, l), _) in enumerate(items):
            q = parsed(BASE, p).innermost(l)[0] if parsed(BASE, p) else "?"
            out.append(f"  --- {chr(65 + i)}: {p}:{l}  ({q})")
            out += ctx(BASE, p, l, 2)
        if not items:
            out.append("  (no candidate)")
        out.append("")
    open("adj-packet.txt", "w").write("\n".join(out) + "\n")
    json.dump(key, open("adj-key.json", "w"), indent=0)


def score():
    key = json.load(open("adj-key.json"))
    A = {a["sid"]: a for a in map(json.loads, open("answers-s.jsonl"))}
    T = {t["sid"]: t for t in map(json.loads, open("truth-s.jsonl"))}
    labels = {}
    for ln in open("adj-labels.tsv"):
        if ln.strip() and not ln.startswith("#"):
            c = ln.rstrip("\n").split("\t")
            labels[c[0]] = c[1]
    agree = {"truth": 0, "d1": 0}
    res = {L: {"right": 0, "wrong": 0, "none": 0} for L in LAYERS}
    res_by = {"successor": {L: {"right": 0, "wrong": 0, "none": 0} for L in LAYERS},
              "none": {L: {"right": 0, "wrong": 0, "none": 0} for L in LAYERS}}
    nsucc = 0
    for k, v in key.items():
        lab = labels[k]
        gold = None if lab == "none" else tuple(v["cands"][lab][:2])
        nsucc += gold is not None
        a, t = A[v["sid"]], T[v["sid"]]
        tp = (t["path"], t["line"]) if t["class"] in ("survived", "changed") else None
        dp = (t["d1"]["path"], t["d1"]["line"]) if t.get("d1") else tp
        agree["truth"] += tp == gold
        agree["d1"] += dp == gold
        for L in LAYERS:
            ans = (a[L]["path"], a[L]["line"]) if a[L] else None
            o = "none" if ans is None else ("right" if ans == gold else "wrong")
            res[L][o] += 1
            res_by["successor" if gold else "none"][L][o] += 1
    n = len(key)
    print(f"adjudicated {n} S sites: {nsucc} have a successor at the base, {n - nsucc} none")
    print(f"text truth agrees with the label on {agree['truth']}/{n}; D1 on {agree['d1']}/{n}")
    print("| layer | right/wrong/none (all) | on sites with a successor | on sites with none |")
    print("|---|---|---|---|")
    for L in LAYERS:
        f = lambda d: f"{d['right']}/{d['wrong']}/{d['none']}"
        print(f"| {L} | {f(res[L])} | {f(res_by['successor'][L])} | {f(res_by['none'][L])} |")
    # L3's score on right vs wrong answers among adjudicated sites
    for o in ("right", "wrong"):
        v = []
        for k, kv in key.items():
            lab = labels[k]
            gold = None if lab == "none" else tuple(kv["cands"][lab][:2])
            a = A[kv["sid"]]
            if a["L3"]:
                ok = (a["L3"]["path"], a["L3"]["line"]) == gold
                if ok == (o == "right"):
                    v.append(a["L3"]["score"])
        print(f"L3 vote share when {o}: {sorted(v)}")


if __name__ == "__main__":
    {"packet": packet, "score": score}[sys.argv[1]]()
