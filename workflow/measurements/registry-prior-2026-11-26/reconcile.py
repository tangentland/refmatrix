"""M8 reconciler: the bug registry reviewed like M7 (prior / reach / class), both labellers merged.

Why: the M8 brief (workflow/agents/m8-registry-prior.md#full-run) asks the reconciler for the
overlap kappa (drift check on the 20 rows after the pilot), the class shares with Wilson intervals
over every labelled row, a family grouping of root causes, the read-the-registry-first sibling
test, and inputs for the forward-column proposal. Ids, labels, counts and registry-derived numbers
only: no transcript or prompt text is read here.

Run from the repo root: python3 workflow/measurements/registry-prior-2026-11-26/reconcile.py
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import random
import re
import subprocess
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
REGISTRY = Path("workflow/bug_registry.md")
CLASSES = ["retrieval-miss", "salience-miss", "check-gap", "novel"]
SEED = "m8"


def split_row(line: str) -> list[str]:
    """Split a GMD table row on | outside backtick spans and not escaped (population.py's rule)."""
    body = line.rstrip("\n").strip()
    body = body[1:] if body.startswith("|") else body
    body = body[:-1] if body.endswith("|") and not body.endswith("\\|") else body
    cells, cur, tick, i = [], [], False, 0
    while i < len(body):
        ch = body[i]
        if ch == "\\" and i + 1 < len(body) and body[i + 1] == "|":
            cur.append("|")
            i += 2
            continue
        if ch == "`":
            tick = not tick
        if ch == "|" and not tick:
            cells.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
        i += 1
    cells.append("".join(cur).strip())
    return cells


def load(name: str) -> dict[str, dict]:
    p = HERE / name
    return {r["id"]: r for r in (json.loads(l) for l in open(p) if l.strip())}


def sha(i: str) -> str:
    return hashlib.sha256(i.encode()).hexdigest()


def kappa(pairs):
    n = len(pairs)
    if n == 0:
        return float("nan")
    po = sum(a == b for a, b in pairs) / n
    ca, cb = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    pe = sum(ca[c] * cb[c] for c in set(ca) | set(cb)) / (n * n)
    return (po - pe) / (1 - pe) if pe < 1 else float("nan")


def kci(pairs, n=2000):
    """Percentile bootstrap over rows, 2,000 resamples, random.Random('m8'); NaN resamples dropped."""
    rng = random.Random(SEED)
    # NaN (a resample with one class only) is dropped BEFORE sorting: NaN breaks sort order.
    xs = [kappa([pairs[rng.randrange(len(pairs))] for _ in pairs]) for _ in range(n)]
    xs = sorted(x for x in xs if x == x)
    return xs[int(0.025 * len(xs))], xs[int(0.975 * len(xs)) - 1], n - len(xs)


def wilson(k, n, z=1.96):
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    w = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - w), min(1.0, c + w))


def norm_doc(prior: str) -> str:
    return prior.split("#")[0].lower().replace("_", "-")


def report_agreement(title, a, b, ids):
    ids = [i for i in ids if i in a and i in b]
    pairs = [(a[i]["class"], b[i]["class"]) for i in ids]
    k = kappa(pairs)
    lo, hi, dropped = kci(pairs)
    ng = [i for i in ids if not a[i].get("generic") and not b[i].get("generic")]
    png = [(a[i]["class"], b[i]["class"]) for i in ng]
    kg = kappa(png)
    lg, hg, _ = kci(png)
    print(f"## {title}: n={len(ids)}")
    print(f"kappa(class, all rows) = {k:.3f} [{lo:.3f}, {hi:.3f}] (bootstrap NaN dropped {dropped})")
    print(f"kappa(class, no generic) = {kg:.3f} [{lg:.3f}, {hg:.3f}] n={len(ng)}")
    print(f"raw class agreement = {sum(x == y for x, y in pairs)}/{len(pairs)}")
    print("confusion (rows A, cols B):", "  ".join(CLASSES))
    for ca in CLASSES:
        print(f"  {ca:15s}", [sum(1 for x, y in pairs if x == ca and y == cb) for cb in CLASSES])
    ex = sum(a[i]["prior"].lower() == b[i]["prior"].lower() for i in ids)
    sa = sum(norm_doc(a[i]["prior"]) == norm_doc(b[i]["prior"]) for i in ids)
    nn = [i for i in ids if a[i]["prior"] != "none" and b[i]["prior"] != "none"]
    sann = sum(norm_doc(a[i]["prior"]) == norm_doc(b[i]["prior"]) for i in nn)
    print(f"prior exact = {ex}/{len(ids)}; same-artifact = {sa}/{len(ids)}; "
          f"same-artifact where neither is none = {sann}/{len(nn)}")
    print(f"reach agreement = {sum(a[i]['reach'] == b[i]['reach'] for i in ids)}/{len(ids)}; "
          f"author agreement = {sum(a[i].get('author','').split(':')[0] == b[i].get('author','').split(':')[0] for i in ids)}/{len(ids)}")
    for i in ids:
        if a[i]["class"] != b[i]["class"] or norm_doc(a[i]["prior"]) != norm_doc(b[i]["prior"]):
            print(f"  DIS {i}: A {a[i]['class']}/{a[i]['reach']}/{a[i]['prior']}/{a[i].get('author','?')}"
                  f"  |  B {b[i]['class']}/{b[i]['reach']}/{b[i]['prior']}/{b[i].get('author','?')}")
    print()


# Root-cause families, assigned mechanically from the registry's Tags cell (first match wins, in
# this order). Mechanism-specific families come first so a tagged flaky budget test lands in the
# test family, a silent ranking leg in silent-failure.
FAMILIES = [
    ("silent-failure", {"silent-failure", "silent", "loud-failure", "false-negative", "data-loss"}),
    ("test-isolation", {"tests", "flaky", "fixture", "sandbox", "conftest", "test-isolation",
                        "isolation", "lane", "mini", "base-failure", "test", "pytest"}),
    ("budget-latency", {"timeout", "budget", "latency", "load", "performance", "hang", "wedge", "qos",
                        "slow", "deadline"}),
    ("daemon-concurrency", {"daemon", "lock", "writer-lock", "shutdown", "race", "launchd", "hub",
                            "shared-worker", "shared-workers", "models", "split-brain", "duckdb",
                            "writer-slot", "worker", "concurrency", "busy-not-absent"}),
    ("graph-consistency", {"replica", "replay", "facts-log", "evidence", "edges", "rel", "gmd-blocks",
                           "anchors", "purge", "linkages", "compaction", "ingest", "sync", "bridge",
                           "ingest-gmd", "partition", "index", "stale-graph"}),
    ("generated-config", {"hooks", "hook", "install-hooks", "settings", "cat-herder", "fleet", "mcp",
                          "verbs", "parity", "cli", "commands", "templates"}),
    ("retrieval-ranking", {"recall", "rerank", "bm25", "scan-prompt", "ranking", "query", "pql", "dsl",
                           "context", "grep", "fuse", "memory-recall"}),
    ("memory-session", {"memory", "stm", "focus", "save-state", "session-resolver", "composite",
                        "handoff", "session"}),
    ("docs-process", {"gmd", "lint", "docs", "brief", "lead-slip", "readme", "git", "gate", "process"}),
]


def family(tags: str) -> str:
    ts = {t.strip().strip("`").lower() for t in tags.split(",")}
    for name, keys in FAMILIES:
        if ts & keys:
            return name
    return "other"


def registry_rows():
    rows = {}
    for line in open(REGISTRY):
        m = re.match(r"^\| (bug-\d+) \|", line)
        if m:
            c = split_row(line)
            rows[m.group(1)] = {"symptom": c[1], "files": c[2], "cause": c[3], "tags": c[-3]}
    return rows


def tokens(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z_][a-z0-9_.]{2,}", text.lower())
            if t not in {"the", "and", "for", "src", "refmatrix", "py", "md", "not", "with"}]


def tfidf_rank(query: str, docs: dict[str, str]) -> list[str]:
    n = len(docs)
    toks = {k: Counter(tokens(v)) for k, v in docs.items()}
    df = Counter(t for c in toks.values() for t in c)
    q = Counter(tokens(query))
    scores = {}
    for k, c in toks.items():
        s = sum(qv * (1 + math.log(c[t])) * math.log((n + 1) / (df[t] + 0.5))
                for t, qv in q.items() if c.get(t))
        scores[k] = s
    return [k for k, s in sorted(scores.items(), key=lambda kv: -kv[1]) if s > 0]


def num(bid: str) -> int:
    return int(bid.split("-")[1])


def main():
    pop = list(csv.DictReader(open(HERE / "population.tsv"), delimiter="\t"))
    order = sorted((r["id"] for r in pop), key=sha)
    pilot, overlap, overlap2 = order[:15], order[15:35], order[35:55]
    pa, pb = load("labels-pilot-a.jsonl"), load("labels-pilot-b.jsonl")
    fa, fb = load("labels-full-a.jsonl"), load("labels-full-b.jsonl")
    print(f"population {len(pop)}; pilot {len(pilot)}; overlap {len(overlap)}; "
          f"A full {len(fa)}; B full {len(fb)}\n")

    # Coverage check: every population row labelled by its owner.
    def owner(i):
        return "a" if int(sha(i)[-1], 16) % 2 == 0 else "b"
    missing = [i for i in order[15:] if (fa if owner(i) == "a" else fb).get(i) is None]
    print("population rows missing their owner's label:", missing or "none", "\n")

    report_agreement("PILOT (carried over)", pa, pb, pilot)
    report_agreement("OVERLAP 1 (re-scored under R7-R11)", fa, fb, overlap)
    report_agreement("OVERLAP 2 (rows 36-55 in sha256 order; the result, L-brief #rubric-added-2)",
                     fa, fb, overlap2)

    # Pooled over the 55 double-labelled rows, and the binary question "did a prior exist".
    pa_all = {**pa, **{i: fa[i] for i in overlap + overlap2 if i in fa}}
    pb_all = {**pb, **{i: fb[i] for i in overlap + overlap2 if i in fb}}
    report_agreement("POOLED (pilot + overlap 1 + overlap 2)", pa_all, pb_all, pilot + overlap + overlap2)
    for title, ids in (("overlap 1", overlap), ("overlap 2", overlap2),
                       ("pooled", pilot + overlap + overlap2)):
        prs = [("prior" if pa_all[i]["class"] != "novel" else "none",
                "prior" if pb_all[i]["class"] != "novel" else "none") for i in ids]
        lo, hi, _ = kci(prs)
        print(f"kappa(prior exists vs novel, {title}) = {kappa(prs):.3f} [{lo:.3f}, {hi:.3f}]")
    print()

    # One label per row: the owner's label (A even digit, B odd), pilot and overlap included.
    final = {}
    for i in order:
        full, pil = (fa, pa) if owner(i) == "a" else (fb, pb)
        # A pilot row re-scored under R7-R11 lives in the full file; otherwise the pilot label.
        src = full if (i in full) else pil
        if i in src:  # a missing row is already listed above; it is counted out, not guessed
            final[i] = src[i]
    n = len(final)
    print(f"## CLASS SHARES over all {n} labelled rows (owner's label)")
    cc = Counter(r["class"] for r in final.values())
    for c in CLASSES:
        lo, hi = wilson(cc[c], n)
        print(f"  {c:15s} {cc[c]:3d}  {cc[c]/n:.3f}  [{lo:.3f}, {hi:.3f}]")
    gen = sum(1 for r in final.values() if r.get("generic"))
    print(f"  generic (R3) rows: {gen}")
    print("  reach:", dict(Counter(r["reach"] for r in final.values())))
    print("  prior_kind:", dict(Counter(r["prior_kind"] for r in final.values())))
    au = Counter(r.get("author", "?").split(":")[0] for r in final.values())
    print("  author:", dict(au))
    for who in ("lead", "subagent"):
        sub = [r for r in final.values() if r.get("author", "?").split(":")[0] == who]
        cs = Counter(r["class"] for r in sub)
        print(f"  class | author={who} (n={len(sub)}):", "  ".join(
            f"{c}={cs[c]} {cs[c]/len(sub):.3f} [{wilson(cs[c], len(sub))[0]:.3f}, "
            f"{wilson(cs[c], len(sub))[1]:.3f}]" for c in CLASSES))
    # Sensitivity: agreed rows only on the 35 double-labelled rows.
    both = pilot + overlap + overlap2
    agreed = [i for i in both if i in (pa if i in pilot else fa) and i in (pb if i in pilot else fb)
              and (pa if i in pilot else fa)[i]["class"] == (pb if i in pilot else fb)[i]["class"]]
    print(f"  double-labelled rows agreeing on class: {len(agreed)}/{len(both)}")
    # Not-novel share with interval: what could have been known at all.
    nn = n - cc["novel"]
    print(f"  prior exists (not novel): {nn}/{n} = {nn/n:.3f} {tuple(round(x, 3) for x in wilson(nn, n))}")
    print()

    reg = registry_rows()
    print("## FAMILIES (mechanical, from the Tags cell)")
    fam = defaultdict(list)
    for i, r in final.items():
        fam[family(reg[i]["tags"])].append(r)
    for f, rs in sorted(fam.items(), key=lambda kv: -len(kv[1])):
        c = Counter(r["class"] for r in rs)
        nov = c["novel"]
        lo, hi = wilson(len(rs) - nov, len(rs))
        print(f"  {f:18s} n={len(rs):3d}  prior-exists {len(rs)-nov:2d} [{lo:.2f}, {hi:.2f}]  " +
              "  ".join(f"{k}={c[k]}" for k in CLASSES))
    # Priors that recur: the artifact most often named as the earliest prior.
    pc = Counter(norm_doc(r["prior"]) for r in final.values() if r["prior"] != "none")
    print("  most-cited priors:", pc.most_common(12))
    print()

    print("## READ-THE-REGISTRY-FIRST (sibling) TEST")
    sib = {i: r for i, r in final.items() if r["prior_kind"] == "bug-row"}
    print(f"  rows whose earliest prior is an earlier registry row: {len(sib)}/{n} "
          f"{tuple(round(x, 3) for x in wilson(len(sib), n))}")
    # Later registry rows named in `why` (R2: later reached artifacts) as covering siblings too.
    named = {}
    for i, r in final.items():
        ids = {f"bug-{m}" for m in re.findall(r"bug-(\d{3})", r["why"]) if int(m) < num(i)}
        if ids:
            named[i] = sorted(ids)
    print(f"  rows whose label names any earlier bug row (prior or why): {len(named)}/{n}")
    # Search test: would a registry search by the files the author was editing have surfaced the
    # sibling? Query = the later row's Files cell; corpus = rows numbered below the sibling's
    # successor (the rows that existed when the sibling could have been read); hit = top 5.
    hits, hits2, ranks = 0, 0, []
    for i, r in sorted(sib.items()):
        prior_id = r["prior"].split("#")[-1] if r["prior"].startswith("bug_registry#") else None
        if not prior_id or prior_id not in reg:
            ranks.append((i, prior_id, "unparsed", "unparsed"))
            continue
        corpus = {k: " ".join([v["symptom"], v["files"], v["cause"], v["tags"]])
                  for k, v in reg.items() if num(k) < num(i)}
        ranked = tfidf_rank(reg[i]["files"], corpus)
        rk = ranked.index(prior_id) + 1 if prior_id in ranked else None
        # Upper bound: the query an author who already knew the mechanism would type.
        ranked2 = tfidf_rank(reg[i]["cause"], corpus)
        rk2 = ranked2.index(prior_id) + 1 if prior_id in ranked2 else None
        ranks.append((i, prior_id, rk, rk2))
        hits += rk is not None and rk <= 5
        hits2 += rk2 is not None and rk2 <= 5
    print(f"  files-query search ranks the sibling in the top 5: {hits}/{len(sib)} "
          f"{tuple(round(x, 3) for x in wilson(hits, len(sib)))}")
    print(f"  root-cause-query (upper bound) ranks it in the top 5: {hits2}/{len(sib)} "
          f"{tuple(round(x, 3) for x in wilson(hits2, len(sib)))}")
    for i, p, rk, rk2 in ranks:
        print(f"    {i} <- {p}: files-query rank {rk}, cause-query rank {rk2}")
    # Did the rule as written apply? .claude/rules/bug-registry.md says read the registry BEFORE
    # FIXING. Count sibling rows whose defect commit (first sha in `why`) is itself a fix commit.
    fixy = 0
    for i, r in sorted(sib.items()):
        # B records the defect commit in `defect_commit`; A's labels name it first in `why`.
        m = re.match(r"([0-9a-f]{7,40})$", r.get("defect_commit", "")) or \
            re.search(r"\b([0-9a-f]{8})\b", r["why"])
        subj = ""
        if m:
            out = subprocess.run(["git", "log", "-1", "--format=%s", m.group(1)],
                                 capture_output=True, text=True)
            subj = out.stdout.strip() if out.returncode == 0 else ""
        isfix = bool(re.search(r"\bfix|remedy|fold|GREEN|bug-\d+", subj, re.I))
        fixy += isfix
        print(f"    {i}: defect sha {m.group(1) if m else '-'} fix-commit={isfix}")
    print(f"  sibling rows whose defect commit was itself a fix (the rule applied): {fixy}/{len(sib)}")


if __name__ == "__main__":
    main()
