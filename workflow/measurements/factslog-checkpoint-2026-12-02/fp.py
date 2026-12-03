"""Fingerprint a catalog file two ways and gate two fingerprints (item 3).

strict  = plan-18 18.1's nine-leg `catalog_fingerprint` (eval/catalog_maint/measure_catalogs.py),
          imported, not copied: every column of every table, ids and wall-clock times included.
logical = the same `count` + `sum(hash(row)::HUGEINT)` per table, over a NAME-keyed projection
          with no surrogate id and no replay-clock column, JSON columns with sorted keys:
          what a facts.log replay can carry.
          Derived tables (pagerank, bitmap_fragments, pair_index, coref_resolutions,
          derive_history, derive_stamps) are counted only, never gated.

perf-checkpoint (L455), 2026-12-02.
Usage: fp.py fp <catalog file> <out.json>        (opens READ_ONLY, a fresh process)
       fp.py gate <a.json> <b.json> [strict|logical]
"""
import json
import sys
from pathlib import Path

CLONE = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(CLONE / "eval" / "catalog_maint"))

LOGICAL = {
    "entities": """SELECT p.name, e.kind, e.name, e.path, e.tldr, canon_json(e.meta), e.protected,
        e.noise
        FROM entities e LEFT JOIN partitions p ON p.id = e.partition_id""",
    "entity_links": """SELECT pc.name, lt.name, c.kind, c.name, pe.name, e.kind, e.name, l.weight
        FROM entity_links l LEFT JOIN linkage_types lt ON lt.id = l.linkage_id
        LEFT JOIN entities c ON c.id = l.concept_id LEFT JOIN partitions pc ON pc.id = c.partition_id
        LEFT JOIN entities e ON e.id = l.entity_id LEFT JOIN partitions pe ON pe.id = e.partition_id""",
    "linkage_evidence": """SELECT pc.name, lt.name, c.kind, c.name, pe.name, e.kind, e.name,
        v.file, v.line, v.span_end, v.detail
        FROM linkage_evidence v LEFT JOIN linkage_types lt ON lt.id = v.linkage_id
        LEFT JOIN entities c ON c.id = v.concept_id LEFT JOIN partitions pc ON pc.id = c.partition_id
        LEFT JOIN entities e ON e.id = v.entity_id LEFT JOIN partitions pe ON pe.id = e.partition_id""",
    "memory_content": """SELECT p.name, e.kind, e.name, m.content, m.mtype, canon_json(m.tags),
        canon_json(m.metadata),
        m.updated_at FROM memory_content m LEFT JOIN entities e ON e.id = m.entity_id
        LEFT JOIN partitions p ON p.id = e.partition_id""",
    "linkage_types": """SELECT t.name, t.directed, t.description, i.name
        FROM linkage_types t LEFT JOIN linkage_types i ON i.id = t.inverse_of""",
    "tracked_files": """SELECT p.name, f.path, f.mtime FROM tracked_files f
        LEFT JOIN partitions p ON p.id = f.partition_id""",
    "pending_refs": """SELECT p.name, s.kind, s.name, r.linkage, r.target_name, r.ref, r.file,
        r.line, r.weight, r.detail FROM pending_refs r LEFT JOIN entities s ON s.id = r.source_id
        LEFT JOIN partitions p ON p.id = r.partition_id""",
    "partitions": "SELECT name, root_path, kind, canon_json(meta) FROM partitions",
    "concepts": """SELECT e.kind, e.name, c.description FROM concepts c
        LEFT JOIN entities e ON e.id = c.id""",
    "saved_queries": """SELECT p.name, q.name, q.body FROM saved_queries q
        LEFT JOIN partitions p ON p.id = q.partition_id""",
}
DERIVED = ["pagerank", "bitmap_fragments", "pair_index", "coref_resolutions", "derive_history",
           "derive_stamps"]


def canon_json(x):
    """JSON text with sorted keys: the replay re-serializes `meta` in another key order
    (48 of 51 differing entities in the verify run), which is the same value."""
    if x is None:
        return None
    try:
        return json.dumps(json.loads(x), sort_keys=True, ensure_ascii=False)
    except ValueError:
        return x


def register(con) -> None:
    con.create_function("canon_json", canon_json, ["VARCHAR"], "VARCHAR",
                        null_handling="special", side_effects=False)


def logical_fingerprint(con) -> dict:
    register(con)
    have = {r[0] for r in con.execute(
        "SELECT table_name FROM duckdb_tables() WHERE database_name = current_database()").fetchall()}
    out, derived = {}, {}
    for t, sql in LOGICAL.items():
        if t not in have:
            out[t] = None
            continue
        n, h = con.execute(
            f"SELECT count(*), sum(hash(_r_)::HUGEINT) FROM ({sql}) _r_").fetchone()
        out[t] = [n, None if h is None else int(h)]
    for t in DERIVED:
        derived[t] = con.execute(f'SELECT count(*) FROM "{t}"').fetchone()[0] if t in have else None
    return {"logical": out, "derived_rows": derived}


def main() -> None:
    if sys.argv[1] == "fp":
        import duckdb
        from measure_catalogs import catalog_fingerprint
        con = duckdb.connect(sys.argv[2], read_only=True)
        con.execute("SET threads=8")
        fp = {"strict": catalog_fingerprint(con), **logical_fingerprint(con),
              "duckdb": duckdb.__version__}
        con.close()
        Path(sys.argv[3]).write_text(json.dumps(fp))
        print("fingerprinted", sys.argv[2])
        return
    from measure_catalogs import gate
    a, b = (json.loads(Path(p).read_text()) for p in sys.argv[2:4])
    which = sys.argv[4] if len(sys.argv) > 4 else "both"
    if which in ("strict", "both"):
        d = gate(a["strict"], b["strict"])
        print(f"STRICT gate: {'PASS' if not d else 'FAIL'} ({len(d)} differences)")
        for x in d[:40]:
            print("  ", x[:220])
    if which in ("logical", "both"):
        d = [f"{t}: a={a['logical'].get(t)} b={b['logical'].get(t)}"
             for t in sorted(set(a["logical"]) | set(b["logical"]))
             if a["logical"].get(t) != b["logical"].get(t)]
        print(f"LOGICAL gate: {'PASS' if not d else 'FAIL'} ({len(d)} differences)")
        for x in d:
            print("  ", x)
        print("  derived rows a:", a["derived_rows"])
        print("  derived rows b:", b["derived_rows"])


if __name__ == "__main__":
    main()
