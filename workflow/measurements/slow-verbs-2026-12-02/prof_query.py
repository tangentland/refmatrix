import sys, time
sys.path.insert(0, "/Volumes/littlebig/refmatrix-perf-slowverbs/src")
from pathlib import Path
from refmatrix.store import Store
from refmatrix.query import QueryEngine
ROOT = Path("/private/tmp/claude-501/prof/.refmatrix")
s = Store(ROOT, partition="refmatrix", read_only=True); s._connect()
qe = QueryEngine(s)
EXPRS = ["mentions:parser AND defines:parser", "defines:build_context", "mentions:daemon", "calls:_store",
         "mentions:daemon OR mentions:store OR mentions:memory OR mentions:ingest OR mentions:rerank OR mentions:context",
         "NOT mentions:daemon", "mentions:the", "mentions:daemon AND NOT mentions:test", "mentions:memory AND mentions:store AND mentions:daemon AND mentions:ingest"]
for e in EXPRS:
    xs=[]; n=None
    for _ in range(3):
        t0=time.perf_counter()
        try: r=qe.run(e); n=len(r) if hasattr(r,"__len__") else r
        except Exception as ex: n="ERR "+type(ex).__name__
        xs.append(round(time.perf_counter()-t0,3))
    print(f"{e[:60]:62s} card={n} times={xs}")
