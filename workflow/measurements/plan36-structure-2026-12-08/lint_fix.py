"""Second pass over lint_events.tsv rows (own edit, anchor/local/doc error, repo path): recover
the replacement link from the SAME transcript: the first later Edit/MultiEdit on the path whose
old_string holds the broken link or its `#anchor]]` tail, or a later Write of the path; the
replacement is the one new link to the same doc (any anchor) in the new text, else for a local
link the one new local link. Prints rows with a recovered target."""
import json, re, sys
from pathlib import Path
TX = Path(sys.argv[1]); EV = sys.argv[2]
LINK = re.compile(r"\[\[([^\]\n|]+?)(?:\|[^\]\n]*)?\]\]")
PFX = re.compile(r"^(/Volumes/littlebig/[^/]+/|/Users/[^/]+/claude_tools/refmatrix/|/Users/[^/]+/refmatrix/)")
def rel(p): return PFX.sub("", p)
def doc(l): return l.split("#", 1)[0]
want = []
for line in open(EV):
    f = line.rstrip("\n").split("\t")
    sess, stem, ts, code, path, broken, fixed, before = (f + [""] * 8)[:8]
    if path.startswith("/") or path not in before.split(","):
        continue
    want.append((sess, stem, ts, code, path, broken[2:-2]))
byfile = {}
for w in want:
    byfile.setdefault(w[1], []).append(w)
for fp in list(TX.glob("*/subagents/*.jsonl")) + list(TX.glob("*.jsonl")):
    stem = fp.stem[:24]
    if stem not in byfile:
        continue
    evs = []
    for line in open(fp, errors="replace"):
        try: d = json.loads(line)
        except Exception: continue
        c = (d.get("message") or {}).get("content")
        if not isinstance(c, list): continue
        for x in c:
            if isinstance(x, dict) and x.get("type") == "tool_use" and x.get("name") in ("Edit", "MultiEdit", "Write"):
                inp = x.get("input") or {}
                pairs = [(inp.get("old_string", ""), inp.get("new_string", ""))] if x["name"] == "Edit" else \
                        [(e.get("old_string", ""), e.get("new_string", "")) for e in inp.get("edits", [])] if x["name"] == "MultiEdit" else \
                        [(None, inp.get("content", ""))]
                evs.append((d.get("timestamp") or "", rel(inp.get("file_path", "")), pairs))
    for sess, _, ts, code, path, broken in byfile[stem]:
        if ts in ("None", ""): continue
        D, _, A = broken.partition("#")
        tail = "#" + A + "]]" if A else None
        got = None
        prev = None
        for t, p, pairs in evs:
            if p != path: continue
            if t <= ts:
                for o, n in pairs:
                    if o is None: prev = n
                continue
            for o, n in pairs:
                old = prev if o is None else o
                if o is not None and not (("[[" + broken + "]]") in o or (tail and tail in o)):
                    continue
                lo = set(LINK.findall(old or ""))
                new = [l for l in dict.fromkeys(LINK.findall(n)) if l not in lo]
                if broken in LINK.findall(n):
                    got = "KEPT"; break
                same = [l for l in new if (doc(l) == D and D) or (not D and l.startswith("#"))]
                if len(same) == 1:
                    got = same[0]; break
                if o is not None:
                    got = "AMBIG:" + "|".join(new[:3]) if new else "REMOVED"; break
            if got: break
        print("\t".join([sess, stem, ts, code, path, broken, got or "NONE"]))
