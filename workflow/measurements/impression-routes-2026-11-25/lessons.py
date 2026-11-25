"""M9 Part A, lesson level (the lead's addition, 2026-11-25): rank LESSONS, not files.

Why: ranking by impression file lets a ledger (16-63 bullets) win a class on its bullets'
combined citations, so SA-3's index line named five ledgers. Here each standalone impression
and each ledger bullet is one lesson (`<impression-id>` or `<ledger-id>#<imp-anchor>`), carrying
its own Part A label and its own citation count, with a one-line gist (the bullet's headline,
its first sentence). Writes classes-lessons.jsonl and prints the per-class top five. Reads a
copy of the memory dir (M9_ROOT); writes nothing there.
"""
from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import classes as A  # noqa: E402


def bullet_items(text):
    """{anchor: full bullet text} for list items carrying an {#imp-…} anchor."""
    out = {}
    cur = []
    for line in text.splitlines() + ["- "]:
        if line.startswith("- ") or not line.strip() or line.startswith("#"):
            if cur:
                block = " ".join(x.strip() for x in cur)
                for a in re.findall(r"\{#(imp-[\w-]+)\}", block):
                    out.setdefault(a, block)
            cur = [line] if line.startswith("- ") else []
        elif cur:
            cur.append(line)
    return out


def gist(block):
    t = re.sub(r"\{#[\w-]+\}", "", block)
    t = re.sub(r"^-\s*", "", t.strip())
    t = re.sub(r"^\d{4}-\d{2}-\d{2}[^:—]*?(?:\):|—)\s*", "", t)
    t = t.replace("**", "")
    s = re.split(r"(?<=[.!?])\s", t, maxsplit=1)[0].strip()
    return (s[:157] + "...") if len(s) > 160 else s


def lessons(items, cites):
    out = []
    for it in items:
        if not it["bullets"]:
            out.append({"lesson": it["id"], "impression": it["id"], "class": it["class"],
                        "citations": cites[it["id"]], "gist": it["title"], "created": it["created"]})
            continue
        text = (A.IMP / f"{it['id']}.md").read_text(errors="replace")
        blocks = bullet_items(text)
        for a, cl in it["bullets"].items():
            out.append({"lesson": f"{it['id']}#{a}", "impression": it["id"], "class": cl,
                        "citations": cites[(it["id"], a)], "gist": gist(blocks.get(a, a)),
                        "created": it["created"]})
    return out


def top_lessons(ls, n=5):
    by = defaultdict(list)
    for l in ls:
        by[l["class"]].append(l)
    return {k: sorted(v, key=lambda l: (-l["citations"], l["lesson"]))[:n] for k, v in by.items()}


def main():
    items = A.load()
    cites = A.cite_counts(items)
    A.classify(items, cites)
    ls = lessons(items, cites)
    # Every lesson, with its headline as the gist (the full ranking).
    with open(HERE / "lessons-all.jsonl", "w") as f:
        for l in sorted(ls, key=lambda l: (l["class"], -l["citations"], l["lesson"])):
            f.write(json.dumps({k: l[k] for k in ("lesson", "class", "citations", "gist")}) + "\n")
    # The lead's map: top five per class (other:* included), each with a hand-written
    # imperative gist of at most 80 characters (lesson_gists.tsv); a missing gist is an error.
    gists = dict(l.rstrip("\n").split("\t") for l in open(HERE / "lesson_gists.tsv") if l.strip())
    with open(HERE / "classes-lessons.jsonl", "w") as f:
        for k, v in sorted(top_lessons(ls).items(), key=lambda kv: (not kv[0].startswith("SA"), kv[0])):
            for rank, l in enumerate(v, 1):
                g = gists.get(l["lesson"])
                if not g or len(g) > 80:
                    raise SystemExit(f"gist missing or over 80 chars: {l['lesson']}")
                f.write(json.dumps({"class": k, "rank": rank, "lesson": l["lesson"],
                                    "citations": l["citations"], "gist": g}) + "\n")
    print(f"lessons {len(ls)} (standalone {sum(1 for l in ls if '#' not in l['lesson'])}, bullets "
          f"{sum(1 for l in ls if '#' in l['lesson'])}); uncited {sum(1 for l in ls if not l['citations'])}")
    for k, v in sorted(top_lessons(ls).items(), key=lambda kv: (not kv[0].startswith("SA"), kv[0])):
        print(f"{k}:")
        for l in v:
            print(f"  {l['lesson'].replace('impression_bsd_', '')} ({l['citations']}) {l['gist']}")


if __name__ == "__main__":
    main()
