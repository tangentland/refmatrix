import sys, time, cProfile, pstats, io, os
sys.path.insert(0, "/Volumes/littlebig/refmatrix-perf-slowverbs/src")
from pathlib import Path
t0=time.perf_counter()
from refmatrix.store import Store
from refmatrix.context import build_context
print("import", round(time.perf_counter()-t0,2))
ROOT = Path("/private/tmp/claude-501/prof/.refmatrix")
t0=time.perf_counter(); s = Store(ROOT, partition="refmatrix", read_only=True); s._connect(); print("open store", round(time.perf_counter()-t0,2), s.db_path)
refs = ["build_context","ingest_path","_store","daemon_status","memory_recall"]
mode = sys.argv[1] if len(sys.argv)>1 else "cold"
for i, ref in enumerate(refs):
    pr = cProfile.Profile() if (i==0 and mode=="prof") else None
    t0=time.perf_counter()
    if pr: pr.enable()
    b = build_context(s, ref, degree=1, grep_backstop=True, reranker=None)
    if pr: pr.disable()
    dt=time.perf_counter()-t0
    print(f"call {i} ref#{i} {dt:.2f}s neighbors={b.total_entities() if b.anchor else 0} warnings={b.warnings}")
    if pr:
        st=io.StringIO(); pstats.Stats(pr, stream=st).sort_stats("cumulative").print_stats(28); print(st.getvalue()[:6500])
