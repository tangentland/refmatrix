import os, sys, time, json, shutil, tempfile
base = tempfile.mkdtemp(prefix="ig-", dir="/private/tmp/claude-501")
home = os.path.join(base, "home"); os.makedirs(home)
os.environ["HOME"] = home                       # no hub, no live socket reachable
for k in list(os.environ):
    if k.startswith("RMX_") or k == "REFMATRIX_ROOT": del os.environ[k]
sys.path.insert(0, "/Volumes/littlebig/refmatrix-perf-slowverbs/src")
os.environ["PYTHONPATH"] = "/Volumes/littlebig/refmatrix-perf-slowverbs/src"
proj = os.path.join(base, "proj"); os.makedirs(proj)
src = "/Volumes/littlebig/refmatrix-perf-slowverbs/src/refmatrix"
os.makedirs(os.path.join(proj, "pkg")); n = 0
for f in sorted(os.listdir(src)):
    if f.endswith(".py") and n < 4: shutil.copy(os.path.join(src, f), os.path.join(proj, "pkg", f)); n += 1
for f in sorted(os.listdir("/Volumes/littlebig/refmatrix-perf-slowverbs/docs"))[:2]:
    p = os.path.join("/Volumes/littlebig/refmatrix-perf-slowverbs/docs", f)
    if f.endswith(".md"): shutil.copy(p, os.path.join(proj, f))
root = os.path.join(proj, ".refmatrix")
from pathlib import Path
from refmatrix import daemon as dm
print("socket path len", len(str(Path(root)/"rmxd.sock")))
t0 = time.perf_counter(); pid = dm.spawn_daemon(Path(root), partition="proj", wait_for_ready=60); print("daemon up", round(time.perf_counter()-t0,2), "pid", pid)
try:
    def call(op, args, timeout=60):
        t = time.perf_counter(); r = dm.call(Path(root), op, args, timeout=timeout, retries=0); return time.perf_counter()-t, r
    for i in range(3):
        dt, r = call("ping", {}); 
    res = {}
    dt, r = call("ingest_path_start", {"path": proj, "source": "auto", "semantic": False, "partition": "proj"})
    print('ingest_path_start enqueue', round(dt,4), r.get('ok'), flush=True); res["ingest_path_start_enqueue_s"] = round(dt, 4); job = r["result"]["job_id"] if r.get("ok") else None; res["ok1"] = r.get("ok")
    dt, r2 = call("ingest_path_start", {"path": proj, "source": "auto", "semantic": False, "partition": "proj"})
    print('second start', round(dt,4), r2.get('ok'), flush=True); res["second_start_while_running_s"] = round(dt, 4); res["second_ok"] = r2.get("ok"); res["second_err"] = str(r2.get("error"))[:50]
    dt, r3 = call("embed_start", {"partition": "proj"}); print('embed_start', round(dt,4), r3.get('ok'), flush=True); res["embed_start_while_running_s"] = round(dt, 4); res["embed_ok"] = r3.get("ok")
    t0 = time.perf_counter(); status = None
    while time.perf_counter() - t0 < 90:
        dt, st = call("ingest_gmd_status", {"job_id": job}); status = (st["result"].get("job") or {}).get("status") if st.get("ok") else None
        if status in ("done", "error"): break
        time.sleep(0.5)
    res["job_total_s"] = round(time.perf_counter() - t0, 2); res["job_status"] = status; res["files"] = n
    dt, st = call("ingest_gmd_status", {"job_id": job}); res["status_poll_s"] = round(dt, 4)
    dt, r4 = call("ingest_path_start", {"path": proj, "source": "auto", "semantic": False, "partition": "proj"})
    res["start_after_done_s"] = round(dt, 4); res["ok4"] = r4.get("ok")
    print(json.dumps(res, indent=1))
finally:
    try: print(open(os.path.join(root,'rmxd.log')).read()[-1800:])
    except Exception as e: print('nolog',e)
    try: print(open(os.path.join(root,'daemon.stderr.log')).read()[-1800:])
    except Exception as e: print('nostderr',e)
    try: dm.stop_daemon(Path(root))
    except Exception as e: print("stop:", e)
    shutil.rmtree(base, ignore_errors=True)
