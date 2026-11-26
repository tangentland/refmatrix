"""M9 Part A: the 84 ch-bsd impressions classed by the self-audit question they would have
answered (workflow/SELF_AUDIT.md #questions, SA-1 .. SA-8) or `other:<label>`, ranked within each
class by report citations. Feeds R3 (the MEMORY.md index lines) and the lead's tags.

Why: M7 found impressions do not reach authors (the renderer folds all 84 into one line). The
class labels are the measurer's judgement, one per standalone impression and one per ledger
bullet (labels_standalone.tsv, labels_bullets.tsv); a ledger counts once, by its dominant bullet
class (ties: the class whose bullets are cited more, then by name). Reads a COPY of the memory dir
(M9_ROOT/memory); writes nothing there. Ids, titles and counts only.
"""
from __future__ import annotations

import json
import os
import re
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
IMP = Path(os.environ["M9_ROOT"]) / "memory" / "impressions"
CODE = {"1": "SA-1", "2": "SA-2", "3": "SA-3", "4": "SA-4", "5": "SA-5", "6": "SA-6", "7": "SA-7",
        "8": "SA-8", "m": "other:measurement-validity", "p": "other:test-power",
        "i": "other:identity-keys", "s": "other:spec-consistency", "r": "other:premise-check",
        "c": "other:state-lifecycle", "d": "other:deploy-reach", "x": "other:auditor-practice"}
REPORT_DATE = re.compile(r"(\d{4}-\d{2}-\d{2})")


def tsv(name):
    return [l.rstrip("\n").split("\t") for l in open(HERE / name) if l.strip()]


def reports():
    """[(date, lines)] for every ch-bsd report; date from the filename (YYYY-MM-DD-…)."""
    out = []
    for p in sorted((REPO / "workflow" / "bullshit").glob("*.md")):
        m = REPORT_DATE.match(p.name)
        out.append((m.group(1) if m else None, p.read_text(errors="replace").splitlines()))
    return out


def load():
    std = {k: CODE[v] for k, v in tsv("labels_standalone.tsv")}
    blab = [(k, CODE[v]) for k, v in tsv("labels_bullets.tsv")]
    items = []
    for p in sorted(IMP.glob("*.md")):
        t = p.read_text(errors="replace")
        idm = re.search(r"^id:\s*\"?([^\"\n]+)", t, re.M)
        tm = re.search(r"^title:\s*\"(.*)\"\s*$", t, re.M)
        cm = re.search(r"^\s*created:\s*\"?(\d{4}-\d{2}-\d{2})", t, re.M)
        anchors = re.findall(r"\{#(imp-[\w-]+)\}", t)
        bullets = {}
        for a in dict.fromkeys(anchors):
            hits = [c for k, c in blab if a == k] or [c for k, c in blab if a.startswith(k)]
            if len(hits) != 1:
                raise SystemExit(f"bullet {a} in {p.stem}: {len(hits)} labels")
            bullets[a] = hits[0]
        stem = p.stem
        short = stem.replace("impression_bsd_", "")
        items.append({"id": idm.group(1).strip() if idm else stem, "title": tm.group(1) if tm else stem,
                      "created": cm.group(1) if cm else None, "bullets": bullets,
                      "class": std.get(short)})
    used = {k for k, _ in blab}
    seen = {b for it in items for b in it["bullets"]}
    unused = [k for k in used if not any(a == k or a.startswith(k) for a in seen)]
    if len(seen) != len(blab):
        raise SystemExit(f"bullets {len(seen)} vs labels {len(blab)}")
    if unused:
        raise SystemExit(f"unused bullet labels: {unused}")
    return items


def cite_counts(items, before: "str | None" = None):
    """{id: count, (id, anchor): count}: lines naming the id or the anchor, in reports dated
    strictly before `before` (all reports when None)."""
    pats = {}
    for it in items:
        pats[it["id"]] = re.compile(re.escape(it["id"]) + r"(?![\w])")
        for a in it["bullets"]:
            pats[(it["id"], a)] = re.compile(re.escape(a) + r"(?![\w-])")
    c = Counter()
    for d, lines in reports():
        if before is not None and (d is None or d >= before):
            continue
        for line in lines:
            if "imp" not in line and "impression" not in line:
                continue
            for it in items:
                hit_any = False
                if pats[it["id"]].search(line):
                    hit_any = True
                for a in it["bullets"]:
                    if pats[(it["id"], a)].search(line):
                        c[(it["id"], a)] += 1
                        hit_any = True
                if hit_any:
                    c[it["id"]] += 1
    return c


def classify(items, cites):
    for it in items:
        if it["bullets"]:
            bc = Counter(it["bullets"].values())
            best = max(bc.values())
            tied = [k for k, v in bc.items() if v == best]
            cit = {k: sum(cites[(it["id"], a)] for a, cl in it["bullets"].items() if cl == k) for k in tied}
            it["class"] = sorted(tied, key=lambda k: (-cit[k], k))[0]
            it["ledger_bullet_classes"] = dict(sorted(bc.items(), key=lambda kv: (-kv[1], kv[0])))
            it["tie"] = len(tied) > 1
    return items


def top_by_class(items, cites, n=5):
    by = defaultdict(list)
    for it in items:
        by[it["class"]].append(it)
    return {k: sorted(v, key=lambda it: (-cites[it["id"]], it["id"]))[:n] for k, v in by.items()}


def main():
    items = load()
    cites = cite_counts(items)
    classify(items, cites)
    out = HERE / "classes.jsonl"
    with open(out, "w") as f:
        for it in sorted(items, key=lambda it: it["id"]):
            row = {"id": it["id"], "class": it["class"], "citations": cites[it["id"]], "title": it["title"]}
            if it["bullets"]:
                row["ledger_bullet_classes"] = it["ledger_bullet_classes"]
            f.write(json.dumps(row) + "\n")
    cls = Counter(it["class"] for it in items)
    bul = Counter(c for it in items for c in it["bullets"].values())
    print(f"impressions {len(items)} (ledgers {sum(1 for i in items if i['bullets'])}, bullets "
          f"{sum(len(i['bullets']) for i in items)}); ledger ties broken by citations: "
          f"{sum(1 for i in items if i.get('tie'))}")
    print("per class (impressions | bullets):")
    for k in sorted(set(cls) | set(bul), key=lambda k: (not k.startswith("SA"), k)):
        print(f"  {k}: {cls.get(k, 0)} | {bul.get(k, 0)}")
    print("top five per class (id, citations):")
    for k, v in sorted(top_by_class(items, cites).items(), key=lambda kv: (not kv[0].startswith("SA"), kv[0])):
        print(f"  {k}: " + "; ".join(f"{it['id']} ({cites[it['id']]})" for it in v))


if __name__ == "__main__":
    main()
