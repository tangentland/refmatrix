"""Task 33.1 AC-6: what an unchanged re-ingest, one real registry edit and a `link()` call cost,
measured on a COPY of the dev store at one code sha (run once per sha: the base and GREEN's).

Run (from any directory; `-I` keeps the environment's paths out, so the code under test is the
`--src` tree's):

    .venv-eval/bin/python -I workflow/measurements/noop-writes-33.1/measure.py \
        --src <tree at the code sha>/src --corpus-sha <sha> --repo <this repo> \
        --store <dev .refmatrix> --out <json path>

What it does, in-process (no daemon, no hub, no embedding; `RMX_HOME` and `HOME` point at a
scratch dir under the run's short `mkdtemp()` root):

1. copies `catalog.read.duckdb` (as the copy's `catalog.duckdb`) and `facts.log` from `--store`
   into `<root>/refmatrix/.refmatrix`, and extracts the frozen corpus (`git archive
   <corpus-sha>`, the same tree for both code shas) into `<root>/refmatrix`, so the partition
   (`refmatrix`) and every relpath are the dev store's;
2. `rmx ingest <tree>` once to warm the copy (the paths move to the scratch tree);
3. (a) `rmx ingest <tree>` again, unchanged: facts.log bytes, events by op and row slots
   (`duckdb_tables().estimated_size`) per table appended, and `seq_entities_id`;
4. (b) one real edit of `workflow/bug_registry.md`, a row's status cell `| open |` ->
   `| fixed |` as the lead edits it, then `rmx ingest <tree>`: the same counts;
5. (d) `rmx sync -f` of every markdown and Python file, unchanged, and (e) a second registry
   row's status cell edited and `rmx sync -f` of that file (the watch-flush route, bsd-331 S2):
   the same counts;
6. (c) the mean time of 10,000 `link()` calls on present keys with a non-NULL weight (each at its
   stored weight: D3b's added point read) and of 10,000 on new keys (a fresh linkage over
   existing pairs).

Prints one JSON object (and writes it to `--out`) with the code sha, the corpus sha and the
three results. AC-6's pass: (a) 0 bytes and 0 slots; (b) GREEN's bytes at most 5% of the
base's; (c) printed, a rise over 10% per present-key call named for the lead."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

_TABLES = ("entities", "entity_links", "concepts", "tracked_files", "linkage_evidence")


def _args() -> argparse.Namespace:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True, help="the code under test: <tree>/src")
    ap.add_argument("--code-sha", required=True, help="the sha --src is checked out at")
    ap.add_argument("--corpus-sha", required=True, help="the frozen tree ingested")
    ap.add_argument("--repo", required=True, help="the git repo the corpus is archived from")
    ap.add_argument("--store", required=True, help="the dev store's .refmatrix (read only)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--keep", action="store_true", help="keep the scratch root")
    ap.add_argument("--dump-a", help="write the events (a) appended to this file")
    return ap.parse_args()


def _footprint(root: Path) -> dict:
    import duckdb
    con = duckdb.connect(str(root / "catalog.duckdb"), read_only=True)
    try:
        out = {t: con.execute("SELECT estimated_size FROM duckdb_tables() WHERE table_name = ?",
                              [t]).fetchone()[0] for t in _TABLES}
        out["seq_entities_id"] = con.execute(
            "SELECT last_value FROM duckdb_sequences() "
            "WHERE sequence_name = 'seq_entities_id'").fetchone()[0]
    finally:
        con.close()
    out["facts.log bytes"] = (root / "facts.log").stat().st_size
    return out


def _events_by_op(log: Path, offset: int) -> dict:
    ops: dict = {}
    with open(log, "rb") as fh:
        fh.seek(offset)
        for ln in fh:
            if ln.strip():
                op = json.loads(ln).get("op")
                ops[op] = ops.get(op, 0) + 1
    return dict(sorted(ops.items()))


def _delta(before: dict, after: dict) -> dict:
    return {k: after[k] - before[k] for k in before}


def main() -> int:
    a = _args()
    sys.path.insert(0, str(Path(a.src).resolve()))
    base = Path(tempfile.mkdtemp(prefix="m331", dir="/tmp")).resolve()
    tree = base / "refmatrix"
    root = tree / ".refmatrix"
    os.environ["HOME"] = str(base / "home")
    os.environ["RMX_HOME"] = str(base / "home" / ".refmatrix")
    os.environ["REFMATRIX_ROOT"] = str(root)
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["RMX_LOG"] = "1"
    os.environ.pop("RMX_PARTITION", None)
    (base / "home" / ".refmatrix").mkdir(parents=True)
    tree.mkdir()
    arch = subprocess.run(["git", "-C", a.repo, "archive", a.corpus_sha],
                          check=True, capture_output=True).stdout
    subprocess.run(["tar", "-x", "-C", str(tree)], input=arch, check=True)
    root.mkdir()
    store = Path(a.store)
    shutil.copyfile(store / "catalog.read.duckdb", root / "catalog.duckdb")
    shutil.copyfile(store / "facts.log", root / "facts.log")

    import refmatrix
    assert Path(refmatrix.__file__).resolve().is_relative_to(Path(a.src).resolve()), \
        f"refmatrix imported from {refmatrix.__file__}, not --src"
    src = str(Path(a.src).resolve())

    def ingest(args: "list[str] | None" = None) -> float:
        """`rmx ingest <tree>` (or `rmx <args>`) on the CLI's in-process leg (no daemon: no
        socket), in a child `python -I` importing `--src`, so its Store is closed before the
        footprint is read."""
        t0 = time.monotonic()
        argv = args if args is not None else ["ingest", str(tree)]
        code = (f"import sys; sys.path.insert(0, {src!r}); import refmatrix; "
                f"assert refmatrix.__file__.startswith({src!r}), refmatrix.__file__; "
                f"from refmatrix.cli import main; main({argv!r})")
        r = subprocess.run([sys.executable, "-I", "-c", code], env=dict(os.environ),
                           capture_output=True, text=True)
        if r.returncode != 0:
            raise SystemExit(f"rmx ingest failed: exit {r.returncode}\n{r.stdout[-2000:]}\n"
                             f"{r.stderr[-2000:]}")
        return round(time.monotonic() - t0, 1)

    out: dict = {"code_sha": a.code_sha, "corpus_sha": a.corpus_sha, "root": str(root)}
    out["warm_ingest_s"] = ingest()
    print(f"warm ingest: {out['warm_ingest_s']} s", file=sys.stderr, flush=True)

    before = _footprint(root)
    secs = ingest()
    after = _footprint(root)
    out["a_unchanged"] = {"seconds": secs, "delta": _delta(before, after),
                          "events": _events_by_op(root / "facts.log",
                                                  before["facts.log bytes"])}
    if a.dump_a:
        with open(root / "facts.log", "rb") as fh:
            fh.seek(before["facts.log bytes"])
            Path(a.dump_a).write_bytes(fh.read())
    print(f"(a) {out['a_unchanged']}", file=sys.stderr, flush=True)

    reg = tree / "workflow" / "bug_registry.md"
    text = reg.read_text(encoding="utf-8")
    lines = text.splitlines(keepends=True)
    row = next(i for i, ln in enumerate(lines)
               if ln.startswith("| bug-") and "| open |" in ln)
    lines[row] = lines[row].replace("| open |", "| fixed |", 1)
    reg.write_text("".join(lines), encoding="utf-8")
    out["b_edit"] = {"row": lines[row].split("|")[1].strip()}
    before = _footprint(root)
    secs = ingest()
    after = _footprint(root)
    out["b_edit"].update({"seconds": secs, "delta": _delta(before, after),
                          "events": _events_by_op(root / "facts.log",
                                                  before["facts.log bytes"])})
    print(f"(b) {out['b_edit']}", file=sys.stderr, flush=True)

    # (d) and (e), the sync route every daemon watch flush takes (bsd-331 S2): `rmx sync -f`
    # of every markdown and Python file of the tree, unchanged; then a second registry row's
    # status cell edited and `rmx sync -f` of that file alone.
    every = sorted(str(p) for ext in ("*.md", "*.py") for p in tree.rglob(ext)
                   if ".refmatrix" not in p.parts)
    sync = ["sync", "--project-root", str(tree), "--semantic"]
    before = _footprint(root)
    secs = ingest(sync + [a for f in every for a in ("-f", f)])
    after = _footprint(root)
    out["d_sync_unchanged"] = {"files": len(every), "seconds": secs,
                               "delta": _delta(before, after),
                               "events": _events_by_op(root / "facts.log",
                                                       before["facts.log bytes"])}
    print(f"(d) {out['d_sync_unchanged']}", file=sys.stderr, flush=True)
    lines = reg.read_text(encoding="utf-8").splitlines(keepends=True)
    row = next(i for i, ln in enumerate(lines)
               if ln.startswith("| bug-") and "| open |" in ln)
    lines[row] = lines[row].replace("| open |", "| fixed |", 1)
    reg.write_text("".join(lines), encoding="utf-8")
    out["e_sync_edit"] = {"row": lines[row].split("|")[1].strip()}
    before = _footprint(root)
    secs = ingest(sync + ["-f", str(reg)])
    after = _footprint(root)
    out["e_sync_edit"].update({"seconds": secs, "delta": _delta(before, after),
                               "events": _events_by_op(root / "facts.log",
                                                       before["facts.log bytes"])})
    print(f"(e) {out['e_sync_edit']}", file=sys.stderr, flush=True)

    from refmatrix.store import Store
    s = Store(root)
    con = s._connect()
    pid = s.partition_id
    present = con.execute(
        "SELECT lt.name, el.concept_id, el.entity_id, el.weight FROM entity_links el "
        "JOIN linkage_types lt ON lt.id = el.linkage_id "
        "JOIN entities e ON e.id = el.entity_id "
        "WHERE el.weight IS NOT NULL AND e.partition_id = ? "
        "ORDER BY el.entity_id, el.concept_id LIMIT 10000", (pid,)).fetchall()
    pairs = [(int(r[1]), int(r[2])) for r in present]
    t0 = time.perf_counter()
    for ln, c, e, w in present:
        s.link(ln, int(c), int(e), weight=float(w))
    t_present = (time.perf_counter() - t0) / max(1, len(present))
    s.add_linkage_type("measure-33-1", directed=True, description="AC-6 (c) new keys")
    t0 = time.perf_counter()
    for c, e in pairs:
        s.link("measure-33-1", c, e, weight=1.0)
    t_new = (time.perf_counter() - t0) / max(1, len(pairs))
    s.close()
    out["c_link"] = {"present_calls": len(present), "present_mean_ms": round(t_present * 1e3, 4),
                     "new_calls": len(pairs), "new_mean_ms": round(t_new * 1e3, 4)}
    print(f"(c) {out['c_link']}", file=sys.stderr, flush=True)

    Path(a.out).write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=2))
    if not a.keep:
        shutil.rmtree(base)
    return 0


if __name__ == "__main__":
    sys.exit(main())
