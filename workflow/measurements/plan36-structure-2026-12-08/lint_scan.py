"""Doc-edit lint events from transcript copies: a gmd lint dangling-anchor/doc/local error on a
.md path, then the first later Edit in the same transcript that replaces the broken link.
Prints one TSV line per event: file, ts, path, broken, fixed, edited-before (paths)."""
import json, re, sys
from pathlib import Path
TX = Path(sys.argv[1])
ERR = re.compile(r"([\w./~-]+\.md):(\d+):?\s*(?:\[(?:ERROR|WARN\w*)\s+|(?:error|warning):\s*\[)(dangling-(?:anchor|doc|local))\]\s*(\[\[[^\]\n]+\]\])")
LINK = re.compile(r"\[\[[^\]\n]+\]\]")
PFX = re.compile(r"^(/Volumes/littlebig/[^/]+/|/Users/[^/]+/claude_tools/refmatrix/|/Users/[^/]+/refmatrix/|/private/tmp/[^ ]*?/(?=workflow|docs|src|\.claude))")
def rel(p): return PFX.sub("", p)
def texts(c):
    if isinstance(c, str): yield c
    elif isinstance(c, list):
        for x in c:
            if isinstance(x, dict):
                if x.get("type") == "text": yield x.get("text", "")
                elif x.get("type") == "tool_result": yield from texts(x.get("content"))
out = []
files = sorted(TX.glob("*/subagents/*.jsonl")) + sorted(TX.glob("*.jsonl"))
for f in files:
    evs = []
    for line in open(f, errors="replace"):
        try: d = json.loads(line)
        except Exception: continue
        ts = d.get("timestamp"); c = (d.get("message") or {}).get("content")
        if not isinstance(c, list): continue
        for x in c:
            if not isinstance(x, dict): continue
            if x.get("type") == "tool_use" and x.get("name") in ("Edit", "MultiEdit", "Write"):
                inp = x.get("input") or {}
                fp = rel(inp.get("file_path", ""))
                pairs = [(inp.get("old_string", ""), inp.get("new_string", ""))] if x["name"] == "Edit" else \
                        [(e.get("old_string", ""), e.get("new_string", "")) for e in inp.get("edits", [])] if x["name"] == "MultiEdit" else \
                        [("", inp.get("content", ""))]
                evs.append(("edit", ts, fp, pairs))
            elif x.get("type") == "tool_result":
                for t in texts(x.get("content")):
                    for m in ERR.finditer(t):
                        evs.append(("err", ts, rel(m.group(1)), m.group(3), m.group(4)))
    seen = set()
    for i, e in enumerate(evs):
        if e[0] != "err": continue
        _, ts, path, code, broken = e
        key = (path, broken)
        if key in seen or "probe" in broken: continue
        seen.add(key)
        fixed = None
        for e2 in evs[i + 1:]:
            if e2[0] == "edit" and (e2[2].endswith(path) or path.endswith(e2[2])):
                for old, new in e2[3]:
                    if broken in old:
                        lo = [l for l in LINK.findall(old)]
                        ln = [l for l in LINK.findall(new)]
                        cand = [l for l in ln if l not in lo]
                        fixed = cand[0] if cand else "REMOVED"
                        break
                if fixed: break
        before = sorted({e2[2] for e2 in evs[:i] if e2[0] == "edit" and e2[2].endswith(".md")} |
                        {e2[2] for e2 in evs[:i] if e2[0] == "edit"})
        out.append((f.parent.parent.name[:8] if f.parent.name == "subagents" else "main", f.stem[:24], ts, code, path, broken, fixed or "NONE", ",".join(before)))
for o in out:
    print("\t".join(str(x) for x in o))
