import lance, duckdb, sys, os
con = duckdb.connect(sys.argv[1], read_only=True, config={"memory_limit": "3GB", "threads": "2"})
base = sys.argv[2]
for part, kinds in (("refmatrix", ["code","concept","doc","memory"]), ("sessions-refmatrix", ["memory"])):
    for k in kinds:
        p = f"{base}/{part}/{k}.lance"
        try:
            ds = lance.dataset(p)
            nver = len(ds.versions())
            cols = ds.schema.names
            idcol = "id" if "id" in cols else ("entity_id" if "entity_id" in cols else None)
            rows = ds.count_rows()
            frags = len(ds.get_fragments())
            res = {"rows": rows, "versions": nver, "fragments": frags, "cols": cols[:6]}
            if idcol:
                ids = ds.to_table(columns=[idcol]).column(idcol).to_pylist()
                kk = k
                have = {r[0] for r in con.execute("select id from entities where kind=?", (kk,)).fetchall()}
                res["distinct_ids"] = len(set(ids)); res["no_entity"] = len([i for i in set(ids) if i not in have]); res["dup_rows"] = rows - len(set(ids))
                res["entities_without_vector"] = len(have - set(ids))
            print(part, k, res)
        except Exception as e:
            print(part, k, "ERR", repr(e)[:200])
