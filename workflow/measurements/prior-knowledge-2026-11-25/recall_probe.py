"""M7 recall test (pre-registered at 908b2865, #prereg-recall).

Why: for each finding both labellers call a retrieval miss, would today's recall, given the
author's brief, have returned the prior? The share that does estimates what agent-start context
(I1.g) would have prevented. The brief is the lead's Agent-call prompt to the author (read from
a COPY of the transcripts under M7_ROOT) or the author's `workflow/agents/<name>.md` file; only
ids and booleans are printed, never brief text or command output.
"""
from __future__ import annotations

import glob
import json
import os
import re
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
ROOT = Path(os.environ["M7_ROOT"])
RMX = os.path.expanduser("~/claude_tools/refmatrix/scripts/rmx-master")

# authors per row, from the reports and both labellers' reasons
AUTHORS = {
    "294a-r1-b-1": ["red-294a", "green-294a"], "294a-r1-s-1": ["red-294a", "green-294a"],
    "315-r1-S4": ["red-315", "green-315"], "31a-spec-r1-B2": ["arch-31a"],
    "31b-spec-r1-B1": ["arch-31b"], "31b-spec-r1-B2": ["arch-31b"], "b318-r1-B1": ["fix-handoff"],
    "cah-r1-b-1": ["red-cah", "green-cah"], "cah-r1-b-2": ["red-cah", "green-cah"],
    "t02-r1-B1": ["red-t02", "green-t02"], "t02-r1-B2": ["red-t02", "green-t02"],
    "t03-r1-B1": ["green-t03"], "t08-r1-S2": ["red-t08"],
}


def briefs():
    found = {}
    files = sorted(glob.glob(str(ROOT / "tx" / "*.jsonl"))) + sorted(glob.glob(str(ROOT / "tx" / "*" / "subagents" / "*.jsonl")))
    want = {a for v in AUTHORS.values() for a in v}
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
                    if nm in want and nm not in found and inp.get("prompt"):
                        found[nm] = ("agent-call", inp["prompt"])
    for nm in want - set(found):
        p = REPO / "workflow" / "agents" / f"{nm}.md"
        if p.exists():
            t = p.read_text()
            body = t.split("\n---", 1)[1] if t.startswith("---") else t
            found[nm] = ("brief-file", body)
    return found


def first_words(text, n=300):
    return " ".join(text.split()[:n])


def tokens_of(prior):
    m = re.search(r"bug[-_](\d+)", prior)
    if prior.startswith("bug_registry") and m:
        return [f"bug-{m.group(1)}"]
    return [prior.split("#")[0].lower().replace("_", "-")]


def hit(out, prior):
    o = out.lower().replace("_", "-")
    return all(t in o for t in tokens_of(prior))


def run(args):
    r = subprocess.run([RMX] + args, capture_output=True, text=True, timeout=300)
    if r.returncode != 0:
        print(f"  rmx-master {args[0]} exit {r.returncode} (stderr {len(r.stderr)} chars)")
    return r.stdout


def main():
    A = {json.loads(l)["id"]: json.loads(l) for l in open(HERE / "labels-a.jsonl")}
    B = {json.loads(l)["id"]: json.loads(l) for l in open(HERE / "labels-b.jsonl")}
    br = briefs()
    print("briefs found:", {k: v[0] for k, v in sorted(br.items())},
          "missing:", sorted({a for v in AUTHORS.values() for a in v} - set(br)))
    cache = {}
    res = {}
    for rid, authors in AUTHORS.items():
        assert A[rid]["class"] == B[rid]["class"] == "retrieval-miss", rid
        row = {"recall": {"a": False, "b": False}, "context": {"a": False, "b": False}, "authors": 0}
        for au in authors:
            if au not in br:
                continue
            row["authors"] += 1
            q = first_words(br[au][1])
            for verb, args in (("recall", ["memory", "recall", q, "--k", "10"]), ("context", ["context", q])):
                key = (au, verb)
                if key not in cache:
                    cache[key] = run(args)
                for lab, L in (("a", A), ("b", B)):
                    row[verb][lab] |= hit(cache[key], L[rid]["prior"])
        res[rid] = row
        print(f"{rid}: authors with a brief {row['authors']}; recall A {int(row['recall']['a'])} "
              f"B {int(row['recall']['b'])}; context A {int(row['context']['a'])} B {int(row['context']['b'])}")
    n = sum(1 for r in res.values() if r["authors"])
    for verb in ("recall", "context"):
        e = sum(1 for r in res.values() if r["authors"] and (r[verb]["a"] or r[verb]["b"]))
        a = sum(1 for r in res.values() if r["authors"] and r[verb]["a"])
        b = sum(1 for r in res.values() if r["authors"] and r[verb]["b"])
        print(f"{verb}: either {e}/{n}, A's prior {a}/{n}, B's prior {b}/{n}")


if __name__ == "__main__":
    main()
