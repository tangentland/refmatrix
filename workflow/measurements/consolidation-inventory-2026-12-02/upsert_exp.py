import duckdb, os, time, sys
sys.path.insert(0, "/Volumes/littlebig/refmatrix-perf-consolidate/src")
from refmatrix import store as S
p = sys.argv[1]
if os.path.exists(p): os.remove(p)
con = duckdb.connect(p)
con.execute("create sequence seq_entities_id start 1")
con.execute("""CREATE TABLE entities (
    id INTEGER PRIMARY KEY DEFAULT nextval('seq_entities_id'), partition_id INTEGER NOT NULL DEFAULT 1,
    kind TEXT NOT NULL CHECK (kind IN ('doc','code','concept','memory')), path TEXT, name TEXT NOT NULL, tldr TEXT, meta TEXT,
    created_at DOUBLE NOT NULL, updated_at DOUBLE NOT NULL, protected INTEGER NOT NULL DEFAULT 0, noise INTEGER NOT NULL DEFAULT 0,
    canonical_name TEXT, vectors_updated_at DOUBLE, UNIQUE(partition_id, kind, name))""")
for i,c in [("idx_entities_kind","kind"),("idx_entities_path","path"),("idx_entities_partition","partition_id"),("idx_entities_protected","protected"),("idx_entities_noise","noise")]:
    con.execute(f"create index {i} on entities({c})")
N=100000
con.execute(f"insert into entities(partition_id,kind,name,path,tldr,meta,created_at,updated_at,protected,canonical_name) select 1,'concept','n'||i,null,'t'||i,'{{}}',1.0,1.0,0,'n'||i from range({N}) t(i)")
con.execute("checkpoint")
def report(label):
    est = con.execute("select estimated_size from duckdb_tables() where table_name='entities'").fetchone()[0]
    ds = con.execute("pragma database_size").fetchone()
    print(f"{label}: live={con.execute('select count(*) from entities').fetchone()[0]} est_slots={est} used_blocks={ds[4]} free={ds[5]} seq={con.execute('select last_value from duckdb_sequences()').fetchone()[0]} file={os.path.getsize(p)/1048576:.1f}MiB")
report("after load")
conf = S._ENTITY_UPSERT_CONFLICT
for rnd in range(3):
    # re-upsert every row with identical content (re-ingest of an unchanged corpus)
    con.execute(f"insert into entities(partition_id,kind,name,path,tldr,meta,created_at,updated_at,protected,canonical_name) select 1,'concept','n'||i,null,'t'||i,'{{}}',1.0,{2.0+rnd},0,'n'||i from range({N}) t(i) {conf}")
    con.execute("checkpoint"); report(f"after identical re-upsert x{rnd+1}")
# in-place update of a non-indexed column
con.execute("update entities set vectors_updated_at = 5.0"); con.execute("checkpoint"); report("after update vectors_updated_at (non-indexed)")
con.execute("update entities set noise = 1 where id % 2 = 0"); con.execute("checkpoint"); report("after update noise (indexed) on half")
# rebuild
con.execute("create table entities_new as select * from entities"); con.execute("drop table entities"); con.execute("alter table entities_new rename to entities"); con.execute("checkpoint"); report("after CTAS rebuild (no pk/indexes)")
