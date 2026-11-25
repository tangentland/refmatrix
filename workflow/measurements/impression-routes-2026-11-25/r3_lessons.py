"""M9 Part B, R3 at lesson level (the lead's addition, 2026-11-25; NOT in the pre-registration
at 10346d83, which ranked impression files).

Why: the index lines will name lessons (a standalone impression, or one ledger bullet), not
ledger titles. Same rows, base dates and availability rule as routes.py's R3; the ranking is
classes-lessons.jsonl's, recomputed per row from citations in reports dated before the base.
Reached = the prior lesson itself is named (a ledger-bullet prior needs its own bullet named).
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import classes as A  # noqa: E402
import lessons as L  # noqa: E402
import routes as R  # noqa: E402


def main():
    items = A.load()
    A.classify(items, A.cite_counts(items))
    la = {json.loads(l)["id"]: json.loads(l) for l in open(R.M7 / "labels-a.jsonl")}
    lb = {json.loads(l)["id"]: json.loads(l) for l in open(R.M7 / "labels-b.jsonl")}
    rows = [i for i in sorted(la) if la[i]["class"] == lb[i]["class"] and la[i]["class"] in ("retrieval-miss", "salience-miss")]
    reps = R.report_files()
    rep_cell = {}
    for line in open(R.REPO / "workflow" / "bullshit" / "CLOSED.md"):
        c = [x.strip() for x in line.strip().strip("|").split("|")]
        if len(c) > 2 and c[0] in rows:
            rep_cell[c[0]] = c[1]
    hits = {}
    byt = {}
    for rid in rows:
        m = re.search(r"\[\[([^\]#|]+)", rep_cell[rid])
        if m and m.group(1) in reps:
            ts, _, _ = R.base_of(reps[m.group(1)])
        else:
            ts = datetime.fromisoformat(re.search(r"(\d{4}-\d{2}-\d{2})", rep_cell[rid]).group(1)).replace(tzinfo=timezone.utc).timestamp()
        bdate = datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d")
        cites = A.cite_counts(items, before=bdate)
        avail = [l for l in L.lessons(items, cites) if l["created"] and l["created"] < bdate]
        tops = {k: v for k, v in L.top_lessons(avail).items() if k.startswith("SA")}
        named = {l["lesson"] for v in tops.values() for l in v}
        ids_bytes = sum(len(f"{k}: " + "; ".join(l["lesson"].replace("impression_bsd_", "") for l in v) + "\n")
                        for k, v in tops.items())
        gist_bytes = sum(len(f"{k}:\n") + sum(len(f"  {l['lesson'].replace('impression_bsd_', '')}: {l['gist']}\n") for l in v)
                         for k, v in tops.items())
        hit = False
        for lab in (la, lb):
            doc, _, anc = lab[rid]["prior"].partition("#")
            key = f"{doc}#{anc}" if anc.startswith("imp-") else doc
            hit |= key in named
        hits[rid] = hit
        byt[rid] = (ids_bytes, gist_bytes)
        print(f"{rid} [{la[rid]['class'][:3]}] base {bdate}: R3-lesson {int(hit)}; bytes ids {ids_bytes}, with gists {gist_bytes}")
    for cls_name in ("retrieval-miss", "salience-miss"):
        sub = [i for i in rows if la[i]["class"] == cls_name]
        k = sum(hits[i] for i in sub)
        lo, hi = R.wilson(k, len(sub))
        b = sorted(byt[i][0] for i in sub)
        g = sorted(byt[i][1] for i in sub)
        print(f"== {cls_name}: R3-lesson {k}/{len(sub)} = {k/len(sub):.3f} [{lo:.3f}, {hi:.3f}]; bytes "
              f"median ids {b[len(b)//2]}, with gists {g[len(g)//2]}; not named: {[i for i in sub if not hits[i]]}")


if __name__ == "__main__":
    main()
