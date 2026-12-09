"""Doc-edit lint rows: own-edit dangling-anchor/local/doc errors on a repo .md whose replacement
link the same transcript's later edit names (lint_scan.py's first pass and lint_fix.py's second,
REMOVED/KEPT/AMBIG/NONE dropped), one row per (path, broken link). Touched = the paths the
transcript edited before the error, most recent last edit first."""
import json, re, sys
from pathlib import Path
TX = Path(sys.argv[1])
PFX = re.compile(r"^(/Volumes/littlebig/[^/]+/|/Users/[^/]+/claude_tools/refmatrix/|/Users/[^/]+/refmatrix/)")
rows = {}
for fn in sys.argv[2:]:
    for line in open(fn):
        f = line.rstrip("\n").split("\t")
        if len(f) < 7: continue
        if fn.endswith("lint_events.tsv"):
            sess, stem, ts, code, path, broken, fixed = f[:7]; broken = broken[2:-2]; fixed = fixed[2:-2] if fixed.startswith("[[") else fixed
        else:
            sess, stem, ts, code, path, broken, fixed = f[:7]
        if path.startswith("/") or fixed in ("NONE", "REMOVED", "KEPT", "") or fixed.startswith("AMBIG") or ts in ("None", ""):
            continue
        rows.setdefault((path, broken), (stem, ts, code, fixed))
out = []
for (path, broken), (stem, ts, code, fixed) in sorted(rows.items(), key=lambda kv: kv[1][1]):
    fp = next(iter(list(TX.glob(f"*/subagents/{stem}*.jsonl")) + list(TX.glob(f"{stem}*.jsonl"))))
    last = {}
    for line in open(fp, errors="replace"):
        try: d = json.loads(line)
        except Exception: continue
        t = d.get("timestamp") or ""
        if t >= ts: break
        c = (d.get("message") or {}).get("content")
        if not isinstance(c, list): continue
        for x in c:
            if isinstance(x, dict) and x.get("type") == "tool_use" and x.get("name") in ("Edit", "MultiEdit", "Write"):
                p = PFX.sub("", (x.get("input") or {}).get("file_path", ""))
                if p and not p.startswith("/"): last[p] = t
    touched = [p for p, _ in sorted(last.items(), key=lambda kv: (kv[1], kv[0]), reverse=True)]
    rid = "lint-" + Path(path).stem[:28] + "-" + re.sub(r"[^\w-]", "", broken.split("#")[-1])[:20]
    out.append("\t".join([rid, stem, ts, code, path, broken, fixed, ",".join(touched)]))
print("\n".join(out))
