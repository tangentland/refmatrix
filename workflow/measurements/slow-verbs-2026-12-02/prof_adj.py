import sys, time
sys.path.insert(0, "/Volumes/littlebig/refmatrix-perf-slowverbs/src")
from pathlib import Path
from refmatrix.store import Store
from refmatrix import pagerank
from refmatrix.context import build_context
ROOT = Path("/private/tmp/claude-501/prof/.refmatrix")
s = Store(ROOT, partition="refmatrix", read_only=True); s._connect()
print("log_path", getattr(s,"log_path",None), "size", pagerank._adj_log_size(s))
for label in ("disk-tier-hit-1","in-process-hit"):
    t0=time.perf_counter(); adj = pagerank.cached_adjacency(s); print(label, round(time.perf_counter()-t0,3), "nodes", len(adj._index))
# a fresh Store per call (what _read_with_fallback(private=True) does) with the disk tier valid
for i in range(3):
    s2 = Store(ROOT, partition="refmatrix", read_only=True); s2._connect()
    t0=time.perf_counter(); b = build_context(s2, ["build_context","_store","ingest_path"][i], degree=1, reranker=None); dt=time.perf_counter()-t0
    print("fresh Store, disk tier valid: build_context", round(dt,2))
# force the rebuild (what a facts.log write does): drop the disk tier by changing the key
os_meta = ROOT/"adjacency.cache.json"
import json; m=json.loads(os_meta.read_text()); m["key"][-1]+=1; os_meta.write_text(json.dumps(m))
s3 = Store(ROOT, partition="refmatrix", read_only=True); s3._connect()
t0=time.perf_counter(); b = build_context(s3, "build_context", degree=1, reranker=None); print("fresh Store, disk tier STALE (rebuild):", round(time.perf_counter()-t0,2))
t0=time.perf_counter(); b = build_context(s3, "_store", degree=1, reranker=None); print("same Store, in-process cache:", round(time.perf_counter()-t0,2))
