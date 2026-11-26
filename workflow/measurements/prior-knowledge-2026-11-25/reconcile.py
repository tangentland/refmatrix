"""M7 reconciler: agreement between labels-a and labels-b, pre-registered at 908b2865.

Why: M8 reuses M7's rubric only if two independent labellers agree well enough on `class`
(L260). This computes Cohen's kappa with a bootstrap interval, the confusion matrix, the
sensitivity rows that remove each beyond-brief labelling rule, agreement on `prior`, and the
class shares over agreed rows. Ids, labels and counts only.
"""
from __future__ import annotations

import json
import random
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
CLASSES = ["retrieval-miss", "salience-miss", "check-gap", "novel"]


def load(name):
    return {r["id"]: r for r in (json.loads(l) for l in open(HERE / name) if l.strip())}


def kappa(pairs):
    n = len(pairs)
    if n == 0:
        return float("nan")
    po = sum(a == b for a, b in pairs) / n
    ca, cb = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    pe = sum(ca[c] * cb[c] for c in set(ca) | set(cb)) / (n * n)
    return (po - pe) / (1 - pe) if pe < 1 else float("nan")


def kci(pairs, seed="m7", n=2000):
    rng = random.Random(seed)
    xs = sorted(kappa([pairs[rng.randrange(len(pairs))] for _ in pairs]) for _ in range(n))
    xs = [x for x in xs if x == x]
    return xs[int(0.025 * len(xs))], xs[int(0.975 * len(xs)) - 1]


def wilson(k, n, z=1.96):
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    w = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / d
    return (max(0.0, c - w), min(1.0, c + w))


def before_commit(r):
    return "before-commit" in r["prior"].lower() and r["class"] == "check-gap" and r["confidence"] == "low"


def recode(r, *, index=False, claude=False, alt=False):
    r = dict(r)
    if index and r["reach"] == "injected" and r["prior_kind"] == "memory":
        r["reach"], r["class"] = "not-reached", "retrieval-miss"
    if claude and r["reach"] == "injected" and r["prior_kind"] == "claude-md" and r["class"] != "novel":
        r["reach"], r["class"] = "not-reached", "retrieval-miss"
    if alt and "alt" in r:
        r["reach"], r["class"] = "not-reached", "retrieval-miss"
    return r


def report(label, A, B, ids):
    pairs = [(A[i]["class"], B[i]["class"]) for i in ids]
    k = kappa(pairs)
    lo, hi = kci(pairs)
    agree = sum(a == b for a, b in pairs)
    print(f"{label}: n {len(pairs)}, agree {agree} ({agree/len(pairs):.3f}), kappa {k:.3f} "
          f"[{lo:.3f}, {hi:.3f}]")
    return k, lo, hi


def doc(p):
    return p.lower().split("#")[0].replace("_", "-").strip()


def main():
    A, B = load("labels-a.jsonl"), load("labels-b.jsonl")
    assert set(A) == set(B) and len(A) == 51, "id sets differ"
    ids = sorted(A)
    print("== primary")
    report("class, all rows", A, B, ids)
    m = Counter((A[i]["class"], B[i]["class"]) for i in ids)
    print("confusion (rows = A, cols = B): " + " | ".join(CLASSES))
    for a in CLASSES:
        print(f"  {a:15s} " + " ".join(f"{m[(a, b)]:3d}" for b in CLASSES) + f"   (A total {sum(m[(a, b)] for b in CLASSES)})")
    print("  B totals        " + " ".join(f"{sum(m[(a, b)] for a in CLASSES):3d}" for b in CLASSES))

    print("\n== sensitivity")
    bcA = {i for i in ids if before_commit(A[i])}
    bcB = {i for i in ids if before_commit(B[i])}
    print(f"before-commit GATE rows: A {len(bcA)}, B {len(bcB)}, both {len(bcA & bcB)}, union {len(bcA | bcB)}")
    keep = [i for i in ids if i not in bcA | bcB]
    report("1 before-commit rows removed (union)", A, B, keep)
    # The lead's description (A 10, B 12 "at low confidence") does not match the files: B labels
    # these rows medium. Reported beside the pre-registered (low-confidence) form, not instead.
    anyA = {i for i in ids if "before-commit" in A[i]["prior"].lower() and A[i]["class"] == "check-gap"}
    anyB = {i for i in ids if "before-commit" in B[i]["prior"].lower() and B[i]["class"] == "check-gap"}
    print(f"before-commit check-gap rows at any confidence: A {len(anyA)}, B {len(anyB)}, "
          f"both {len(anyA & anyB)}, union {len(anyA | anyB)}")
    report("1'' before-commit check-gap rows removed (any confidence, union)", A, B,
           [i for i in ids if i not in anyA | anyB])
    for lab, kw in (("2a index-line injection not counted", dict(index=True)),
                    ("2b + CLAUDE.md attachment not counted", dict(index=True, claude=True)),
                    ("3 A's alt not used", dict(alt=True))):
        A2 = {i: recode(A[i], **kw) for i in ids}
        B2 = {i: recode(B[i], **kw) for i in ids}
        moved = sum(A2[i]["class"] != A[i]["class"] for i in ids) + sum(B2[i]["class"] != B[i]["class"] for i in ids)
        mA = sum(A2[i]["class"] != A[i]["class"] for i in ids)
        mB = sum(B2[i]["class"] != B[i]["class"] for i in ids)
        report(f"{lab} (rows moved: A {mA}, B {mB})", A2, B2, ids)
    A4 = {i: recode(A[i], index=True, claude=True, alt=True) for i in ids}
    B4 = {i: recode(B[i], index=True, claude=True, alt=True) for i in ids}
    report("4 brief-literal (2b + 3, 1's rows removed)", A4, B4, keep)

    print("\n== prior agreement")
    for lab, sub in (("all rows", ids), ("neither none", [i for i in ids if A[i]["prior"] != "none" and B[i]["prior"] != "none"])):
        ex = sum(A[i]["prior"].lower() == B[i]["prior"].lower() for i in sub)
        sa = sum(doc(A[i]["prior"]) == doc(B[i]["prior"]) for i in sub)
        print(f"{lab}: n {len(sub)}, exact {ex} ({ex/len(sub):.3f}) {fmt(wilson(ex, len(sub)))}, "
              f"same artifact {sa} ({sa/len(sub):.3f}) {fmt(wilson(sa, len(sub)))}")
    print(f"both none {sum(A[i]['prior']=='none' and B[i]['prior']=='none' for i in ids)}; "
          f"one none {sum((A[i]['prior']=='none') != (B[i]['prior']=='none') for i in ids)}")
    agreed_cls = [i for i in ids if A[i]["class"] == B[i]["class"]]
    sa_ag = sum(doc(A[i]["prior"]) == doc(B[i]["prior"]) for i in agreed_cls)
    print(f"same artifact among class-agreed rows: {sa_ag}/{len(agreed_cls)}")

    print("\n== class shares over agreed rows")
    for lab, AA, BB, sub in (("as labelled", A, B, ids), ("brief-literal (4)", A4, B4, keep)):
        ag = [i for i in sub if AA[i]["class"] == BB[i]["class"]]
        c = Counter(AA[i]["class"] for i in ag)
        print(f"{lab}: agreed {len(ag)} of {len(sub)}: " + "; ".join(
            f"{k} {c[k]} = {c[k]/len(ag):.3f} {fmt(wilson(c[k], len(ag)))}" for k in CLASSES))

    print("\n== disagreements (id | A class / reach / prior | B class / reach / prior | tags)")
    for i in ids:
        a, b = A[i], B[i]
        if a["class"] != b["class"]:
            tags = []
            if i in bcA:
                tags.append("A:before-commit")
            if i in bcB:
                tags.append("B:before-commit")
            if "alt" in a:
                tags.append("A:alt")
            for who, r in (("A", a), ("B", b)):
                if r["reach"] == "injected":
                    tags.append(f"{who}:injected-{r['prior_kind']}")
            print(f"  {i} | {a['class']} / {a['reach']} / {a['prior']} | {b['class']} / {b['reach']} / "
                  f"{b['prior']} | {','.join(tags)}")
    json.dump({"retrieval_miss_agreed": [i for i in ids if A[i]["class"] == B[i]["class"] == "retrieval-miss"]},
              sys.stderr)


def fmt(t):
    return f"[{t[0]:.3f}, {t[1]:.3f}]"


if __name__ == "__main__":
    main()
