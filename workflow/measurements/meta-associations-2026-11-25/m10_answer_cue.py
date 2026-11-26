"""M10: does an answer prompt retrieve better when its question joins the cue? (Q96 = a, L265)

Pre-registered at 8a882824 (meta-associations.md #m10-prereg). Every human prompt in the
transcripts is re-run through the product's own `scan.scan_prompt` on a read-only catalog copy
under three cues (prompt; prompt + its Q rows from the POP at that time; prompt + the session's
last ring `say`), and reach of the turn's newly touched files is compared. Results are cached per
(arm, prompt) under M4_ROOT/work so a long run resumes. Prints ids, counts, rates and bytes only.
"""
from __future__ import annotations

import bisect
import json
import math
import os
import pickle
import random
import re
import statistics
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

os.environ["RMX_RERANK"] = "0"  # pre-registered: the hub-down path, no live model worker
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "src"))
from refmatrix import hook_budget  # noqa: E402
from refmatrix.scan import scan_prompt  # noqa: E402
from refmatrix.store import Store  # noqa: E402

from m4_common import M4_ROOT, REPO, WORK, gmd_id_map, item_key, load_threads, wilson  # noqa: E402

TSTAR = 1794712398.0
LA = ZoneInfo("America/Los_Angeles")
DEV = Path.home() / "claude_tools" / "refmatrix"
QID = re.compile(r"\bq(\d{1,3})\b", re.I)
ANSWER_WORDS = {"yes", "no", "go", "push", "agree", "a", "b", "c", "d"}
ACK_WORDS = ("ok", "okay", "thanks", "thank", "good", "great", "nice", "cool", "continue",
             "proceed", "perfect", "done", "sounds")


MACHINE = (("Another Claude session sent", "cross-session"), ("<bash-", "bash-echo"),
           ("[Request interrupted", "interrupt"), ("This session is being continued", "compaction-summary"),
           ("<channel", "ambient"), ("<task-notification", "ambient"), ("[SYSTEM NOTIFICATION", "ambient"))


def machine_kind(p: str) -> "str | None":
    """L268 A1: a turn from M4's loader is a machine turn when it starts with one of these shapes
    (the ambient ones are `stm.is_ambient_text`'s); None means a human prompt."""
    t = (p or "").lstrip()
    for pre, kind in MACHINE:
        if t.startswith(pre):
            return kind
    return None


def family(p: str) -> str:
    if QID.search(p):
        return "answer"
    t = re.sub(r"[^\w\s]", " ", p.lower()).split()
    if t and (" ".join(t) in ANSWER_WORDS or (len(t) == 2 and t[0] == "yes" and len(t[1]) == 1)):
        return "answer"
    if t and len(t) <= 6 and t[0] in ACK_WORDS:
        return "ack"
    return "other"


_pop_cache: dict = {}


def pop_commits():
    out = subprocess.run(["git", "-C", str(DEV), "log", "master", "--format=%H %ct", "--",
                          "workflow/plan-of-plans.md"], capture_output=True, text=True, check=True).stdout
    rows = sorted((int(ct), h) for h, ct in (l.split() for l in out.splitlines()))
    return rows


def q_rows(ts, ids, commits):
    i = bisect.bisect_left([c[0] for c in commits], ts) - 1
    if i < 0:
        return []
    sha = commits[i][1]
    if sha not in _pop_cache:
        _pop_cache[sha] = subprocess.run(["git", "-C", str(DEV), "show", f"{sha}:workflow/plan-of-plans.md"],
                                         capture_output=True, text=True).stdout
    text = _pop_cache[sha]
    out = []
    for q in ids:
        m = re.search(rf"^\| Q{q} \|([^\n]*)$", text, re.M)
        if m:
            cells = [c.strip() for c in m.group(1).split("|")]
            body = " ".join(cells[1:])  # drop the date cell
            out.append(re.sub(r"[*`\[\]]", "", body))
    return out


def ring_says():
    says = {}
    for p in (M4_ROOT / "stm").glob("*.jsonl"):
        for line in open(p, errors="replace"):
            try:
                e = json.loads(line)
            except json.JSONDecodeError:
                continue
            if e.get("kind") == "say" and e.get("session") and e.get("ts"):
                try:
                    t = datetime.fromisoformat(e["ts"]).replace(tzinfo=LA).timestamp()
                except ValueError:
                    continue
                says.setdefault(e["session"], []).append((t, e.get("terse") or ""))
    for s in says:
        says[s].sort()
    return says


def build_units():
    """Every human prompt with its window gold, family and three cues (no retrieval)."""
    T = load_threads()
    threads, prompts = T["threads"], T["prompts"]
    gid = gmd_id_map()
    commits = pop_commits()
    says = ring_says()
    units = []
    for s, ps in prompts.items():
        calls = threads.get((s, "main"), [])
        cts = [c["ts"] for c in calls]
        pts = [p[0] for p in ps]
        for j, (ts, text) in enumerate(ps):
            nxt = pts[j + 1] if j + 1 < len(pts) else float("inf")
            start = bisect.bisect_right(cts, ts)
            win = [c for c in calls[start:start + 10] if c["ts"] < nxt]
            prior = {k for c in calls[max(0, start - 200):start] for k in c["keys"]}
            touched = {k for c in win for k in c["keys"]}
            gold = {k for k in touched if k not in prior}
            ids = [m.group(1) for m in QID.finditer(text)]
            qr = q_rows(ts, ids, commits) if ids else []
            sl = says.get(s, [])
            k = bisect.bisect_left([x[0] for x in sl], ts) - 1
            last = sl[k][1] if k >= 0 else ""
            units.append({"key": f"{s}:{j}", "session": s, "ts": ts, "fam": family(text), "gold": gold,
                          "cue": {"1": text, "2": (text + " " + " ".join(qr)) if qr else text,
                                  "3": (text + " " + last) if last else text},
                          "has_q": bool(ids), "q_found": bool(qr), "has_say": bool(last),
                          "machine": machine_kind(text)})
    return units


def main():
    units = build_units()
    gid = gmd_id_map()
    print(f"human prompts {len(units)} (held-out {sum(u['ts'] >= TSTAR for u in units)}); families "
          f"{ {f: sum(u['fam'] == f for u in units) for f in ('answer', 'ack', 'other')} }; with Q id "
          f"{sum(u['has_q'] for u in units)} (row found {sum(u['q_found'] for u in units)}); with a last say "
          f"{sum(u['has_say'] for u in units)}; with gold {sum(bool(u['gold']) for u in units)}")
    from collections import Counter
    for lab, sub in (("held-out", [u for u in units if u["ts"] >= TSTAR]), ("all", units)):
        mk = Counter(u["machine"] for u in sub if u["machine"])
        print(f"machine turns ({lab}): {sum(mk.values())} of {len(sub)}: {dict(mk.most_common())}; human "
              f"{sum(1 for u in sub if not u['machine'])}")
    units = [u for u in units if not u["machine"]]  # L268 A1
    hh = [u for u in units if u["ts"] >= TSTAR]
    print(f"human held-out prompts {len(hh)}: families "
          f"{ {f: sum(u['fam'] == f for u in hh) for f in ('answer', 'ack', 'other')} }; with gold "
          f"{sum(bool(u['gold']) for u in hh)}; answer with a Q row {sum(u['q_found'] for u in hh if u['fam'] == 'answer')}")
    only = os.environ.get("M10_SCOPE", "heldout")
    run_units = [u for u in units if only == "all" or u["ts"] >= TSTAR]
    old_p = WORK / "m10_cache.pkl"  # pre-amendment results, no durations: the determinism check
    old_cache = pickle.loads(old_p.read_bytes()) if old_p.exists() else {}
    cache_p = WORK / "m10_cache_v2.pkl"
    cache = pickle.loads(cache_p.read_bytes()) if cache_p.exists() else {}
    prog = open(WORK / "m10_progress.log", "a")  # ids only; the watchdog reads its mtime
    s = Store(M4_ROOT / "store", partition="refmatrix", read_only=True)
    cap = hook_budget.resolve("scan_prompt", None)
    t0 = time.time()
    n_new = 0
    for u in run_units:
        for arm in ("1", "2", "3"):
            cue = u["cue"][arm]
            ck = (arm, u["key"])
            if ck in cache:
                continue
            if arm != "1" and cue == u["cue"]["1"] and ("1", u["key"]) in cache:
                cache[ck] = dict(cache[("1", u["key"])], copied=True)
                continue
            tr: dict = {}
            tc = time.time()
            try:
                out = scan_prompt(s, cue, max_tokens=2000, rerank_timeout=5.0, trace=tr,
                                  max_bytes=max(1, cap - 1))
                keys = set()
                for row in tr.get("delivered") or []:
                    k = item_key({"kind": row.get("catalog_kind") or "concept", "name": row.get("name")}, gid)
                    if k:
                        keys.add(k)
                cache[ck] = {"keys": keys, "n": len(tr.get("delivered") or []), "bytes": len(out.encode()), "err": None}
            except Exception as e:  # noqa: BLE001 -- counted and printed below, never silent
                cache[ck] = {"keys": set(), "n": 0, "bytes": 0, "err": type(e).__name__}
            cache[ck]["secs"] = time.time() - tc
            cache[ck]["copied"] = False
            n_new += 1
            prog.write(f"{arm} {u['key']} {cache[ck]['secs']:.1f}\n")
            prog.flush()
            if n_new % 10 == 0:
                cache_p.write_bytes(pickle.dumps(cache))
                print(f"  ... {n_new} calls, {time.time() - t0:.0f}s", flush=True)
    cache_p.write_bytes(pickle.dumps(cache))
    errs = sum(1 for v in cache.values() if v["err"])
    print(f"calls run now {n_new} in {time.time() - t0:.0f}s; errors in cache {errs}")
    same = diff = 0
    for ck, v in cache.items():
        o = old_cache.get(ck)
        if o is not None:
            if o["keys"] == v["keys"] and o["bytes"] == v["bytes"]:
                same += 1
            else:
                diff += 1
    print(f"determinism vs the pre-amendment cache: {same} identical, {diff} different")
    real = [v for v in cache.values() if not v.get("copied")]
    for arm in ("1", "2", "3"):
        xs = sorted(v["secs"] for k, v in cache.items() if k[0] == arm and not v.get("copied"))
        if xs:
            print(f"arm{arm} call seconds: n {len(xs)}, median {xs[len(xs)//2]:.1f}, max {xs[-1]:.1f}, "
                  f">60 s {sum(x > 60 for x in xs)}, >600 s {sum(x > 600 for x in xs)}")

    def report(sub, label):
        print(f"\n== {label}: prompts {len(sub)}")
        for fam in ("answer", "ack", "other", "all"):
            us = [u for u in sub if fam == "all" or u["fam"] == fam]
            g = [u for u in us if u["gold"]]
            if not us:
                continue
            line = [f"{fam}: n {len(us)}, with gold {len(g)}"]
            reach = {}
            for arm in ("1", "2", "3"):
                r = [int(bool(cache[(arm, u['key'])]["keys"] & u["gold"])) for u in g]
                reach[arm] = r
                lo, hi = wilson(sum(r), len(r))
                empty = sum(1 for u in us if cache[(arm, u['key'])]["n"] == 0)
                line.append(f"arm{arm} reach {sum(r)}/{len(r)} [{lo:.3f},{hi:.3f}] empty {empty}/{len(us)}")
            for arm in ("2", "3"):
                if g:
                    d = [a - b for a, b in zip(reach[arm], reach["1"])]
                    rng = random.Random("m10")
                    bs = sorted(sum(d[rng.randrange(len(d))] for _ in d) / len(d) for _ in range(2000))
                    pay = [(cache[(arm, u['key'])]["bytes"] - cache[("1", u['key'])]["bytes"]) / cache[("1", u['key'])]["bytes"]
                           for u in us if cache[("1", u['key'])]["bytes"]]
                    line.append(f"Δ{arm} {100*sum(d)/len(d):+.1f}pp [{100*bs[50]:+.1f},{100*bs[1949]:+.1f}] "
                                f"payload median {100*statistics.median(pay) if pay else float('nan'):+.1f}%")
            print(" | ".join(line))
        q = [u for u in sub if u["fam"] == "answer" and u["has_q"] and u["gold"]]
        if q:
            d = [int(bool(cache[("2", u['key'])]["keys"] & u["gold"])) - int(bool(cache[("1", u['key'])]["keys"] & u["gold"])) for u in q]
            print(f"answer prompts with a Q id and gold: {len(q)}; Δ2 {100*sum(d)/len(d):+.1f}pp "
                  f"(arm1 {sum(int(bool(cache[('1', u['key'])]['keys'] & u['gold'])) for u in q)}, "
                  f"arm2 {sum(int(bool(cache[('2', u['key'])]['keys'] & u['gold'])) for u in q)})")

    held = [u for u in run_units if u["ts"] >= TSTAR]
    report(held, "held-out human prompts (primary, all calls)")
    for lim in (60, 600):
        slow = {u["key"] for u in held for a in ("1", "2", "3")
                if not cache[(a, u["key"])].get("copied") and cache[(a, u["key"])]["secs"] > lim}
        print(f"\nprompts with any call over {lim} s: {len(slow)}")
        if slow:
            report([u for u in held if u["key"] not in slow], f"held-out human prompts without calls over {lim} s")
    if only == "all":
        report(run_units, "all prompts")
    last14 = datetime(2026, 11, 11, tzinfo=LA).timestamp()
    print(f"\nvolume: answer prompts/week {sum(1 for u in units if u['fam'] == 'answer' and u['ts'] >= last14) / 2:.1f}")


if __name__ == "__main__":
    main()
