import sys, time, os, resource
sys.path.insert(0, "/Volumes/littlebig/refmatrix-perf-consolidate/src")
from pathlib import Path
from refmatrix.store import Store
root = Path(sys.argv[1])
t0 = time.time()
st = Store(root, partition="refmatrix")
print("open", round(time.time()-t0, 1), "s", flush=True)
t1 = time.time(); c0 = time.process_time()
counts = st.dump_catalog_to_log()
print("dump wall", round(time.time()-t1, 1), "s cpu", round(time.process_time()-c0, 1), "s counts", counts)
print("facts.log bytes", os.path.getsize(st.log_path), "peak RSS MiB", resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1048576)
