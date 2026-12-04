"""Check the draft: every feedback memory once, successors above targets (file rel: lines and
the catalog copy's successors, both)."""
import json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from classes import CLASSES
mem = Path(sys.argv[1]); graph = json.load(open(sys.argv[2]))
fb = sorted(p.stem for p in mem.glob("feedback_*.md"))
ids = ["feedback_" + x for _s, _t, xs in CLASSES for x in xs]
bad = 0
for i in set(ids):
    if ids.count(i) > 1: print("DUP", i); bad += 1
for i in fb:
    if i not in ids: print("MISSING", i); bad += 1
for i in ids:
    if i not in fb: print("NOFILE", i); bad += 1
edges = set()
for p in mem.glob("feedback_*.md"):
    for v, t in re.findall(r"^rel:\s*(amends|supersedes)\s*->\s*\[\[([^\]#]+)", p.read_text(), re.M):
        edges.add((p.stem, t, "file"))
for t, srcs in graph["successors"].items():
    for s in srcs: edges.add((s, t, "store"))
pairs = {}
for s, t, w in edges: pairs.setdefault((s, t), set()).add(w)
cross = same = 0
for (s, t), w in sorted(pairs.items()):
    if not (s.startswith("feedback_") and t.startswith("feedback_")): continue
    cs = [slug for slug, _t, xs in CLASSES if s[9:] in xs]; ct = [slug for slug, _t, xs in CLASSES if t[9:] in xs]
    if cs != ct: cross += 1; continue
    same += 1
    xs = next(xs for slug, _t, xs in CLASSES if slug == cs[0])
    if xs.index(s[9:]) > xs.index(t[9:]): print("RANK", s, "below", t, cs[0]); bad += 1
only = {k: v for k, v in pairs.items() if len(v) == 1 and k[0].startswith("feedback_") and k[1].startswith("feedback_")}
print("feedback files", len(fb), "classes", len(CLASSES), "placed", len(ids))
print("feedback->feedback edges", same + cross, "same-class", same, "cross-class", cross)
print("edges in one source only:", {k: sorted(v) for k, v in only.items()})
for slug, title, xs in CLASSES: print(f"  {slug:10} {len(xs):3}  {title}")
print("BAD", bad); sys.exit(1 if bad else 0)
