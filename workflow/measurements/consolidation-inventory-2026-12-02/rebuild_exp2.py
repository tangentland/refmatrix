"""Scratch rebuild of a COPY of a catalog into a fresh file via the real schema: how small does it get?
Reads snap/<name>.duckdb read-only; writes only snap/rebuilt_<name>_<mode>.duckdb (a scratch file)."""
import duckdb, os, sys, time
sys.path.insert(0, "/Volumes/littlebig/refmatrix-perf-consolidate/src")
from refmatrix import duckdb_catalog as C
name = sys.argv[1]; mode = sys.argv[2]; filt = mode == "filter"
src = f"snap/{name}.duckdb"; dst = f"snap/rebuilt_{name}_{mode}.duckdb"
for p in (dst, dst + ".wal"):
    if os.path.exists(p): os.remove(p)
con = duckdb.connect(dst, config={"memory_limit": "4GB", "threads": "2"})
C.init_catalog(con)
con.execute(f"attach '{src}' as s (read_only)")
cur = con.execute("select current_database()").fetchone()[0]
t0 = time.time()
tabs = [r[0] for r in con.execute("select table_name from duckdb_tables() where database_name='s'").fetchall()]
for t in tabs:
    cols = [r[0] for r in con.execute(f"select column_name from duckdb_columns() where database_name='{cur}' and table_name='{t}' order by column_index").fetchall()]
    scols = [r[0] for r in con.execute(f"select column_name from duckdb_columns() where database_name='s' and table_name='{t}' order by column_index").fetchall()]
    use = [c for c in cols if c in scols]
    if not use:
        print(t, "skipped (no common cols)"); continue
    cl = ", ".join(use)
    where = ""
    if filt and t == "linkage_evidence":
        where = " where entity_id in (select id from s.entities) and concept_id in (select id from s.entities)"
    if filt and t == "pagerank":
        where = " where entity_id in (select id from s.entities)"
    order = " order by id" if t == "entities" else ""
    if t in ("linkage_types", "partitions"):
        con.execute(f"delete from {t}")
    n = con.execute(f"insert into {t}({cl}) select {cl} from s.{t}{where}{order}").fetchone()
    print(t, "copied", n, f"{time.time()-t0:.0f}s", flush=True)
con.execute("detach s")
con.execute("checkpoint")
ds = con.execute("pragma database_size").fetchone()
print(f"REBUILT {name} {mode}: file={os.path.getsize(dst)/1048576:.1f}MiB used_blocks={ds[4]} free={ds[5]} src={os.path.getsize(src)/1048576:.1f}MiB total_time={time.time()-t0:.0f}s")
