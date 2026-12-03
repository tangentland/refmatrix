"""List every table of a catalog COPY: rows, estimated slots, columns. Read-only open.

perf-checkpoint (L455), 2026-12-02. Usage: schema.py <catalog copy> [out.json]
"""
import json
import sys

import duckdb

path = sys.argv[1]
con = duckdb.connect(path, read_only=True)
con.execute("SET threads=4")
out = {"duckdb": duckdb.__version__, "tables": {}}
for schema, name, est in con.execute(
        "SELECT schema_name, table_name, estimated_size FROM duckdb_tables() "
        "WHERE database_name = current_database() ORDER BY 1, 2").fetchall():
    n = con.execute(f'SELECT count(*) FROM "{schema}"."{name}"').fetchone()[0]
    cols = [(c, t) for c, t in con.execute(
        "SELECT column_name, data_type FROM duckdb_columns() WHERE database_name = "
        "current_database() AND schema_name=? AND table_name=? ORDER BY column_index",
        [schema, name]).fetchall()]
    out["tables"][f"{schema}.{name}"] = {"rows": n, "slots": est, "columns": cols}
out["sequences"] = con.execute(
    "SELECT sequence_name, start_value, last_value FROM duckdb_sequences() "
    "WHERE database_name = current_database()").fetchall()
out["indexes"] = con.execute(
    "SELECT index_name, table_name FROM duckdb_indexes() WHERE database_name = current_database()"
).fetchall()
out["partitions"] = con.execute("SELECT id, name FROM partitions ORDER BY id").fetchall()
con.close()
for t, v in out["tables"].items():
    print(f"{t:40s} rows={v['rows']:>10,} slots={v['slots']:>12,} cols={len(v['columns'])}")
print("sequences", out["sequences"])
print("partitions", out["partitions"])
if len(sys.argv) > 2:
    json.dump(out, open(sys.argv[2], "w"), indent=1, default=str)
