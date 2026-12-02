import duckdb, sys
con = duckdb.connect(sys.argv[1], read_only=True, config={"memory_limit": "3GB", "threads": "2"})
t = sys.argv[2]
print(con.execute(f"select column_name, count(distinct row_group_id) rg, count(*) segs, sum(count) rows_in_segments, count(distinct block_id) filter (where block_id>=0) blocks, sum(case when additional_block_ids is not null and len(additional_block_ids)>0 then len(additional_block_ids) else 0 end) extra_blocks, string_agg(distinct compression, ',') from pragma_storage_info('{t}') group by 1 order by blocks desc").fetchall())
print(con.execute(f"select count(distinct row_group_id), min(count), max(count) from pragma_storage_info('{t}') where column_name='id'").fetchall())
