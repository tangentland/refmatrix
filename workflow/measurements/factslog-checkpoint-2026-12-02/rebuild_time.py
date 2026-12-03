"""Time today's `rmx rebuild --from-log` primitive (`Store.rebuild_index_from_log`) on a
COPY of a facts.log in a scratch root: the baseline the checkpoint's load is measured against
(item 2). Production function, fresh process, no daemon, no contention.

perf-checkpoint (L455), 2026-12-02. Usage: rebuild_time.py <clone src> <scratch root>
<scratch root> holds only `facts.log` (a CoW copy); the rebuilt `catalog.duckdb` lands beside it.
"""
import json
import os
import resource
import sys
import time

sys.path.insert(0, sys.argv[1])
from pathlib import Path

from refmatrix.store import Store

root = Path(sys.argv[2])
assert "/private/tmp/" in str(root.resolve()), "scratch roots only"
t0 = time.time(); c0 = time.process_time()
st = Store(root, partition="refmatrix")
res = st.rebuild_index_from_log()
st.close()
out = {"wall_s": round(time.time() - t0, 1), "cpu_s": round(time.process_time() - c0, 1),
       "peak_rss_mib": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1048576),
       "log_bytes": os.path.getsize(root / "facts.log"),
       "catalog_bytes": os.path.getsize(root / "catalog.duckdb"), "result": res}
print(json.dumps(out, indent=1))
