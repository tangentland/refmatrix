"""Build prompts.json for replay.py: {name: [{ts, type, prompt, desc}]} from Agent/Task tool_use
calls in the transcripts (read-only). Keyed by input.name; an unnamed call is keyed by its
description. Prints counts only."""
import json, sys
from pathlib import Path
tx = Path(sys.argv[1]); out = Path(sys.argv[2])
files = sorted(tx.glob("*.jsonl")) + sorted(tx.glob("*/subagents/*.jsonl"))
P = {}
n = 0
for f in files:
    for line in open(f, errors="replace"):
        if '"tool_use"' not in line:
            continue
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
                if not inp.get("prompt"):
                    continue
                keys = []
                if inp.get("name"):
                    keys.append(inp["name"])
                elif inp.get("description"):
                    keys.append(inp["description"])
                for k in keys:
                    P.setdefault(k, []).append({"ts": d.get("timestamp"), "type": inp.get("subagent_type"),
                                                "prompt": inp["prompt"], "file": f.name})
                    n += 1
json.dump(P, open(out, "w"))
print(len(files), "files;", n, "calls;", len(P), "keys", file=sys.stderr)
