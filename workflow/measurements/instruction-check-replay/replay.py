"""AC-9 replay driver (task-I1.e D6): every first-parent commit of master in the last 90 days,
judged by checks.head_context(rev=C); builtins called in-process (checks.run_builtin) with the
RMX_CHECK_* variables the runner would set; the local scripts run from scripts/checks/ of the
GREEN branch, gmd-lint and question-cell in a worktree checked out at C (each commit's own
scripts/lint-gmd.sh and bsd-tally.py)."""
import json, os, subprocess, sys, threading, time
LOCK = threading.Lock()
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
CL = Path("/Volumes/littlebig/refmatrix-green-i1e")
sys.path.insert(0, str(CL / "src"))
from refmatrix import checks
RP = Path(sys.argv[1]); OUT = Path(sys.argv[2]); NWT = int(sys.argv[3])
ON = {"gmd-lint": "commit", "pop-in-commit": "commit", "registry-row": "commit",
      "fixed-is-reachable": "commit", "no-local-mcp": "commit", "impressions-cap": "commit",
      "question-cell": "commit", "open-findings": "release", "self-audit-section": "merge",
      "seen-failing": "merge", "never-red": "merge"}
SCRIPTS = {"gmd-lint", "no-local-mcp", "impressions-cap", "question-cell"}
TREE = {"gmd-lint", "question-cell"}
shas = subprocess.run(["git", "-C", str(RP), "log", "--first-parent", "--since=90.days",
                       "--reverse", "--format=%H", "master"], capture_output=True, text=True,
                      check=True).stdout.split()
wts = []
for i in range(NWT):
    w = RP.parent / f"wt{i}"
    if not w.exists():
        subprocess.run(["git", "-C", str(RP), "worktree", "add", "-q", "--detach", str(w),
                        "master"], check=True)
    wts.append(w)
env0 = dict(os.environ, RMX_DEV_PYTHON="/Users/tholley/claude_tools/refmatrix/.venv-eval/bin/python")

def judge(idx_sha):
    idx, sha = idx_sha
    wt = wts[idx % NWT]
    ctx = checks.head_context(RP, sha)
    rows = []
    try:
        need_tree = False
        for cid, on in ON.items():
            if on not in checks.RUNS[ctx.event]:
                continue
            t0 = time.monotonic()
            env = dict(env0, **ctx.env())
            if cid in SCRIPTS:
                cwd = RP
                if cid in TREE:
                    files = ctx.files
                    trig = (cid == "gmd-lint" and any(
                        f == "CLAUDE.md" or f == ".claude/PROJECT_PROFILE.md" or
                        (f.split("/")[0] in ("docs", "workflow", "eval") and f.endswith(".md"))
                        for f in files)) or (cid == "question-cell" and any(
                        f in ("workflow/bullshit/OPEN.md", "workflow/bullshit/CLOSED.md")
                        for f in files))
                    if not trig:
                        rows.append((cid, "pass", "", 0.0, False)); continue
                    if not need_tree:
                        subprocess.run(["git", "-C", str(wt), "checkout", "-q", "--detach", "-f",
                                        sha], check=True, capture_output=True)
                        need_tree = True
                    cwd = wt
                r = subprocess.run(["/bin/sh", "-c", str(CL / "scripts" / "checks" / f"{cid}.sh")],
                                   cwd=str(cwd), env=env, capture_output=True, text=True,
                                   timeout=120)
                ok = r.returncode == 0
                detail = "\n".join((r.stdout + r.stderr).strip().splitlines()[-6:])
                rows.append((cid, "pass" if ok else f"exit {r.returncode}", detail,
                             time.monotonic() - t0, True))
            else:
                with LOCK:
                    saved = {k: os.environ.get(k) for k in ctx.env()}
                    os.environ.update(ctx.env())
                    try:
                        probs = checks.run_builtin(cid, RP)
                    except checks.CheckError as e:
                        probs = [f"ERROR {e}"]
                    finally:
                        for k, v in saved.items():
                            if v is None: os.environ.pop(k, None)
                            else: os.environ[k] = v
                rows.append((cid, "pass" if not probs else "fail", "\n".join(probs),
                             time.monotonic() - t0, True))
    finally:
        ctx.close()
    return sha, ctx.event, rows

# builtins mutate os.environ: run builtins serially; scripts in threads is fine but keep simple:
res = []
by_wt = {}
t0 = time.time()
with ThreadPoolExecutor(max_workers=NWT) as ex:
    # builtins read os.environ -> guard with a lock by running builtin part serially is complex;
    # instead run each commit wholly in one worker but builtins under a global lock.
    for out in ex.map(judge, list(enumerate(shas))):
        res.append(out)
OUT.write_text(json.dumps({"scanned": len(shas), "seconds": time.time() - t0,
                           "commits": [{"sha": s, "event": e, "rows": r} for s, e, r in res]}))
print("done", len(shas), time.time() - t0)
