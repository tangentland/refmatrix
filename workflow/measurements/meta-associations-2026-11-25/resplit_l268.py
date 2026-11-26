"""L268 sensitivity: M4-M6 prompt-keyed numbers re-split into human vs machine turns.

Why: M4-M6 used M4's loader, which lets relayed cross-session messages, bash echoes, interrupt
markers and compaction summaries through as "prompts" (M10's diagnosis: 438 of 627 held-out
turns). Machine turns are real hook deliveries, so they are split, not dropped. Each number is
recomputed on fresh copies with the original code path and split by the kind of the turn its
hook query answered (`machine_kind`, L268 A1); agent-pulled queries are their own stratum.
No new bands. Prints ids, counts, rates and intervals only.
"""
from __future__ import annotations

import bisect
import math
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import cand12_bridge_cochange as C12  # noqa: E402
import m5_popularity_prior as M5  # noqa: E402
from m10_answer_cue import machine_kind  # noqa: E402
from m4_common import wilson  # noqa: E402


def turn_kind(u, prompts):
    """'human' / a machine kind / 'pull' for the turn a query unit answered."""
    if u["group"] == "pull":
        return "pull"
    ps = prompts.get(u["session"], [])
    pts = [p[0] for p in ps]
    j = bisect.bisect_right(pts, u["ts"] + 5) - 1
    if j < 0 or u["ts"] - ps[j][0] >= 600:
        return "no-prompt"
    return machine_kind(ps[j][1]) or "human"


def coarse(k):
    return k if k in ("human", "pull", "no-prompt") else "machine"


def fmt(k, n):
    lo, hi = wilson(k, n)
    return f"{k}/{n} = {k/max(1,n):.3f} [{lo:.3f}, {hi:.3f}]"


def boot_diff(a, b, seed):
    n = len(a)
    rng = random.Random(seed)
    xs = sorted(sum(a[i] - b[i] for i in (rng.randrange(n) for _ in range(n))) / n for _ in range(2000))
    return (sum(a) - sum(b)) / n, xs[50], xs[1949]


def m4_ceiling(units, prompts):
    print("== M4 recall ceiling: new-touch golds the query itself retrieved, by turn kind")
    agg = defaultdict(lambda: [0, 0])
    fine = Counter()
    for u in units:
        k = turn_kind(u, prompts)
        fine[k] += len(u["new"])
        c = coarse(k)
        agg[c][0] += len(u["hit_new"])
        agg[c][1] += len(u["new"])
        agg["all"][0] += len(u["hit_new"])
        agg["all"][1] += len(u["new"])
    for c in ("all", "human", "machine", "pull", "no-prompt"):
        if agg[c][1]:
            print(f"  {c}: retrieved {fmt(*agg[c])}")
    print(f"  golds by fine kind: {dict(fine)}")


def m5_blend(units, prompts):
    print("\n== M5 Q2: blend at 25% of scan-prompt's own budget vs scan-prompt alone, by turn kind")
    T = C12.load_threads()
    Q = __import__("m4_common").load_queries()
    gid = __import__("m4_common").gmd_id_map()
    import json
    from m4_common import M4_ROOT, item_key, ts_of
    lists = defaultdict(list)
    for line in open(M4_ROOT / "recall-events.jsonl"):
        d = json.loads(line)
        if d["channel"] == "scan_prompt" and d["stage"] == "delivered":
            lists[d["query_id"]].append((d.get("rank") or 999, item_key(d, gid), d.get("bytes") or 0))
    for q in lists:
        lists[q].sort(key=lambda x: (x[0], str(x[1])))
    P = M5.Prior(M5.new_touch_log(T["threads"]))
    rows = defaultdict(lambda: ([], []))
    for u in units:
        if u["channel"] != "scan_prompt" or u["ts"] < M5.TSTAR or not u["new"] or not lists.get(u["qid"]):
            continue
        lst = lists[u["qid"]]
        n = len(lst)
        add = math.ceil(n / 4)
        kept = lst[:n - add]
        have = {x[1] for x in kept if x[1]}
        pri = [k for k in P.top(u["ts"], 7, add + len(have) + 5) if k not in have][:add]
        blend = [x[1] for x in kept if x[1]] + pri
        alone = [x[1] for x in lst if x[1]]
        c = coarse(turn_kind(u, prompts))
        for key in (c, "all"):
            rows[key][0].append(int(any(g in blend for g in u["new"])))
            rows[key][1].append(int(any(g in alone for g in u["new"])))
    for c in ("all", "human", "machine", "no-prompt"):
        a, b = rows[c]
        if a:
            d, lo, hi = boot_diff(a, b, "m5-q2")
            print(f"  {c}: n {len(a)}; alone {fmt(sum(b), len(b))}; blend {fmt(sum(a), len(a))}; "
                  f"Δ {100*d:+.1f} pp [{100*lo:+.1f}, {100*hi:+.1f}]")


def m6_order(prompts):
    print("\n== M6 Q2: held-line order, MRR of the first held item touched, by turn kind")
    # M6's own path: importing it adds its `rmx memory get` touch to the thread timelines, so
    # its units are rebuilt here, after M4 and M5 used the unpatched ones.
    import m6_retrieval_pressure as M6
    units, _ = C12.build_units()
    T = C12.load_threads()
    Q = M6.load_queries_full()
    P = M6.pressure_tables(Q)
    hook = [u for u in units if u["group"] == "push" and u["qid"] in P and u["ts"] >= M6.TSTAR]
    hook_by_s = defaultdict(list)
    for qid, q in Q.items():
        if q["channel"] in M6.HOOK and q["inv"] == "hook" and isinstance(q["turn"], int):
            hook_by_s[q["session"]].append((q["turn"], qid))
    threads = T["threads"]
    prim = ("count", 0.85)
    cases = []
    for u in hook:
        q = Q[u["qid"]]
        s = u["session"]
        mk = max((t for t, qq in hook_by_s[s] if Q[qq]["channel"] == "precompact" and t < q["turn"]), default=-1)
        earlier = set()
        for t, qq in hook_by_s[s]:
            if mk <= t < q["turn"]:
                earlier |= set(Q[qq]["deliv"])
        held = [k for k in q["deliv"] if k in earlier]
        if not held:
            continue
        calls = threads.get((s, "main"), [])
        cts = [c["ts"] for c in calls]
        start = bisect.bisect_right(cts, u["ts"])
        pts = [p[0] for p in prompts.get(s, [])]
        nxt = next((p for p in pts if p > u["ts"] + 2), float("inf"))
        order = []
        for c in calls[start:start + 10]:
            if c["ts"] >= nxt:
                break
            for k in c["keys"]:
                if k in held and k not in order:
                    order.append(k)
        if order:
            cases.append((u, q, held, order[0]))
    needs = defaultdict(list)
    for u, q, held, first in cases:
        needs[u["session"]].append((u["ts"], u["qid"], held))
    S = M6.stm_scores(Q, needs)
    rr = defaultdict(lambda: {"def": [], "p": [], "stm": []})
    for u, q, held, first in cases:
        dflt = sorted(held, key=lambda k: (q["rank"].get(k, 99), k))
        byp = sorted(held, key=lambda k: (-P[u["qid"]][k][prim], q["rank"].get(k, 99), k))
        bys = sorted(held, key=lambda k: (-S.get((u["qid"], k), 0.0), q["rank"].get(k, 99), k))
        c = coarse(turn_kind(u, prompts))
        for key in (c, "all"):
            rr[key]["def"].append(1 / (dflt.index(first) + 1))
            rr[key]["p"].append(1 / (byp.index(first) + 1))
            rr[key]["stm"].append(1 / (bys.index(first) + 1))
    for c in ("all", "human", "machine", "no-prompt"):
        r = rr[c]
        if r["def"]:
            d1 = boot_diff(r["p"], r["def"], "m6-q2")
            d2 = boot_diff(r["stm"], r["def"], "m6-q2s")
            print(f"  {c}: n {len(r['def'])}; MRR default {sum(r['def'])/len(r['def']):.3f}, pressure "
                  f"{sum(r['p'])/len(r['p']):.3f}, STM {sum(r['stm'])/len(r['stm']):.3f}; Δ pressure "
                  f"{d1[0]:+.3f} [{d1[1]:+.3f}, {d1[2]:+.3f}]; Δ STM {d2[0]:+.3f} [{d2[1]:+.3f}, {d2[2]:+.3f}]")


def main():
    units, _ = C12.build_units()
    prompts = C12.load_threads()["prompts"]
    kinds = Counter(turn_kind(u, prompts) for u in units)
    print(f"joined query units {len(units)}; by the turn they answered: {dict(kinds)}\n")
    m4_ceiling(units, prompts)
    m5_blend(units, prompts)
    m6_order(prompts)


if __name__ == "__main__":
    main()
