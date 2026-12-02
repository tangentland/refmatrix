"""Background poller: every ~12 s one context, one query, one daemon memory_recall op against the
live daemon (read ops, DEPLOYED client), tagged with the in-memory mirror's refresh_count before/after.
Deadline-bounded (argv[2] seconds)."""
import json, os, sys, time, hashlib
from pathlib import Path
from refmatrix import daemon as dm
from refmatrix.verbs import payload_context, payload_query, payload_memory_recall
ROOT = Path("/Users/tholley/claude_tools/refmatrix/.refmatrix")
out = open(sys.argv[1], "a"); deadline = time.time() + float(sys.argv[2])
def mirror():
    r = dm.call(ROOT, "mem_mirror_status", {}, timeout=5, retries=0)["result"]
    return r.get("refresh_count"), r.get("last_refresh_ts")
def one(verb, op, payload, label):
    t0 = time.perf_counter(); err = None; warns = []
    try:
        r = dm.call(ROOT, op, payload, timeout=60, retries=0)
        if not r.get("ok"): err = str(r.get("error"))[:80]
        else:
            res = r["result"]
            warns = list(res.get("warnings") or []) if isinstance(res, dict) else []
            if verb == "context" and isinstance(res.get("body"), str):
                try: warns += json.loads(res["body"]).get("warnings") or []
                except Exception: pass
    except Exception as e: err = repr(e)[:80]
    return time.perf_counter() - t0, err, [w[:50] for w in warns]
i = 0
CTX = ["build_context","ingest_path","_store","daemon_status","memory_recall","scan_prompt","store_lock","ingest_gmd"]
DSL = ["mentions:parser AND defines:parser","defines:build_context","mentions:daemon","calls:_store","mentions:rerank"]
REC = [l.strip() for l in open(os.environ["RMX_PROBE_PHRASES"]) if l.strip()]   # one phrase per line; not stored in the repo
while time.time() < deadline:
    c0, t0m = mirror()
    for verb, op, pl, lab in (("context","context",payload_context(CTX[i%len(CTX)], degree=1),"c"),
                              ("query","query",payload_query(DSL[i%len(DSL)]),"q"),
                              ("recall","memory_recall",payload_memory_recall(REC[i%len(REC)], k=5, kinds=["memory"], fuse=False, rerank=None),"r")):
        ca, _ = mirror()
        dt, err, w = one(verb, op, pl, lab)
        cb, tb = mirror()
        out.write(json.dumps({"ts": time.strftime("%H:%M:%S"), "verb": verb, "s": round(dt,3), "err": err, "warn": w,
                              "refresh_before": ca, "refresh_after": cb, "since_refresh_s": round(time.time()-tb,1) if tb else None,
                              "load": round(os.getloadavg()[0],1)}) + "\n"); out.flush()
    i += 1; time.sleep(12)
