"""Load a fresh catalog from a checkpoint encoding and report wall, CPU and peak RSS (item 2).

  import   `IMPORT DATABASE <export dir>` into a new DuckDB file (schema.sql + load.sql)
  copy     the `rewrite` checkpoint file copied byte for byte (`/bin/cp`, no clone)
  seqcheck on a private COPY of a loaded file: nextval of every sequence against max(id)

perf-checkpoint (L455), 2026-12-02. Usage: load.py <mode> <checkpoint> <new catalog file>
"""
import json
import os
import resource
import subprocess
import sys
import time
from pathlib import Path

mode, ck, dst = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
assert "/private/tmp/" in str(dst.resolve())
t0 = time.time(); c0 = time.process_time()
res = {}
if mode == "import":
    import duckdb
    con = duckdb.connect(str(dst))
    con.execute("SET threads=8")
    con.execute(f"IMPORT DATABASE '{ck}'")
    con.execute("CHECKPOINT")
    con.close()
elif mode == "copy":
    subprocess.run(["/bin/cp", str(ck), str(dst)], check=True)
elif mode == "seqcheck":
    import duckdb
    subprocess.run(["/bin/cp", "-c", str(ck), str(dst)], check=True)
    con = duckdb.connect(str(dst))
    for tbl, seq in (("entities", "seq_entities_id"), ("linkage_types", "seq_linkage_types_id"),
                     ("partitions", "seq_partitions_id")):
        mx = con.execute(f"SELECT max(id) FROM {tbl}").fetchone()[0]
        nv = con.execute(f"SELECT nextval('{seq}')").fetchone()[0]
        res[seq] = {"max_id": mx, "nextval": nv, "collides": nv <= mx}
    con.close()
wall = time.time() - t0
print(json.dumps({"mode": mode, "wall_s": round(wall, 2), "cpu_s": round(time.process_time() - c0, 2),
                  "peak_rss_mib": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1048576),
                  "bytes": dst.stat().st_size, **res}))
