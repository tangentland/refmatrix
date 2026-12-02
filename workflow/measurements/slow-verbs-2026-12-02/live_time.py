"""Time the daemon ops behind rmx_context / rmx_query / rmx_memory_recall's daemon leg, through
the DEPLOYED code's socket client, read ops only. Output: JSONL, no query text (a short hash)."""
import json, os, sys, time, hashlib, statistics
from pathlib import Path
from refmatrix import daemon as dm
from refmatrix.verbs import payload_context, payload_query, payload_memory_recall
ROOT = Path("/Users/tholley/claude_tools/refmatrix/.refmatrix")
out = open(sys.argv[1], "a")
def h(s): return hashlib.sha256(s.encode()).hexdigest()[:8]
def run(verb, op, payload, label, timeout=60.0):
    t0 = time.perf_counter()
    err = None; warns = None; extra = {}
    try:
        r = dm.call(ROOT, op, payload, timeout=timeout, retries=0)
        if not r.get("ok"): err = str(r.get("error"))[:80]
        else:
            res = r["result"]; warns = res.get("warnings") if isinstance(res, dict) else None
            if verb == "context" and isinstance(res, dict) and isinstance(res.get("body"), str):
                try:
                    b = json.loads(res["body"]); warns = (warns or []) + (b.get("warnings") or []); extra["neighbors"] = b.get("total_neighbors")
                except Exception: pass
            if verb == "recall": extra["hits"] = len(res.get("hits", []))
    except Exception as e:
        err = repr(e)[:80]
    dt = time.perf_counter() - t0
    row = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "verb": verb, "op": op, "id": h(label), "s": round(dt,3),
           "err": err, "warn": [w[:60] for w in (warns or [])], "load": os.getloadavg()[0], **extra}
    out.write(json.dumps(row)+"\n"); out.flush()
    return dt
which = sys.argv[2]; reps = int(sys.argv[3])
CTX = ["build_context","ingest_path","_store","daemon_status","memory_recall","scan_prompt","store_lock","ingest_gmd"]
DSL = ["mentions:parser AND defines:parser","defines:build_context","mentions:daemon","calls:_store","mentions:ingest AND mentions:memory","mentions:rerank"]
REC = [l.strip() for l in open(os.environ["RMX_PROBE_PHRASES"]) if l.strip()]   # one phrase per line; not stored in the repo
for rep in range(reps):
    if which in ("ping","all"):
        t0=time.perf_counter(); dm.ping(ROOT); out.write(json.dumps({"verb":"ping","s":round(time.perf_counter()-t0,4),"load":os.getloadavg()[0]})+"\n")
        run("mirror","mem_mirror_status",{}, "m")
    if which in ("context","all"):
        for r in CTX: run("context","context", payload_context(r, degree=1), r)
    if which in ("query","all"):
        for q in DSL: run("query","query", payload_query(q), q)
    if which in ("recall","all"):
        for q in REC: run("recall","memory_recall", payload_memory_recall(q, k=5, kinds=["memory"], fuse=False, rerank=None), q, timeout=60.0)
    time.sleep(2)
