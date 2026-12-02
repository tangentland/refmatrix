import duckdb, os, collections
print(f"{'store':9s} {'ent':>8s} {'links':>9s} {'evid':>9s} {'ev_orph':>9s} {'ev%':>5s} {'lk_orph':>8s} {'pr_orph':>8s} {'pr':>7s} {'mc_orph':>7s} {'ent_file_gone':>13s} {'files_gone':>10s} {'tracked':>7s} {'trk_gone':>8s}")
for name in ["dev","hub","atldb","atlftpd","cliquedb","cliquet","orderly","viascope"]:
    con = duckdb.connect(f"snap/{name}.duckdb", read_only=True, config={"memory_limit": "3GB", "threads": "2"})
    one = lambda q: con.execute(q).fetchone()[0]
    ent = one("select count(*) from entities"); lk = one("select count(*) from entity_links"); ev = one("select count(*) from linkage_evidence")
    evo = one("select count(*) from linkage_evidence x where not exists (select 1 from entities e where e.id=x.entity_id) or not exists (select 1 from entities e where e.id=x.concept_id)")
    lko = one("select count(*) from entity_links x where not exists (select 1 from entities e where e.id=x.entity_id) or not exists (select 1 from entities e where e.id=x.concept_id)")
    pro = one("select count(*) from pagerank x where not exists (select 1 from entities e where e.id=x.entity_id)"); pr = one("select count(*) from pagerank")
    mco = one("select count(*) from memory_content x where not exists (select 1 from entities e where e.id=x.entity_id)")
    rows = con.execute("select path from entities where path is not null and kind in ('code','doc')").fetchall()
    cache = {}; gone_e = 0
    for (p,) in rows:
        if p not in cache: cache[p] = os.path.exists(p)
        if not cache[p]: gone_e += 1
    files_gone = sum(1 for v in cache.values() if not v)
    tf = [r[0] for r in con.execute("select path from tracked_files").fetchall()]
    print(f"{name:9s} {ent:>8d} {lk:>9d} {ev:>9d} {evo:>9d} {100*evo/max(ev,1):>5.1f} {lko:>8d} {pro:>8d} {pr:>7d} {mco:>7d} {gone_e:>13d} {files_gone:>10d} {len(tf):>7d} {sum(1 for p in tf if not os.path.exists(p)):>8d}")
