"""Re-run the two working-tree checks (gmd-lint, question-cell) for EVERY commit the replay
triggered them on, one worktree per worker (a pool, so no two workers share a checkout; the
first replay's `idx % 4` let two share one), with .venv-eval linked into each worktree (old
wrappers require it at the checkout root). Classify each commit."""
import collections, json, os, queue, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
SP = sys.argv[1]
CL = "/Volumes/littlebig/refmatrix-green-i1e"
VENV = "/Users/tholley/claude_tools/refmatrix/.venv-eval"
d = json.load(open(f"{SP}/replay.json"))
items = []
for c in d["commits"]:
    for cid, res, det, secs, ran in c["rows"]:
        if cid in ("gmd-lint", "question-cell") and ran:
            items.append((c["sha"], c["event"], cid))
POOL = queue.Queue()
for i in range(4):
    w = f"{SP}/wt{i}"
    if not os.path.lexists(f"{w}/.venv-eval"):
        os.symlink(VENV, f"{w}/.venv-eval")
    POOL.put(w)
MEM = re.compile(r"\[dangling-doc\] \[\[(feedback_|project_|reference_|user_|impression|savestate|guardrail)")
def one(item):
    w = POOL.get()
    try:
        sha, ev, cid = item
        subprocess.run(["git", "-C", w, "checkout", "-q", "--detach", "-f", sha], check=True,
                       capture_output=True)
        ctx_env = {}
        files = subprocess.run(["git", "-C", w, "diff-tree", "-r", "--no-commit-id",
                                "--name-only", "--root", "-m", "--first-parent", sha],
                               capture_output=True, text=True).stdout
        env = dict(os.environ, RMX_DEV_PYTHON=f"{VENV}/bin/python",
                   RMX_CHECK_FILES=files, RMX_CHECK_COMMIT=sha, RMX_CHECK_ON=ev)
        if cid == "gmd-lint" and not os.path.exists(f"{w}/scripts/lint-gmd.sh"):
            return sha, ev, cid, "no-wrapper", []
        r = subprocess.run(["/bin/sh", "-c", f"{CL}/scripts/checks/{cid}.sh"], cwd=w, env=env,
                           capture_output=True, text=True, timeout=240)
        out = r.stdout + r.stderr
        if r.returncode == 0:
            return sha, ev, cid, "pass", []
        if cid == "question-cell":
            return sha, ev, cid, f"exit {r.returncode}", out.strip().splitlines()[-4:]
        errs = [ln for ln in out.splitlines() if ": error:" in ln]
        other = [e for e in errs if not MEM.search(e)]
        if errs and not other:
            return sha, ev, cid, "memory-ids-only", errs[:2]
        if not errs:
            return sha, ev, cid, f"exit {r.returncode} no error lines", out.strip().splitlines()[-3:]
        return sha, ev, cid, "lint-errors", other[:6]
    finally:
        POOL.put(w)
with ThreadPoolExecutor(4) as ex:
    res = list(ex.map(one, items))
json.dump(res, open(f"{SP}/relint2.json", "w"), indent=1)
print(collections.Counter((r[2], r[3]) for r in res))
