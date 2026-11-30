"""fix-handoff-check (bug-410, bug-412): replay `handoff-ac`, and `fixed-is-reachable` with the
old and the new registry reader, over every trunk commit since 2026-09-01 that changes
workflow/bug_registry.md or workflow/bullshit/OPEN.md (a commit that changes neither changes no
row, so both checks pass it by construction). Same method as replay.py: each commit judged by
checks.head_context, builtins in-process. The old reader is the base commit's checks.py, loaded
from git. Usage: python handoff.py <repo> <tip> <base-for-old-checks>."""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

repo, tip, base = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
sys.path.insert(0, str(repo / "src"))
from refmatrix import checks  # noqa: E402

old_src = subprocess.run(["git", "-C", str(repo), "show", f"{base}:src/refmatrix/checks.py"],
                         capture_output=True, text=True, check=True).stdout
fd, p = tempfile.mkstemp(suffix=".py")
os.write(fd, old_src.encode())
os.close(fd)
spec = importlib.util.spec_from_file_location("checks_old", p)
old = importlib.util.module_from_spec(spec)
sys.modules["checks_old"] = old
spec.loader.exec_module(old)

shas = subprocess.run(["git", "-C", str(repo), "rev-list", "--since=2026-09-01", tip, "--",
                       checks.REGISTRY_REL, checks.OPEN_REL],
                      capture_output=True, text=True, check=True).stdout.split()
out = {"scanned": len(shas), "handoff-ac": [], "fixed-new": [], "fixed-old": []}
for sha in shas:
    ctx = checks.head_context(repo, sha)
    saved = {k: os.environ.get(k) for k in ctx.env()}
    os.environ.update(ctx.env())
    try:
        for key, mod, name in (("handoff-ac", checks, "handoff-ac"),
                               ("fixed-new", checks, "fixed-is-reachable"),
                               ("fixed-old", old, "fixed-is-reachable")):
            probs = mod.run_builtin(name, repo)
            if probs:
                out[key].append({"sha": sha[:8], "event": ctx.event, "problems": probs})
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        ctx.close()
print(json.dumps({"scanned": out["scanned"],
                  **{k: len(v) for k, v in out.items() if k != "scanned"}}))
for k in ("handoff-ac", "fixed-new", "fixed-old"):
    kinds = Counter()
    for f in out[k]:
        for pr in f["problems"]:
            kinds[pr.split(" ", 1)[1][:60] if k == "handoff-ac" else pr.split(",")[0][-40:]] += 1
    print(k, len(out[k]), "commits;", sum(len(f["problems"]) for f in out[k]), "problems")
json.dump(out, open(os.environ.get("REPLAY_OUT", "/dev/stdout"), "w"), indent=1)
