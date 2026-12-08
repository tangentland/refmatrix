#!/usr/bin/env python3
"""Rebuild parity: does the store equal a rebuild of its GMD files? (task 35.0 D2c, L570)

WHY. L570, from the user: "the attributes probably should be in both places so rebuilds can happen
from the file content only". A record's attributes are written in its file; the store holds a copy
the bridge derives. This check proves it: a key the store holds and a rebuild from the files lacks
(`store-only`) is exactly the breach L570 forbids, so no key is excluded from the comparison.
Parser parity (`check-gmd-parity.py`) cannot answer this: it never opens a store.

    check-attr-rebuild.py --store <root> [--memory-dir DIR]... [PATH...]

1. Copies the store's read snapshot (`<root>/catalog.read.duckdb`, which only the daemon writes)
   to a temp dir and opens the copy read-only. It never opens a writer slot and never calls the
   daemon; a store with no snapshot is an error, never a fallback to the writer slot.
2. Builds a throwaway store under a short `mkdtemp()` root from the files, through the production
   bridge `ingest_gmd_paths` (memory dirs `as_memory=True, lenient=True`). No embedding runs.
3. Scope: the PATHs given (files or directories), else every GMD file that exists on disk and
   that the snapshot's `tracked_files` table lists or a GMD doc entity (kind `doc`, meta
   `gmd_version`) of the store names by its path; each `--memory-dir` is added. A file whose
   mtime is newer than the store's last write of it is stale in the store: skipped, counted and
   printed, never compared. The last write is its `tracked_files.last_synced`, else the newest
   `updated_at` of the store's entities at that path. Both sources matter: `clear_tracked_stamps`
   (the reingest op) deletes the tracked rows, and the store's entities still name the files
   (green-350, A14: a scope read from `tracked_files` alone went empty after the clear). A file
   the store names that is gone from disk is reported, named and counted, never skipped: the
   store then holds nodes no rebuild from the files can give, so it exits 1 (the lead, A2).
4. Compares every GMD node entity (meta `gmd_node`) of the scope, by file and name
   (`<doc id>#<anchor>`), on its whole meta as parsed JSON (key order is not a difference). The
   doc-level entity (the bare doc id: the bridge's bookkeeping `gmd_content_hash`,
   `gmd_pass2_done`) is not compared.
5. One line per difference, `[rebuild-parity] <name>: rebuild {...} store {...}`, naming a key or
   node only the store has `store-only` and one only the rebuild has `rebuild-only`; the summary
   `rebuild-parity: <n> nodes compared, <s> stale files skipped`. Any difference exits 1; a run
   that compared no node says `compared none` and exits 1, so an empty scope never reads clean.

It runs in the suite on throwaway stores (A14) and in the release-deploy live check on a copy of
the dev tree's store (Q10 = a), never in `lint-gmd.sh` (a clone has no store). Run it under the
dev interpreter (`.venv-eval/bin/python`); it imports this checkout's `src/`.
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

# Never let an ambient binding point this script's refmatrix code at a live store: the only
# stores it opens are the snapshot copy (read-only) and its own throwaway store.
for _var in ("REFMATRIX_ROOT", "RMX_PARTITION"):
    os.environ.pop(_var, None)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

SNAPSHOT = "catalog.read.duckdb"
_GMD_EXT = (".md", ".gmd")


def _usage() -> int:
    print("usage: check-attr-rebuild.py --store <root> [--memory-dir DIR]... [PATH...]",
          file=sys.stderr)
    return 2


def _parse_argv(argv: list[str]):
    store = None
    mem: list[str] = []
    paths: list[str] = []
    it = iter(argv)
    for a in it:
        if a in ("--store", "--memory-dir"):
            try:
                v = next(it)
            except StopIteration:
                raise SystemExit(_usage())
            if a == "--store":
                store = v
            else:
                mem.append(v)
        elif a.startswith("--"):
            raise SystemExit(_usage())
        else:
            paths.append(a)
    if store is None:
        raise SystemExit(_usage())
    return Path(store), [Path(m) for m in mem], [Path(p) for p in paths]


def _meta(raw) -> dict:
    if raw is None:
        return {}
    return json.loads(raw) if isinstance(raw, str) else dict(raw)


def _is_gmd(path: Path) -> bool:
    from refmatrix.ingest_gmd import parse_gmd
    try:
        return parse_gmd(path) is not None
    except Exception:  # noqa: BLE001 -- a file the bridge refuses is not in scope; said below
        return False


def _expand(p: Path) -> list[Path]:
    if p.is_dir():
        return sorted(x.resolve() for x in p.rglob("*") if x.is_file()
                      and x.suffix in _GMD_EXT)
    return [p.resolve()] if p.is_file() else []


def _snapshot_rows(copy: Path):
    import duckdb
    con = duckdb.connect(str(copy), read_only=True)
    try:
        tracked = con.execute("SELECT path, last_synced FROM tracked_files").fetchall()
        written = con.execute(
            "SELECT path, max(updated_at), max(CASE WHEN kind = 'doc' AND meta LIKE "
            "'%gmd_version%' THEN 1 ELSE 0 END) FROM entities WHERE path IS NOT NULL "
            "GROUP BY path").fetchall()
        nodes = con.execute(
            "SELECT name, path, meta FROM entities WHERE kind = 'concept' AND meta IS NOT NULL "
            "AND meta LIKE '%gmd_node%'").fetchall()
    finally:
        con.close()
    return tracked, written, nodes


def _rebuild(files: list[Path], mem_files: list[Path]) -> dict:
    """(resolved path, name) -> meta, for every GMD node a fresh bridge writes."""
    from refmatrix.ingest_gmd import ingest_gmd_paths
    from refmatrix.store import Store
    base = Path(tempfile.mkdtemp(prefix="rmxrb-"))
    try:
        s = Store(base / ".refmatrix")
        s.init()
        try:
            if files:
                ingest_gmd_paths(s, files)
            if mem_files:
                ingest_gmd_paths(s, mem_files, as_memory=True, lenient=True)
            rows = s._connect().execute(
                "SELECT name, path, meta FROM entities WHERE kind = 'concept' "
                "AND meta IS NOT NULL AND meta LIKE '%gmd_node%'").fetchall()
        finally:
            s.close()
    finally:
        shutil.rmtree(base, ignore_errors=True)
    out: dict = {}
    for name, path, meta in rows:
        m = _meta(meta)
        if m.get("gmd_node") is True and path:
            out[(str(Path(path).resolve()), name)] = m
    return out


def main(argv: list[str]) -> int:
    store_root, mem_dirs, paths = _parse_argv(argv)
    gone: list[Path] = []
    snap = store_root / SNAPSHOT
    if not snap.is_file():
        print(f"check-attr-rebuild: no read snapshot {snap} (the daemon writes it; this check "
              "never opens a writer slot)", file=sys.stderr)
        return 2
    tmp = Path(tempfile.mkdtemp(prefix="rmxrbs-"))
    try:
        copy = tmp / SNAPSHOT
        shutil.copy2(snap, copy)
        tracked, written, store_nodes = _snapshot_rows(copy)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    synced = {str(Path(p).resolve()): ls for p, ls in tracked if p}
    last_write = {str(Path(p).resolve()): ts for p, ts, _g in written if p}
    gmd_docs = {str(Path(p).resolve()) for p, _ts, g in written if p and g}
    if paths:
        candidates = [f for p in paths for f in _expand(p)]
    else:
        named = [Path(p) for p in sorted(set(synced) | gmd_docs) if Path(p).suffix in _GMD_EXT]
        candidates = [p for p in named if p.is_file()]
        gone = [p for p in named if not p.exists()]
    mem_files = [f for d in mem_dirs for f in _expand(d)]
    stale: list[Path] = []
    files: list[Path] = []
    for f in candidates:
        if not _is_gmd(f):
            continue
        ls = synced.get(str(f), last_write.get(str(f)))
        if ls is not None and f.stat().st_mtime > float(ls):
            stale.append(f)
            continue
        files.append(f)
    for f in gone:
        print(f"check-attr-rebuild: the store names a file that is gone from disk: {f}")
    for f in stale:
        print(f"check-attr-rebuild: stale in the store (edited after its last sync), skipped: "
              f"{f}")
    rebuilt = _rebuild(files, mem_files)
    scope = {str(f) for f in files} | {str(f) for f in mem_files}
    stored: dict = {}
    for name, path, meta in store_nodes:
        m = _meta(meta)
        if m.get("gmd_node") is not True or not path:
            continue
        key = (str(Path(path).resolve()), name)
        if key[0] in scope:
            stored.setdefault(key, []).append(m)
    diffs = 0
    compared = 0
    for key in sorted(set(rebuilt) | set(stored)):
        name = key[1]
        r = rebuilt.get(key)
        for s in stored.get(key) or [None]:
            compared += 1
            if r is None:
                print(f"[rebuild-parity] {name}: rebuild {{}} store {json.dumps(s, sort_keys=True)}"
                      f" (store-only node)")
                diffs += 1
                continue
            if s is None:
                print(f"[rebuild-parity] {name}: rebuild {json.dumps(r, sort_keys=True)} store {{}}"
                      f" (rebuild-only node)")
                diffs += 1
                continue
            if r != s:
                only_s = sorted(set(s) - set(r))
                only_r = sorted(set(r) - set(s))
                changed = sorted(k for k in set(r) & set(s) if r[k] != s[k])
                notes = []
                if only_s:
                    notes.append(f"store-only: {', '.join(only_s)}")
                if only_r:
                    notes.append(f"rebuild-only: {', '.join(only_r)}")
                if changed:
                    notes.append(f"differ: {', '.join(changed)}")
                rd = {k: r[k] for k in only_r + changed}
                sd = {k: s[k] for k in only_s + changed}
                print(f"[rebuild-parity] {name}: rebuild {json.dumps(rd, sort_keys=True)} store "
                      f"{json.dumps(sd, sort_keys=True)} ({'; '.join(notes)})")
                diffs += 1
    if compared == 0:
        print(f"rebuild-parity: compared none ({len(files) + len(mem_files)} GMD file(s) in "
              f"scope, {len(stale)} stale files skipped, {len(gone)} files gone): an empty "
              "scope is not clean")
        return 1
    print(f"rebuild-parity: {compared} nodes compared, {len(stale)} stale files skipped"
          + (f", {len(gone)} files gone" if gone else "")
          + (f", {diffs} difference(s)" if diffs else ""))
    return 1 if diffs or gone else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
