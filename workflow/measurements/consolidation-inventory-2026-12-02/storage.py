import duckdb, sys
con = duckdb.connect(sys.argv[1], read_only=True, config={"memory_limit": "3GB", "threads": "2"})
tabs = [r[0] for r in con.execute("select table_name from duckdb_tables()").fetchall()]
out=[]
for t in tabs:
    try:
        r = con.execute(f"select count(distinct block_id) filter (where block_id>=0), count(*) filter (where persistent), sum(case when block_id<0 then 1 else 0 end) from pragma_storage_info('{t}')").fetchone()
        out.append((t, r[0], r[0]*262144/1048576))
    except Exception as e:
        out.append((t, "err", str(e)[:80]))
for o in sorted(out, key=lambda x: -(x[1] if isinstance(x[1], int) else 0)): print(o)
print("total blocks (distinct, all tables):", con.execute("select count(distinct block_id) filter (where block_id>=0) from (" + " union all ".join(f"select block_id from pragma_storage_info('{t}')" for t in tabs) + ")").fetchone())
print(con.execute("pragma database_size").fetchall())
