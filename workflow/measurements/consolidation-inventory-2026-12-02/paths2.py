import duckdb, os, sys, collections
con = duckdb.connect(sys.argv[1], read_only=True, config={"memory_limit": "3GB", "threads": "2"})
tracked = {p for (p,) in con.execute("select path from tracked_files").fetchall()}
rows = con.execute("select id, partition_id, kind, path from entities where path is not null and kind in ('code','doc')").fetchall()
exists = {}
miss_ent = collections.Counter(); miss_untracked = collections.Counter(); files=set(); files_untracked=set()
for eid, pid, kind, path in rows:
    if path not in exists: exists[path] = os.path.exists(path)
    if not exists[path]:
        miss_ent[(pid, kind)] += 1; files.add(path)
        if path not in tracked: miss_untracked[(pid, kind)] += 1; files_untracked.add(path)
print("missing entity rows (code/doc):", dict(miss_ent), "distinct files", len(files))
print("... of which file not tracked_files:", dict(miss_untracked), "distinct files", len(files_untracked))
# which dir prefixes the missing files sit under (counts only, top 8 by 3-component prefix)
pref = collections.Counter("/".join(p.split("/")[:6]) for p in files)
for k,v in pref.most_common(8): print("   prefix", k, v)
from pyroaring import BitMap64
fr = con.execute("select partition_id, linkage, octet_length(blob) from bitmap_fragments").fetchall()
print("bitmap_fragments rows:", len(fr), "bytes:", sum(r[2] for r in fr))
tot = 0
for pid, ln, blob in con.execute("select partition_id, linkage, blob from bitmap_fragments").fetchall():
    tot += len(BitMap64.deserialize(blob))
print("sum bits across fragments:", tot, " entity_links rows:", con.execute("select count(*) from entity_links").fetchone()[0])
