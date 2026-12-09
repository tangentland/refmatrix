"""rep-scope's confirmation run (the lead's A3, L615) on 89 rows: the original 46 plus lbl-ext's
43 held-out rows, pre-registered in `plan36-confirm-2026-12-08.md#prereg`.

Why: the split block SP met the gate's rule at 4 KB on 46 rows (p = 0.0074), on the rows it was
found on, and fails a correction for the tests. lbl-ext labelled 46 more rows blind to every arm
(three dropped by the lead's spot-check). This runs the same arms, unchanged, on all 89 and
tests SP against B0 once, with a Holm family beside it.

How: the existing scripts run unchanged; only `replay.tsv` is wrapped so `rows.tsv` and
`prior_gists.tsv` carry lbl-ext's rows and gists too (an original gist wins a shared key).
Stages, each on R365_ROOT (a separate scratch root from the 46-row run):
  confirm.py stage replay | map | arms | graph | lexical | filegraph   (in that order; replay twice)
  confirm.py report
Prints ids, counts, ranks, bytes and p-values only.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "plan36-replay-2026-12-07"))
sys.path.insert(0, str(HERE))
import replay as R  # noqa: E402

EXT = R.REPO / "workflow" / "measurements" / "plan36-rows-ext-2026-12-08"
DROP = {"680-B1", "0930-B1", "bug-681"}  # the lead's spot-check (plan36-rows-ext #lead-check)
_TSV = R.tsv


def _read(path: Path):
    out = []
    for line in open(path):
        if line.startswith("#") or not line.strip():
            continue
        out.append(line.rstrip("\n").split("\t"))
    return out


def tsv(name):
    rows = _TSV(name)
    if name == "rows.tsv":
        return rows + [r for r in _read(EXT / "rows-ext.tsv") if r[0] not in DROP]
    if name == "prior_gists.tsv":
        have = {r[0] for r in rows}
        return rows + [r for r in _read(EXT / "prior_gists-ext.tsv") if r[0] not in have]
    return rows


R.tsv = tsv


def ext_rows():
    return {r[0]: r[1] for r in _read(EXT / "rows-ext.tsv") if r[0] not in DROP}


def mcnemar(b: int, c: int) -> float:
    n = b + c
    if n == 0:
        return 1.0
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(min(b, c) + 1)) / 2 ** n)


def holm(tests: list[tuple[str, float, bool]]):
    """tests: (name, p, first arm ahead). Holm step-down at 0.05; a test passes when it is
    rejected and its first arm reaches more rows."""
    order = sorted(range(len(tests)), key=lambda i: tests[i][1])
    m, out, stop = len(tests), {}, False
    for rank, i in enumerate(order):
        name, p, ahead = tests[i]
        bar = 0.05 / (m - rank)
        rej = (not stop) and p < bar
        if not rej:
            stop = True
        out[name] = (p, bar, rej, rej and ahead)
    return out


def report():
    root = R.ROOT
    reach = {}  # (arm, budget) -> set of row ids

    def take(fname, arms, key=lambda arm, b: f"{arm}-{b}", inpool=None):
        for r in json.load(open(root / fname)) if fname == "replay-results.json" else \
                json.load(open(root / fname))["rows"]:
            auths = [a for a in r["authors"] if "v" in a and (inpool is None or inpool(a))]
            for arm in arms:
                for b in R.BUDGETS:
                    k = key(arm, b)
                    if any(k in a["v"] and a["v"][k]["hit"] for a in auths):
                        reach.setdefault((arm, b), set()).add(r["id"])
                    reach.setdefault((arm, b), set())
    take("arms-results.json", ("B0", "S"), inpool=lambda a: a.get("inpool"))
    take("lexical-results.json", ("R1u", "SP", "SPu", "L", "H"))
    take("filegraph-results.json", ("L-file", "H-file"))
    take("replay-results.json", ("G1",), key=lambda arm, b: f"graph-hop1-{b}")
    rows = json.load(open(root / "arms-results.json"))["rows"]
    inpool = [r for r in rows if any(a.get("inpool") for a in r["authors"])]
    ids = {r["id"] for r in inpool}
    cls = {r["id"]: r["class"] for r in inpool}
    ext = ext_rows()
    new = {i for i in ids if i in ext}
    orig = ids - new
    no_rl = {i for i in ids if ext.get(i) not in ("BSD-RL", "FWD-RL")}
    strict = {i for i in ids if ext.get(i) not in ("BSD-RL", "FWD-RL", "M7-ADJ")}
    joined = [r for r in rows if r["authors"]]
    print(f"rows read {len(rows)}; joined {len(joined)}; in pool {len(ids)} (original {len(orig)}, new {len(new)}); "
          f"no-RL {len(no_rl)}; strict {len(strict)}")
    print(f"  new rows not in pool: {sorted(set(ext) - ids)}")
    print(f"  in-pool classes: retrieval {sum(c == 'retrieval-miss' for c in cls.values())}, "
          f"salience {sum(c == 'salience-miss' for c in cls.values())}")
    print()

    def pair(a1, a2, b, sub):
        x, y = reach[(a1, b)] & sub, reach[(a2, b)] & sub
        return len(x - y), len(y - x), mcnemar(len(x - y), len(y - x)), x, y

    print("== the 46 original rows under the combined inputs (against the published B0 6/8, S 11/13, "
          "R1u 8/13, SP 7/19, G1 8/12)")
    for arm in ("B0", "S", "R1u", "SP", "SPu", "G1", "L", "H", "L-file", "H-file"):
        print(f"  {arm:7s} " + " / ".join(str(len(reach[(arm, b)] & orig)) for b in R.BUDGETS))
    print()
    print("== PRIMARY: SP vs B0 at 4 KB, all in-pool rows")
    b1, c1, p, x, y = pair("SP", "B0", 4096, ids)
    prim = p < 0.05 and b1 > c1
    print(f"  SP {len(x)}/{len(ids)}, B0 {len(y)}/{len(ids)}; SP only {b1}, B0 only {c1}; p = {p:.5f} -> "
          f"{'PASS' if prim else 'FAIL'}")
    print(f"    SP only: {sorted(x - y)}")
    print(f"    B0 only: {sorted(y - x)}")
    print()
    print("== SECONDARY family, Holm at 0.05 (pass = rejected and the first arm ahead)")
    fam = [("SP vs B0 2K", "SP", "B0", 2048), ("S vs B0 2K", "S", "B0", 2048), ("S vs B0 4K", "S", "B0", 4096),
           ("R1u vs B0 2K", "R1u", "B0", 2048), ("R1u vs B0 4K", "R1u", "B0", 4096),
           ("SP vs S 4K", "SP", "S", 4096), ("SP vs R1u 4K", "SP", "R1u", 4096)]
    tests, det = [], {}
    for name, a1, a2, b in fam:
        bb, cc, p, x, y = pair(a1, a2, b, ids)
        tests.append((name, p, bb > cc))
        det[name] = (bb, cc, len(x), len(y))
    h = holm(tests)
    for name, *_ in fam:
        p, bar, rej, ok = h[name]
        bb, cc, nx, ny = det[name]
        print(f"  {name}: {nx} vs {ny}; first only {bb}, second only {cc}; p = {p:.5f}, Holm bar {bar:.4f} -> "
              f"{'PASS' if ok else ('rejected, wrong direction' if rej else 'not rejected')}")
    print()
    print("== ROBUSTNESS: the primary test on subsets")
    for label, sub in (("all", ids), ("no RL rows", no_rl), ("strict 59", strict), ("new rows only", new),
                       ("original 46", orig)):
        bb, cc, p, x, y = pair("SP", "B0", 4096, sub)
        print(f"  {label} (n={len(sub)}): SP {len(x)}, B0 {len(y)}; SP only {bb}, B0 only {cc}; p = {p:.5f}")
    print()
    sp_new, b0_new = len(reach[("SP", 4096)] & new), len(reach[("B0", 4096)] & new)
    s_ok = any(h[n][3] for n in ("S vs B0 2K", "S vs B0 4K"))
    print("== DECISION (pre-registered)")
    print(f"  split block SP: primary {'passes' if prim else 'fails'}; on the new rows SP {sp_new} vs B0 {b0_new} "
          f"-> {'GOES FORWARD' if prim and sp_new > b0_new else 'DOES NOT GO FORWARD'}")
    print(f"  scoping S: {'SUPPORTED' if s_ok else 'NOT SUPPORTED'} (S vs B0 under Holm)")
    print()
    print("== DESCRIPTIVE reach, all in-pool rows (Wilson 95%), and new rows alone")
    n = len(ids)
    for arm in ("B0", "S", "R1u", "SP", "SPu", "G1", "L", "H", "L-file", "H-file"):
        cells = []
        for b in R.BUDGETS:
            k = len(reach[(arm, b)] & ids)
            lo, hi = R.wilson(k, n)
            cells.append(f"{b // 1024}K {k}/{n} [{lo:.2f},{hi:.2f}]")
        newc = "/".join(str(len(reach[(arm, b)] & new)) for b in R.BUDGETS)
        print(f"  {arm:7s} " + "; ".join(cells) + f"; new rows {newc} of {len(new)}")
    print()
    print("== per new row: source | class | B0 | S | R1u | SP (1/2/4K)")
    for i in sorted(new):
        bits = {a: "".join("1" if i in reach[(a, b)] else "0" for b in R.BUDGETS) for a in ("B0", "S", "R1u", "SP")}
        print(f"  {i} | {ext[i]} | {cls[i][:3]} | {bits['B0']} | {bits['S']} | {bits['R1u']} | {bits['SP']}")


def main():
    if sys.argv[1] == "report":
        report()
        return
    stage = sys.argv[2]
    if stage == "replay":
        R.main()
    elif stage == "map":
        import graph as G
        G.write_map()
    elif stage == "arms":
        import arms as A
        A.main()
    elif stage == "graph":
        import graph as G
        sys.argv = [sys.argv[0]]
        G.main()
    elif stage == "lexical":
        import lexical as LX
        sys.argv = [sys.argv[0]]
        LX.main()
    elif stage == "filegraph":
        import filegraph as FG
        FG.main()
    else:
        raise SystemExit(f"unknown stage {stage}")


if __name__ == "__main__":
    main()
