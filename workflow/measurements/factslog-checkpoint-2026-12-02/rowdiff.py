"""Name the rows behind a failed LOGICAL gate: the name-keyed projections of fp.py, as
multisets, A EXCEPT ALL B and B EXCEPT ALL A, for one table (item 3 and 4).
Both files are attached READ_ONLY. Long text columns are cut to 160 characters in the print.

perf-checkpoint (L455), 2026-12-02. Usage: rowdiff.py <a.duckdb> <b.duckdb> <table> [limit]
"""
import sys
from pathlib import Path

import duckdb

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fp import LOGICAL, register  # noqa: E402

a, b, table = sys.argv[1:4]
limit = int(sys.argv[4]) if len(sys.argv) > 4 else 10
con = duckdb.connect()
register(con)
con.execute(f"ATTACH '{a}' AS a (READ_ONLY)")
con.execute(f"ATTACH '{b}' AS b (READ_ONLY)")
con.execute("USE a")
con.execute(f"CREATE TEMP TABLE l AS {LOGICAL[table]}")
con.execute("USE b")
con.execute(f"CREATE TEMP TABLE r AS {LOGICAL[table]}")
for left, right in (("l", "r"), ("r", "l")):
    rows = con.execute(f"SELECT * FROM temp.{left} EXCEPT ALL SELECT * FROM temp.{right}").fetchall()
    print(f"== in {'a' if left == 'l' else 'b'} not in {'b' if left == 'l' else 'a'}: {len(rows)} rows")
    for r in rows[:limit]:
        print("  ", tuple(str(x)[:160] if x is not None else None for x in r))
con.close()
