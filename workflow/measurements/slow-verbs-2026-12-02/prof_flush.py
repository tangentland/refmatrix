import sys, time, cProfile, pstats, io, os
sys.path.insert(0, "/Volumes/littlebig/refmatrix-perf-slowverbs/src")
os.environ["HOME"]="/private/tmp/claude-501/prof2/home"; os.makedirs(os.environ["HOME"], exist_ok=True)
from pathlib import Path
from refmatrix.store import Store
from refmatrix.sync import sync_files
root=Path("/private/tmp/claude-501/prof2/.refmatrix"); proj=root.parent
t0=time.perf_counter(); s=Store(root, partition="refmatrix"); s._connect(); print("open writer", round(time.perf_counter()-t0,2), s.db_path)
files=[str(proj/"doc-a.md"), str(proj/"doc-b.md")]
pr=cProfile.Profile(); t0=time.perf_counter(); pr.enable()
rep=sync_files(s, files, project_root=proj, semantic=False)
pr.disable(); dt=time.perf_counter()-t0
print("sync_files (2 new GMD docs, semantic=False):", round(dt,2), "s", {k:rep[k] for k in ("added","updated","purged") if k in rep})
st=io.StringIO(); pstats.Stats(pr, stream=st).sort_stats("cumulative").print_stats(24); print(st.getvalue()[:6000])
t0=time.perf_counter(); s.close(); print("close", round(time.perf_counter()-t0,2))
