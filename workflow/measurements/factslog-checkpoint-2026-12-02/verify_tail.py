"""The verify experiment (item 3): a real tail written by production write paths onto a
PRIVATE copy of the dev catalog, then checkpoint + tail replayed and gated against it.

Phases (each its own process; every root is a scratch dir under /private/tmp):
  open  <root>               open + close a Store on the copy (its migrations run), then start
                             an EMPTY facts.log: the new segment the checkpoint is tagged with
  work  <root> <tree>        the workload, through production entry points: `sync.sync_files`
                             on GMD docs and a .py copied into <tree> (ingest), an edit of two
                             docs and a re-sync (re-ingest churn), a deleted doc re-synced
                             (purge), `Store.add_memory` twice, `Store.upsert_entity(protected=)`
  apply <root> [start end]   `Store.apply_log_delta(start, end)`: the in-order replay of the
                             segment (or a byte range of a longer log) onto the checkpoint
                             loaded at <root>/catalog.duckdb
  apply-shim <root>          the same, plus the two ops it ignores (a measurement shim)
  plant <catalog> <variant>  edit one row of a COPY of a replayed catalog (the must-fail cases)

perf-checkpoint (L455), 2026-12-02. Usage: verify_tail.py <clone src> <phase> ...
"""
import json
import os
import re
import resource
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, sys.argv[1])
phase = sys.argv[2]
root = Path(sys.argv[3])
assert "/private/tmp/" in str(root.resolve()), "scratch roots only"


def rss() -> int:
    return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1048576)


if phase == "open":
    from refmatrix.store import Store
    st = Store(root, partition="refmatrix")
    st._connect()
    st.close()
    (root / "facts.log").write_text("")
    print("opened; empty segment started")

elif phase == "work":
    from refmatrix.store import Store
    from refmatrix.sync import sync_files
    clone = Path(sys.argv[1]).parent
    tree = Path(sys.argv[4])
    docs = tree / "docs"
    docs.mkdir(parents=True, exist_ok=True)
    picks = ["workflow/ledgers/rulings.md", "workflow/plans/plan-33-consolidation-and-gc.md",
             "workflow/measurements/consolidation-inventory-2026-12-02.md",
             "workflow/agents/perf-checkpoint.md", "src/refmatrix/fingerprint.py"]
    copied = []
    for rel in picks:
        src = clone / rel
        dst = docs / ("pc-" + src.name)
        text = src.read_text()
        # New doc ids, so the copies are new docs, not moves of the dev tree's docs.
        text = re.sub(r"^id: (\S+)$", r"id: pc-\1", text, count=1, flags=re.M)
        dst.write_text(text)
        copied.append(str(dst))
    st = Store(root, partition="refmatrix")
    out = {}
    t0 = time.time()
    out["sync1"] = sync_files(st, copied, project_root=tree)
    # Edit: a new rulings row and a changed rel: verb in the plan copy.
    rp = docs / "pc-rulings.md"
    rp.write_text(rp.read_text().replace(
        "| L455 |", "| L999 | 2026-12-02 | perf-checkpoint probe | **A probe row.** "
        "[[plan-33-consolidation-and-gc#steps]] | Q202 |\n| L455 |", 1))
    pp = docs / "pc-plan-33-consolidation-and-gc.md"
    pp.write_text(pp.read_text().replace("rel: related-to -> [[plan-17-nightly-store-maintenance]]",
                                         "rel: depends-on -> [[plan-17-nightly-store-maintenance]]", 1))
    out["sync2"] = sync_files(st, [str(rp), str(pp)], project_root=tree)
    gone = docs / "pc-perf-checkpoint.md"
    gone.unlink()
    out["sync3"] = sync_files(st, [str(gone)], project_root=tree)
    st.add_memory(name="pc_probe_memory", content="first body", mtype="observation",
                  tags=["probe"], metadata={"k": 1})
    st.add_memory(name="pc_probe_memory", content="second body", mtype="observation",
                  tags=["probe"], metadata={"k": 2})
    st.upsert_entity(kind="concept", name="pc_probe_protected", protected=True)
    st.close()
    out["wall_s"] = round(time.time() - t0, 1)
    out["segment_bytes"] = (root / "facts.log").stat().st_size
    print(json.dumps(out, default=str)[:3000])

elif phase == "apply":
    from refmatrix.store import Store
    st = Store(root, partition="refmatrix")
    st._connect()
    t0 = time.time(); c0 = time.process_time()
    # Optional byte range [start, end) of a longer log (the live-tail rate run).
    start = int(sys.argv[4]) if len(sys.argv) > 4 else 0
    end = int(sys.argv[5]) if len(sys.argv) > 5 else None
    res = st.apply_log_delta(start, end)
    st.flush_fragments()
    st.close()
    print(json.dumps({"apply": res, "wall_s": round(time.time() - t0, 2),
                      "cpu_s": round(time.process_time() - c0, 2), "peak_rss_mib": rss()}))

elif phase == "apply-shim":
    # MEASUREMENT SHIM, not a design: the in-order apply plus the two ops the segment holds
    # that `_apply_event_body` ignores (rel_evidence_clear, pending_refs_clear), applied in log
    # order through the Store methods that wrote them. It asks one question: are those two ops
    # (and the unlogged content hash) the WHOLE residue of the logical gate?
    from refmatrix.store import Store
    st = Store(root, partition="refmatrix")
    st._connect()
    t0 = time.time(); c0 = time.process_time()
    n = {"applied": 0, "unresolved": 0, "shim": 0}
    st._replay_mode = True
    with open(root / "facts.log", encoding="utf-8") as fh:
        for line in fh:
            ev = json.loads(line)
            op = ev.get("op")
            if op in ("rel_evidence_clear", "pending_refs_clear"):
                with st.with_partition(ev.get("partition") or "refmatrix"):
                    if op == "rel_evidence_clear":
                        st.clear_rel_evidence(ev["file"])
                    else:
                        st.clear_pending_refs_for_file(ev["file"])
                n["shim"] += 1
            elif st._apply_one_event(ev):
                n["applied"] += 1
            else:
                n["unresolved"] += 1
    st._replay_mode = False
    st.flush_fragments()
    st.close()
    print(json.dumps({"apply_shim": n, "wall_s": round(time.time() - t0, 2),
                      "cpu_s": round(time.process_time() - c0, 2), "peak_rss_mib": rss()}))

elif phase == "plant":
    import duckdb
    variant = sys.argv[4]
    con = duckdb.connect(str(root))
    if variant == "weight":
        con.execute("UPDATE entity_links SET weight = coalesce(weight, 0) + 1 WHERE rowid = "
                    "(SELECT min(rowid) FROM entity_links)")
    elif variant == "evidence-row":
        con.execute("DELETE FROM linkage_evidence WHERE rowid = (SELECT max(rowid) FROM "
                    "linkage_evidence)")
    elif variant == "memory-body":
        con.execute("UPDATE memory_content SET content = content || ' ' WHERE entity_id = "
                    "(SELECT min(entity_id) FROM memory_content)")
    elif variant == "tracked-mtime":
        con.execute("UPDATE tracked_files SET mtime = mtime + 1 WHERE rowid = "
                    "(SELECT min(rowid) FROM tracked_files)")
    con.execute("CHECKPOINT")
    con.close()
    print("planted", variant)
