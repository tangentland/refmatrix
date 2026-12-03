"""Classify entity differences between two catalogs by (partition, kind, name): meta equal
after a JSON parse (key order only) or not, and which of path / tldr / protected / noise differ.

perf-checkpoint (L455), 2026-12-02. Usage: entdiff.py <a.duckdb> <b.duckdb>
"""
import collections
import json
import sys

import duckdb

SQL = ("SELECT p.name, e.kind, e.name, e.path, e.tldr, e.meta, e.protected, e.noise FROM {db}.main.entities e "
       "LEFT JOIN {db}.main.partitions p ON p.id = e.partition_id")
# Written by ingest_gmd._write_content_hash, an UPDATE with no facts.log event.
HASH_KEYS = {"gmd_content_hash", "gmd_pass2_done"}
con = duckdb.connect()
con.execute(f"ATTACH '{sys.argv[1]}' AS a (READ_ONLY)")
con.execute(f"ATTACH '{sys.argv[2]}' AS b (READ_ONLY)")
A = {r[:3]: r[3:] for r in con.execute(SQL.format(db="a")).fetchall()}
B = {r[:3]: r[3:] for r in con.execute(SQL.format(db="b")).fetchall()}
kinds = collections.Counter()
examples = {}
for k in A.keys() | B.keys():
    a, b = A.get(k), B.get(k)
    if a == b:
        continue
    if a is None or b is None:
        kinds["only-in-" + ("b" if a is None else "a")] += 1
        continue
    cols = []
    for i, c in enumerate(("path", "tldr", "meta", "protected", "noise")):
        if a[i] != b[i]:
            ma = mb = None
            if c == "meta":
                ma, mb = json.loads(a[i] or "null"), json.loads(b[i] or "null")
            if c == "meta" and ma == mb:
                cols.append("meta-key-order-only")
            elif c == "meta" and isinstance(ma, dict) and isinstance(mb, dict) and {
                    k: v for k, v in ma.items() if k not in HASH_KEYS} == {
                    k: v for k, v in mb.items() if k not in HASH_KEYS}:
                cols.append("meta-differs-only-by-gmd-hash-keys")
            else:
                cols.append(c)
    key = "+".join(cols)
    kinds[key] += 1
    examples.setdefault(key, (k, a, b))
print(dict(kinds))
for key, (k, a, b) in examples.items():
    if key not in ("meta-key-order-only", "meta-differs-only-by-gmd-hash-keys"):
        print("--", key, k[:2], "(example row; values not printed)")
