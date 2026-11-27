import json, os, subprocess, sys
sys.path.insert(0, "/Volumes/littlebig/refmatrix-green-i1e/src")
from refmatrix import checks
from pathlib import Path
SP = sys.argv[1]; RP = Path(SP + "/rp")
d = json.load(open(SP + "/replay.json"))
out = {"pop-in-commit": [], "never-red": []}
for c in d["commits"]:
    ctx = checks.head_context(RP, c["sha"])
    try:
        for cid, on in (("pop-in-commit", "commit"), ("never-red", "merge")):
            if on not in checks.RUNS[ctx.event]:
                continue
            os.environ.update(ctx.env())
            probs = checks.run_builtin(cid, RP)
            if probs:
                out[cid].append((c["sha"][:8], ctx.event, "fail", "\n".join(probs)))
    finally:
        ctx.close()
json.dump(out, open(SP + "/rerun_b.json", "w"), indent=1)
print({k: len(v) for k, v in out.items()})
