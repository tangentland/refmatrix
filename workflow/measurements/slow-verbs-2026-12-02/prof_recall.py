import sys, time, os, cProfile, pstats, io
sys.path.insert(0, "/Volumes/littlebig/refmatrix-perf-slowverbs/src")
from pathlib import Path
import duckdb
ROOT = Path("/private/tmp/claude-501/prof/.refmatrix")
con = duckdb.connect(str(ROOT/"catalog.read.duckdb"), read_only=True)
parts = [r[0] for r in con.execute("select name from partitions").fetchall()]; con.close()
print("partitions", [p for p in parts if "memory" in p])
part = "refmatrix"
from refmatrix import recall as R
Q = [l.strip() for l in open(os.environ["RMX_PROBE_PHRASES"]) if l.strip()]   # one phrase per line; not stored in the repo
mode = sys.argv[1]
for i,q in enumerate(Q):
    ws=[]; t0=time.perf_counter()
    pr = cProfile.Profile() if (mode=="prof" and i==1) else None
    if pr: pr.enable()
    r = R.replica_memory_recall(ROOT, partition=part, query=q, k=5, kinds=["memory"], fuse=False, rerank=None, warnings=ws, embedder_policy="hub_only")
    if pr: pr.disable()
    dt=time.perf_counter()-t0
    print(f"call {i}: {dt:.2f}s hits={len(r['hits']) if r else None} warn={[w[:70] for w in ws]}")
    if pr:
        st=io.StringIO(); pstats.Stats(pr, stream=st).sort_stats("cumulative").print_stats(22); print(st.getvalue()[:5000])
