import duckdb, os, sys, time
files = [
 ("2026-11-14 11:28 reingest-0.83.0", "/Users/tholley/.refmatrix/backups/refmatrix-reingest-0.83.0-20261114-112859/catalog.read.duckdb"),
 ("2026-11-24 11:26 orphan-blocks-0.85.1", "/Users/tholley/.refmatrix/backups/refmatrix-orphan-blocks-0.85.1-20261124-112701/catalog.read.duckdb"),
 ("2026-11-25 08:39 pre-086-live", "/Users/tholley/claude_tools/refmatrix/.refmatrix/backups/pre-086-live-20261125-0839/catalog.read.duckdb"),
 ("2026-11-29 18:20 deploy-0891", "/Users/tholley/.refmatrix/backups/deploy-0891-20261129-1821/devtree/catalog.read.duckdb"),
 ("2026-11-30 07:02 d23-295", "/Users/tholley/.refmatrix/backups/d23-295-20261130T0702/catalog.read.pre-295.duckdb"),
 ("2026-12-02 02:14 live-0904", "/Users/tholley/.refmatrix/backups/live-0904-20261202T021618/catalog.read.duckdb"),
 ("2026-12-02 10:16 now(copy)", sys.argv[1]),
]
for label, p in files:
    try:
        con = duckdb.connect(p, read_only=True, config={"memory_limit": "3GB", "threads": "2"})
        ds = con.execute("pragma database_size").fetchone()
        est = dict(con.execute("select table_name, estimated_size from duckdb_tables()").fetchall())
        live = {t: con.execute(f"select count(*) from {t}").fetchone()[0] for t in ("entities","entity_links","linkage_evidence")}
        orph = con.execute("select count(*) from linkage_evidence ev where not exists (select 1 from entities e where e.id=ev.entity_id)").fetchone()[0]
        seq = con.execute("select last_value from duckdb_sequences() where sequence_name='seq_entities_id'").fetchone()[0]
        print(f"{label:40s} file={os.path.getsize(p)/1048576:7.0f}MiB used={ds[4]} free={ds[5]} | ent live={live['entities']} slots={est.get('entities')} seq={seq} | links live={live['entity_links']} slots={est.get('entity_links')} | evid live={live['linkage_evidence']} orphan={orph}")
        con.close()
    except Exception as e:
        print(label, "ERR", str(e)[:200])
