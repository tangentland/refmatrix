"""M9 Part B: replay three impression routes on M7's agreed misses (pre-registered at 10346d83).

Why: M7 found ch-bsd impressions do not reach the agents who repeat their defects. Before the
lead builds a route, replay each on the real misses: R1 file-keyed (a found-in edge from the
prior to the files of its originating report, matched against the author's brief and branch
files), R2 class-keyed (titles of the role's self-audit classes at agent start), R3 index (eight
SA lines, top five per class). Reads copies (M9_ROOT: memory dir, transcripts); prints ids,
counts, bytes and booleans only.
"""
from __future__ import annotations

import json
import math
import os
import re
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import classes as A  # noqa: E402  Part A's loader, citations and ranking

REPO = HERE.parents[2]
ROOT = Path(os.environ["M9_ROOT"])
M7 = REPO / "workflow" / "measurements" / "prior-knowledge-2026-11-25"
ROLE_SETS = {"implementer": {"SA-2", "SA-3", "SA-7"}, "test": {"SA-1", "SA-6"},
             "architect": {"SA-8", "SA-3"}}
AUTHORS = {  # M7's author list (recall_probe.py), plus the salience rows' authors
    "294a-r1-b-1": ["red-294a", "green-294a"], "294a-r1-s-1": ["red-294a", "green-294a"],
    "315-r1-S4": ["red-315", "green-315"], "31a-spec-r1-B2": ["arch-31a"],
    "31b-spec-r1-B1": ["arch-31b"], "31b-spec-r1-B2": ["arch-31b"], "b318-r1-B1": ["fix-handoff"],
    "cah-r1-b-1": ["red-cah", "green-cah"], "cah-r1-b-2": ["red-cah", "green-cah"],
    "t02-r1-B1": ["red-t02", "green-t02"], "t02-r1-B2": ["red-t02", "green-t02"],
    "t03-r1-B1": ["green-t03"], "t08-r1-S2": ["red-t08"],
    "31a-spec-r1-B1": ["arch-31a"], "cah-r1-s-2": ["red-cah", "green-cah"],
    "t02-r1-S3": ["red-t02", "green-t02"], "t03-r1-S3": ["red-t03", "green-t03"],
    "t06-r1-b-1": ["t06-run"], "t06-r1-b-2": ["t06-run"], "t03-confirm-A2": [],
}
PATH = re.compile(r"(?:[\w.\-~]+/)*[\w.\-]+/[\w.\-]+\.(?:py|md|sh|json|toml|yaml|yml|txt|jsonl|html|js|css)")
PREFIX = re.compile(r"^(?:/Users/[^/]+/claude_tools/refmatrix/|/Users/[^/]+/refmatrix/|~/refmatrix/|"
                    r"/Volumes/littlebig/[^/]+/|\./)")


def git(*args):
    r = subprocess.run(["git", "-C", str(REPO), *args], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


FILES = set((git("log", "--all", "--name-only", "--format=") or "").split())


def paths_in(text):
    out = set()
    for m in PATH.findall(text):
        p = PREFIX.sub("", m)
        if p in FILES:
            out.add(p)
    return out


def role_of(name):
    if name.startswith("red-"):
        return "test"
    if name.startswith("arch-"):
        return "architect"
    return "implementer"


def wilson(k, n, z=1.96):
    if n == 0:
        return (float("nan"),) * 2
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    w = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - w), min(1.0, c + w))


def briefs(names):
    found = {}
    files = sorted((ROOT / "tx").glob("*.jsonl")) + sorted((ROOT / "tx").glob("*/subagents/*.jsonl"))
    for f in files:
        for line in open(f, errors="replace"):
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                continue
            c = (d.get("message") or {}).get("content")
            if not isinstance(c, list):
                continue
            for x in c:
                if isinstance(x, dict) and x.get("type") == "tool_use" and x.get("name") in ("Agent", "Task"):
                    inp = x.get("input") or {}
                    nm = inp.get("name")
                    if nm in names and nm not in found and inp.get("prompt"):
                        found[nm] = inp["prompt"]
    for nm in names - set(found):
        p = REPO / "workflow" / "agents" / f"{nm}.md"
        if p.exists():
            found[nm] = p.read_text()
    return found


def report_files():
    """{report id: path} for workflow/bullshit/*.md"""
    out = {}
    for p in (REPO / "workflow" / "bullshit").glob("*.md"):
        m = re.search(r"^id:\s*\"?([^\"\n]+)", p.read_text(errors="replace")[:800], re.M)
        if m:
            out[m.group(1).strip()] = p
    return out


def base_of(path):
    """(base_ts, base_sha or None, head_sha or None) per the pre-registration."""
    name = path.name
    head = re.search(r"-([0-9a-f]{7,40})\.md$", name)
    head = head.group(1) if head and git("rev-parse", "--verify", "-q", head.group(1) + "^{commit}") else None
    lines = path.read_text(errors="replace").splitlines()[:25]
    shas = re.findall(r"`([0-9a-f]{7,40})`|`([0-9a-f]{7,40})\.\.", "\n".join(lines))
    cands = []
    for a, b in shas:
        s = a or b
        if head and (s.startswith(head) or head.startswith(s)):
            continue
        ts = git("show", "-s", "--format=%ct", s + "^{commit}")
        if ts and ts.strip():
            cands.append((int(ts.strip().splitlines()[-1]), s))
    for m in re.finditer(r"([0-9a-f]{7,40})\.\.([0-9a-f]{7,40})", "\n".join(lines)):
        ts = git("show", "-s", "--format=%ct", m.group(1) + "^{commit}")
        if ts and ts.strip():
            cands.append((int(ts.strip().splitlines()[-1]), m.group(1)))
    if cands:
        ts, s = min(cands)
        return ts, s, head
    d = re.match(r"(\d{4}-\d{2}-\d{2})", name).group(1)
    return datetime.fromisoformat(d).replace(tzinfo=timezone.utc).timestamp(), None, head


def main():
    items = A.load()
    cls_rows = {json.loads(l)["id"]: json.loads(l) for l in open(HERE / "classes.jsonl")}
    byid = {it["id"]: it for it in items}
    for it in items:
        it["class"] = cls_rows[it["id"]]["class"]
    texts = {p.stem: p.read_text(errors="replace") for p in (ROOT / "memory" / "impressions").glob("*.md")}
    bullet_text = {}
    for iid, t in texts.items():
        for line in t.splitlines():
            m = re.search(r"\{#(imp-[\w-]+)\}", line)
            if m:
                bullet_text[(iid, m.group(1))] = line
    la = {json.loads(l)["id"]: json.loads(l) for l in open(M7 / "labels-a.jsonl")}
    lb = {json.loads(l)["id"]: json.loads(l) for l in open(M7 / "labels-b.jsonl")}
    rows = [i for i in sorted(la) if la[i]["class"] == lb[i]["class"] and la[i]["class"] in ("retrieval-miss", "salience-miss")]
    rep_id = {}
    for line in open(REPO / "workflow" / "bullshit" / "CLOSED.md"):
        c = [x.strip() for x in line.strip().strip("|").split("|")]
        if len(c) > 2 and c[0] in rows:
            m = re.search(r"\[\[([^\]#|]+)", c[1])
            rep_id[c[0]] = m.group(1) if m else None
            if not m:  # a report cell with no link (t03-confirm-A2): its date stands in for the base
                dm = re.search(r"(\d{4}-\d{2}-\d{2})", c[1])
                rep_id[c[0]] = ("date", dm.group(1)) if dm else None
    reps = report_files()
    names = {a for v in AUTHORS.values() for a in v}
    br = briefs(names)
    print(f"rows: retrieval-miss {sum(la[i]['class']=='retrieval-miss' for i in rows)}, salience-miss "
          f"{sum(la[i]['class']=='salience-miss' for i in rows)}; briefs found {len(br)}/{len(names)} "
          f"(missing {sorted(names - set(br))})")
    # report dates and the paths each names, for found-in
    rep_meta = []
    for rid, p in reps.items():
        d = re.match(r"(\d{4}-\d{2}-\d{2})", p.name)
        t = p.read_text(errors="replace")
        rep_meta.append((d.group(1) if d else "9999", p.name, t, paths_in(t)))
    rep_meta.sort()

    first_cite = {}  # (iid, anchor|None) -> (date, paths) of the earliest citing report
    for it in items:
        for anchor in [None] + list(it["bullets"]):
            pat = re.compile(re.escape(anchor if anchor else it["id"]) + (r"(?![\w-])" if anchor else r"(?![\w])"))
            for d, nm, t, ps in rep_meta:
                if pat.search(t):
                    first_cite[(it["id"], anchor)] = (d, ps)
                    break
    own_paths = {}

    def found_in(iid, anchor, before_date):
        fc = first_cite.get((iid, anchor))
        if fc and fc[0] < before_date:
            return fc[1], "report"
        if (iid, anchor) not in own_paths:
            own = bullet_text.get((iid, anchor), "") if anchor else texts.get(iid, "")
            own_paths[(iid, anchor)] = paths_in(own)
        return own_paths[(iid, anchor)], "own-text"

    bug_files = {}
    for line in open(REPO / "workflow" / "bug_registry.md"):
        if line.startswith("| bug-"):
            c = [x.strip() for x in line.strip().strip("|").split("|")]
            bug_files[c[0]] = paths_in(c[2]) if len(c) > 2 else set()

    results = {}
    files_by_row = {}
    for rid in rows:
        ref = rep_id.get(rid)
        rp = reps.get(ref) if isinstance(ref, str) else None
        if rp:
            base_ts, base_sha, head = base_of(rp)
        else:
            base_ts = datetime.fromisoformat(ref[1]).replace(tzinfo=timezone.utc).timestamp()
            base_sha = head = None
        bdate = datetime.fromtimestamp(base_ts, timezone.utc).strftime("%Y-%m-%d")
        branch = set((git("diff", "--name-only", base_sha, head) or "").split()) if base_sha and head else set()
        auth = {a: {"role": role_of(a), "files": paths_in(br.get(a, "")) | branch} for a in AUTHORS.get(rid, [])}
        files_by_row[rid] = set().union(*[v["files"] for v in auth.values()]) if auth else set()
        results[rid] = {"bdate": bdate, "base": bool(base_sha), "branch_n": len(branch), "auth": auth}
    print("base resolved for", sum(r["base"] for r in results.values()), "of", len(rows), "rows")

    def prior_parts(p):
        doc, _, anc = p.partition("#")
        return doc, anc

    out = {}
    for rid in rows:
        r = results[rid]
        bdate = r["bdate"]
        avail = [it for it in items if it["created"] and it["created"] < bdate]
        avail_ids = {it["id"] for it in avail}
        cites = A.cite_counts(items, before=bdate)
        tops = A.top_by_class(avail, cites)
        r3_named = {it["id"] for k, v in tops.items() if k.startswith("SA") for it in v}
        r3_named_all = {it["id"] for v in tops.values() for it in v}
        r3_bytes = sum(len(f"{k}: " + "; ".join(it["id"].replace("impression_bsd_", "") for it in v) + "\n")
                       for k, v in tops.items() if k.startswith("SA"))
        res = {"R1": False, "R2": False, "R2b": False, "R3": False, "R3all": False, "kinds": set(),
               "plac": [], "r1_src": set(), "bytes": {"R1": [], "R2": [], "R3": r3_bytes}}
        for lab, L in (("a", la), ("b", lb)):
            doc, anc = prior_parts(L[rid]["prior"])
            if doc in byid:
                res["kinds"].add("impression")
                it = byid[doc]
                ok_avail = doc in avail_ids
                for a, info in r["auth"].items():
                    rs = ROLE_SETS[info["role"]]
                    if ok_avail and it["class"] in rs:
                        res["R2"] = True
                    bcls = it["bullets"].get(anc) if anc.startswith("imp-") else it["class"]
                    if ok_avail and bcls in rs:
                        res["R2b"] = True
                if doc in r3_named:
                    res["R3"] = True
                if doc in r3_named_all:
                    res["R3all"] = True
                fi, src = found_in(doc, anc if anc.startswith("imp-") else None, bdate)
                res["r1_src"].add(src)
                if ok_avail and any(fi & info["files"] for info in r["auth"].values()):
                    res["R1"] = True
                if ok_avail:
                    res["plac"] += [bool(fi & files_by_row[o]) for o in rows if o != rid and la[o]["class"] == la[rid]["class"]]
            elif doc == "bug_registry":
                res["kinds"].add("bug-row")
                fi = bug_files.get(anc, set())
                if any(fi & info["files"] for info in r["auth"].values()):
                    res["R1"] = True
                res["plac"] += [bool(fi & files_by_row[o]) for o in rows if o != rid and la[o]["class"] == la[rid]["class"]]
            else:
                res["kinds"].add("other")
        # bytes at agent start per author
        for a, info in r["auth"].items():
            rs = ROLE_SETS[info["role"]]
            res["bytes"]["R2"].append(sum(len(it["id"]) + len(it["title"]) + 4 for it in avail if it["class"] in rs))
            b1 = 0
            for it in avail:
                fi, _ = found_in(it["id"], None, bdate)
                if fi & info["files"]:
                    b1 += len(it["id"]) + len(it["title"]) + 4
                for anc in it["bullets"]:
                    fi, _ = found_in(it["id"], anc, bdate)
                    if fi & info["files"]:
                        b1 += len(it["id"]) + len(anc) + 1 + len(re.split(r"(?<=[.!?])\s", bullet_text.get((it["id"], anc), ""), maxsplit=1)[0][:200]) + 4
            res["bytes"]["R1"].append(b1)
        out[rid] = res
        print(f"{rid} [{la[rid]['class'][:3]}] base {bdate} ({'sha' if r['base'] else 'date'}; branch files "
              f"{r['branch_n']}); prior kinds {sorted(res['kinds'])}; R1 {int(res['R1'])} (src "
              f"{sorted(res['r1_src'])}) R2 {int(res['R2'])} R2-bullet {int(res['R2b'])} R3 {int(res['R3'])} "
              f"R3+other {int(res['R3all'])}; bytes R1 {res['bytes']['R1']} R2 {res['bytes']['R2']} R3 {r3_bytes}")

    def summary(sub, label):
        n = len(sub)
        print(f"\n== {label}: n {n}")
        for route in ("R1", "R2", "R2b", "R3", "R3all"):
            k = sum(out[i][route] for i in sub)
            lo, hi = wilson(k, n)
            print(f"  {route}: {k}/{n} = {k/max(1,n):.3f} [{lo:.3f}, {hi:.3f}]")
        k = sum(out[i]["R1"] or out[i]["R2"] or out[i]["R3"] for i in sub)
        lo, hi = wilson(k, n)
        print(f"  union R1|R2|R3: {k}/{n} = {k/max(1,n):.3f} [{lo:.3f}, {hi:.3f}]")
        pl = [x for i in sub for x in out[i]["plac"]]
        print(f"  R1 placebo: {sum(pl)}/{len(pl)} = {sum(pl)/max(1,len(pl)):.3f} of prior x other-row pairs")
        for route in ("R1", "R2", "R3"):
            v = [b for i in sub for b in (out[i]["bytes"][route] if isinstance(out[i]["bytes"][route], list) else [out[i]["bytes"][route]])]
            if v:
                v.sort()
                print(f"  {route} bytes per author: median {v[len(v)//2]}, min {v[0]}, max {v[-1]}")
        none = [i for i in sub if not (out[i]["R1"] or out[i]["R2"] or out[i]["R3"])]
        print(f"  reached by no route: {none}")

    rm = [i for i in rows if la[i]["class"] == "retrieval-miss"]
    sm = [i for i in rows if la[i]["class"] == "salience-miss"]
    summary(rm, "retrieval misses (primary)")
    summary([i for i in rm if "impression" in out[i]["kinds"]], "retrieval misses with an impression prior")
    summary([i for i in rm if "impression" not in out[i]["kinds"]], "retrieval misses with no impression prior")
    summary(sm, "salience misses")


if __name__ == "__main__":
    main()
