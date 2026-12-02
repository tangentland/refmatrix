import duckdb, sys, time, os
con = duckdb.connect(sys.argv[1], read_only=True, config={"memory_limit": "3GB", "threads": "2"})
def q(label, sql):
    t=time.time(); r = con.execute(sql).fetchall(); print(f"{label}: {r}  [{time.time()-t:.1f}s]"); return r
q("entity id min/max/count", "select min(id), max(id), count(*) from entities")
q("seq", "select sequence_name, last_value from duckdb_sequences()")
q("orphan evidence entity ids: distinct,min,max", "select count(distinct entity_id), min(entity_id), max(entity_id) from linkage_evidence ev where not exists (select 1 from entities e where e.id=ev.entity_id)")
q("orphan evidence concept ids (entity present): distinct", "select count(distinct concept_id) from linkage_evidence ev where not exists (select 1 from entities e where e.id=ev.concept_id)")
q("orphan-evidence by linkage top", "select lt.name, count(*) from linkage_evidence ev join linkage_types lt on lt.id=ev.linkage_id where not exists (select 1 from entities e where e.id=ev.entity_id) group by 1 order by 2 desc limit 6")
q("orphan evidence: distinct files", "select count(distinct file) from linkage_evidence ev where not exists (select 1 from entities e where e.id=ev.entity_id)")
q("evidence sizes avg bytes (file,detail)", "select avg(length(file)), avg(length(detail)), sum(length(file)), sum(length(coalesce(detail,''))) from linkage_evidence")
q("orphan evidence sum bytes", "select sum(length(file)+length(coalesce(detail,''))) from linkage_evidence ev where not exists (select 1 from entities e where e.id=ev.entity_id)")
q("orphan evidence with live-concept (entity gone, concept ok)", "select count(*) from linkage_evidence ev where not exists (select 1 from entities e where e.id=ev.entity_id) and exists (select 1 from entities e where e.id=ev.concept_id)")
q("evidence NULL-detail share", "select count(*) filter (where detail is null), count(*) from linkage_evidence")
q("entity_links orphan-by-concept entity ok? cross-partition row", "select el.entity_id, el.concept_id, a.partition_id, b.partition_id from entity_links el join entities a on a.id=el.entity_id join entities b on b.id=el.concept_id where a.partition_id<>b.partition_id")
