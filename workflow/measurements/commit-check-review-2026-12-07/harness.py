"""perf-cc harness: time the commit check's legs on one commit of a throwaway repo, through the
dev tree's checks module (the PostToolUse leg's path: head_context, the on_trunk demotion,
run_checks). Git calls are counted with GIT_TRACE2_EVENT (one file per git process), so no shim
sits on the timed path. Read-only on every store: no daemon, no store; cli.log goes to RMX_HOME."""
import json, os, shutil, statistics, subprocess, sys, time
from pathlib import Path
from refmatrix import checks

repo = Path(sys.argv[1]); rev = sys.argv[2]; out = Path(sys.argv[3]); reps = int(sys.argv[4])
out.mkdir(parents=True, exist_ok=True)

def trace_dir(name):
    d = out / "trace" / name
    shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True)
    return d

def git_procs(d):
    """[(argv, seconds)] of the top-level git processes traced into d."""
    procs = {}
    for f in d.iterdir():
        for ln in f.read_text().splitlines():
            ev = json.loads(ln)
            sid = ev.get("sid", "")
            if ev.get("event") == "start":
                procs.setdefault(sid, {})["argv"] = ev["argv"][1:]
            elif ev.get("event") == "exit":
                procs.setdefault(sid, {})["t"] = ev.get("t_abs", 0.0)
            elif ev.get("event") == "atexit":
                procs.setdefault(sid, {}).setdefault("t", ev.get("t_abs", 0.0))
    top = [(p.get("argv", []), p.get("t", 0.0)) for s, p in procs.items()]
    return top

def with_trace(name):
    d = trace_dir(name)
    os.environ["GIT_TRACE2_EVENT"] = str(d)
    return d

def no_trace():
    os.environ.pop("GIT_TRACE2_EVENT", None)

def context():
    t = time.monotonic()
    ctx = checks.head_context(repo, rev)
    demoted = False
    if ctx.event == "merge" and not checks.on_trunk(repo):
        ctx.event = "commit"; demoted = True
    return ctx, demoted, time.monotonic() - t

res = {"repo": str(repo), "rev": rev}
# ---- context (instrumented once, timed reps)
d = with_trace("context"); ctx, demoted, _ = context(); ctx.close()
res["context_git"] = [(" ".join(a[:4]), round(t, 4)) for a, t in git_procs(d)]
no_trace()
ts = []
for _ in range(reps):
    ctx, demoted, t = context(); ctx.close(); ts.append(t)
res["context_s"] = round(statistics.median(ts), 3)
ctx, demoted, _ = context()
res.update(event=ctx.event, demoted=demoted, files=len(ctx.files), range=ctx.range)
entries = checks.load_checks(repo)
wanted = [e for e in entries if e.get("on") in checks.RUNS[ctx.event]]
env = dict(os.environ, **ctx.env())

# ---- each check alone, sequential (its own wall time), then git counts
per = {}
for e in wanted:
    ts = []
    for _ in range(reps):
        t = time.monotonic()
        p = subprocess.run(["/bin/sh", "-c", e["run"]], cwd=str(repo), env=env,
                           stdin=subprocess.DEVNULL, capture_output=True, text=True)
        ts.append(time.monotonic() - t)
    d = trace_dir("chk-" + e["id"])
    p2 = subprocess.run(["/bin/sh", "-c", e["run"]], cwd=str(repo),
                        env=dict(env, GIT_TRACE2_EVENT=str(d)), stdin=subprocess.DEVNULL,
                        capture_output=True, text=True)
    g = git_procs(d)
    per[e["id"]] = {"on": e["on"], "median_s": round(statistics.median(ts), 3),
                    "min_s": round(min(ts), 3), "rc": p.returncode,
                    "out": (p.stdout + p.stderr).strip().splitlines()[-6:],
                    "git_calls": len(g), "git_s": round(sum(t for _, t in g), 3),
                    "git": sorted({" ".join(a[:3]) for a, _ in g})}
res["checks"] = per

# ---- all side by side (the runner), timed reps
ts = []; outcomes = None
for _ in range(reps):
    t = time.monotonic()
    rep = checks.run_checks(entries, ctx)
    ts.append(time.monotonic() - t)
    outcomes = {r.id: (r.outcome, round(r.seconds, 3)) for r in rep.results}
res["parallel_s"] = round(statistics.median(ts), 3)
res["parallel_all_s"] = [round(x, 3) for x in ts]
res["parallel_outcomes"] = outcomes
ctx.close()
(out / "result.json").write_text(json.dumps(res, indent=1))
print(json.dumps(res, indent=1))
