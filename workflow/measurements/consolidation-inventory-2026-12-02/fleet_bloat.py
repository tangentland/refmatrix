import duckdb, sys, os
for name in ["dev","hub","atldb","atlftpd","cliquedb","cliquet","orderly","viascope"]:
    p = f"snap/{name}.duckdb"
    con = duckdb.connect(p, read_only=True, config={"memory_limit": "3GB", "threads": "2"})
    ds = con.execute("pragma database_size").fetchone()
    # database_name, database_size, block_size, total_blocks, used_blocks, free_blocks, wal, memory_usage, memory_limit
    tabs = ["entities","entity_links","linkage_evidence","concepts","pagerank","memory_content","tracked_files"]
    row = {}
    for t in tabs:
        live = con.execute(f"select count(*) from {t}").fetchone()[0]
        col = {"entities":"id","entity_links":"entity_id","linkage_evidence":"entity_id","concepts":"id","pagerank":"entity_id","memory_content":"entity_id","tracked_files":"path"}[t]
        try:
            slots, blocks = con.execute(f"select max(slots), sum(b) from (select column_name, sum(count) slots, count(distinct block_id) filter (where block_id>=0) b from pragma_storage_info('{t}') group by 1)").fetchone()
        except Exception as e:
            slots, blocks = None, None
        row[t] = (live, slots, blocks)
    orph_ev = con.execute("select count(*) from linkage_evidence ev where not exists (select 1 from entities e where e.id=ev.entity_id)").fetchone()[0]
    orph_pr = con.execute("select count(*) from pagerank p where not exists (select 1 from entities e where e.id=p.entity_id)").fetchone()[0]
    seq = con.execute("select last_value from duckdb_sequences() where sequence_name='seq_entities_id'").fetchone()
    print(f"== {name}: file={os.path.getsize(p)/1048576:.1f}MiB used_blocks={ds[4]} free_blocks={ds[5]} ({ds[5]*262144/1048576:.1f}MiB) block={ds[2]} seq_entities_id={seq}")
    for t,(live,slots,blocks) in row.items():
        print(f"   {t:18s} live={live:>10d} slots={slots} blocks={blocks} ratio={(slots/live if live and slots else 0):.1f}")
    print(f"   orphan_evidence(entity)={orph_ev} orphan_pagerank={orph_pr}")
