"""Build one checkpoint encoding from a catalog COPY and report size, wall, CPU and peak RSS
(item 1). One encoding per process, so ru_maxrss is that encoding's own peak.

Modes (the snapshot is always opened READ_ONLY, as the rollup would open catalog.read.duckdb):
  parquet   per-table `COPY (SELECT * FROM t) TO t.parquet (FORMAT parquet, COMPRESSION zstd)`
  export    `EXPORT DATABASE dir (FORMAT parquet, COMPRESSION zstd)` (schema.sql + load.sql)
  rewrite   a fresh DuckDB file: `ATTACH snap (READ_ONLY)`, `COPY FROM DATABASE snap TO ck`
  jsonl     today's `Store.dump_catalog_to_log` on a WRITABLE private copy (production code)

perf-checkpoint (L455), 2026-12-02.
Usage: encode.py <mode> <catalog copy> <out dir> [threads] [zstd level] [clone src]
"""
import json
import os
import resource
import sys
import time
from pathlib import Path

mode, src, out = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
threads = int(sys.argv[4]) if len(sys.argv) > 4 else 16
level = int(sys.argv[5]) if len(sys.argv) > 5 else 3
assert "/private/tmp/" in str(out.resolve()) and "/private/tmp/" in str(src.resolve())
out.mkdir(parents=True, exist_ok=True)
t0 = time.time(); c0 = time.process_time()
per_table = {}
if mode in ("parquet", "export", "rewrite"):
    import duckdb
    if mode == "rewrite":
        ck = out / "checkpoint.duckdb"
        con = duckdb.connect(str(ck))
        con.execute(f"SET threads={threads}")
        con.execute(f"ATTACH '{src}' AS snap (READ_ONLY)")
        con.execute("COPY FROM DATABASE snap TO checkpoint")
        con.execute("CHECKPOINT")
        con.close()
    else:
        con = duckdb.connect(str(src), read_only=True)
        con.execute(f"SET threads={threads}")
        if os.environ.get("PC_MEMORY_LIMIT"):
            con.execute(f"SET memory_limit='{os.environ['PC_MEMORY_LIMIT']}'")
        opts = f"FORMAT parquet, COMPRESSION zstd, COMPRESSION_LEVEL {level}"
        if mode == "export":
            con.execute(f"EXPORT DATABASE '{out}' ({opts})")
        else:
            for (name,) in con.execute(
                    "SELECT table_name FROM duckdb_tables() WHERE database_name = "
                    "current_database() ORDER BY 1").fetchall():
                con.execute(f'COPY (SELECT * FROM "{name}") TO \'{out}/{name}.parquet\' ({opts})')
        con.close()
elif mode == "jsonl":
    sys.path.insert(0, sys.argv[6])
    from refmatrix.store import Store
    # `src` here is a scratch ROOT holding a private writable `catalog.duckdb` copy.
    st = Store(src, partition="refmatrix")
    t0 = time.time(); c0 = time.process_time()   # time the dump, not the open/migrate
    counts = st.dump_catalog_to_log()
    st.close()
    os.replace(src / "facts.log", out / "dump.jsonl")
    per_table = {"counts": counts}
wall = time.time() - t0
cpu = time.process_time() - c0
files = [p for p in out.rglob("*") if p.is_file()]
for p in files:
    per_table.setdefault(p.name, p.stat().st_size)
print(json.dumps({"mode": mode, "memory_limit": os.environ.get("PC_MEMORY_LIMIT"), "threads": threads, "level": level, "wall_s": round(wall, 2),
                  "cpu_s": round(cpu, 2),
                  "peak_rss_mib": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1048576),
                  "bytes": sum(p.stat().st_size for p in files), "files": len(files),
                  "per_file": per_table}))
