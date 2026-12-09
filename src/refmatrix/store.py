"""
DuckDB catalog + Pilosa-style bitmap fragments.

Mental model (mirrors Pilosa):
- Index    -> the whole .refmatrix/ directory
- Field    -> a linkage type (`mentions`, `calls`, ...)
- Row      -> a concept id
- Column   -> an entity id

One fragment per (partition, linkage), a row of the catalog's
`bitmap_fragments` table holding a single serialized BitMap64 with bit
positions packed as `(concept_id << 32) | entity_id`. Slicing a bitmap row
out is a range-mask intersection (Pilosa-style). The catalog is
.refmatrix/catalog.duckdb (or the rotation slot the `active` marker names)
and holds the id<->name maps, linkage metadata, the fragments, and the
entity_links shadow (kept in sync; used by SQL-side queries like
density/top-N where bitmap iteration would be the slow path).

One catalog backend since task S1 (2026-11-19): a store dir holding only the
legacy pre-DuckDB catalog file is refused (`refuse_legacy_catalog`).
"""
from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Iterator, TYPE_CHECKING

if TYPE_CHECKING:
    from refmatrix.vectors import LanceVectorStore

from pyroaring import BitMap, BitMap64

from refmatrix.backend import bulk_write
from refmatrix.edge_records import edge_event, edge_fields, resolve_legacy_kind

_CONCEPT_WORD_SPLIT_RE = re.compile(r"[\s_\-]+")

# THE definition of "this `.refmatrix/` dir is a store": it holds a file a WRITER may hold --
# a rotation slot (`catalog.A.duckdb` / `catalog.B.duckdb`, named by the `active` marker), the
# pre-rotation `catalog.duckdb` (`DuckDBBackend.db_filename`), or the legacy pre-DuckDB
# catalog file (the last name). Reader files (`catalog.read.duckdb`, `read_only.duckdb`) are
# copies of a writer's file and never make a store alone.
#
# The legacy name stays after task S1 (2026-11-19, R5): a dir holding only that file is still
# a store, so the generated hooks' gate passes it, the CLI resolves it, and
# `refuse_legacy_catalog` refuses it with one line instead of a hook silently skipping it.
#
# Named once here (bug-212, 2026-11-11) because two places need the same facts: the verb-layer
# reader refuses a replica that IS one of these files (`verbs._writer_catalog_files`), and the
# generated git hooks (`hooks._store_gate`) render this tuple into their shell gate. The hooks
# used to gate on `[ -d "$ROOT/.refmatrix" ]`, which passes in a fresh worktree or clone of a
# fleet repo that TRACKS `.refmatrix/CLAUDE.md` although no store exists there -- and the hook
# then ran `rmx sync` in that non-store dir, creating a store in it.
WRITER_CATALOG_FILES: tuple[str, ...] = (
    "catalog.A.duckdb", "catalog.B.duckdb", "catalog.duckdb", "catalog.db")

# bug-261 (2026-11-15, fixed 2026-12-09): a fleet repo whose own `.gitignore` lacks `.refmatrix/`
# (atlftpd; three more only on unmerged branches) leaves the live store untracked and NOT ignored,
# so a `git add -A` or `rmx save-state --commit` would commit the catalogs, the logs and the STM
# rings, which echo prompts. The repo's ignore rules cannot be relied on, so the store dir ignores
# itself: `rmx init` writes the file, and every daemon start and `install-hooks --apply` adds it
# to a store dir that lacks one. A file git already tracks stays tracked (git ignores only
# untracked files). Only a dir named `.refmatrix` gets one: `REFMATRIX_ROOT` may name any dir, a
# project's own top among them, where `*` would hide the whole project from git.
STORE_IGNORE_NAME = ".gitignore"
STORE_IGNORE_BODY = ("# written by refmatrix (bug-261): this store's catalogs, logs and STM rings"
                     " (prompt text) are never added to git\n*\n")


def ensure_store_gitignore(root: "Path | str") -> tuple[str, str]:
    """Make the store dir `root` ignore itself; returns `(state, line)`.

    `state` is `written` (the file made now), `present` (a file whose rules are exactly `*`),
    `differs` (a file with other rules: left as it is, the line says so), `failed` (it could
    not be read or written: the line says why) or `skipped` (not a `.refmatrix` dir, or no dir
    yet). `line` is empty for `present` and `skipped`; the caller prints or logs any other."""
    root = Path(root)
    if root.name != ".refmatrix" or not root.is_dir():
        return "skipped", ""
    g = root / STORE_IGNORE_NAME
    for _ in range(2):           # a second pass reads a file a concurrent start made first
        try:
            text = g.read_text(encoding="utf-8")
        except FileNotFoundError:
            text = None
        except (OSError, UnicodeDecodeError) as e:
            return "failed", (f"store gitignore: cannot read {g} ({type(e).__name__}: {e}); "
                              f"git may add this store's files (bug-261)")
        if text is not None:
            rules = [s for s in (ln.strip() for ln in text.splitlines())
                     if s and not s.startswith("#")]
            if rules == ["*"]:
                return "present", ""
            return "differs", (f"store gitignore: {g} differs from refmatrix's (`*`), left as "
                               f"it is; git may add this store's files (bug-261)")
        try:
            fd = os.open(str(g), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
        except FileExistsError:
            continue
        except OSError as e:
            return "failed", (f"store gitignore: cannot create {g} ({type(e).__name__}: {e}); "
                              f"git may add this store's files (bug-261)")
        try:
            os.write(fd, STORE_IGNORE_BODY.encode("utf-8"))
        except OSError as e:
            return "failed", (f"store gitignore: cannot write {g} ({type(e).__name__}: {e}); "
                              f"git may add this store's files (bug-261)")
        finally:
            os.close(fd)
        return "written", f"store gitignore: wrote {g} (`*`): git never adds this store's files"
    return "failed", f"store gitignore: {g} appeared and vanished twice; not checked (bug-261)"

# The last release that carries the catalog conversion command the legacy-catalog refusal
# names as its fix: `refmatrix.__version__` at task S1's base (1fadfb61), the release before
# S1 deleted the command with the second backend.
LAST_CONVERTING_RELEASE = "0.84.0"


class LegacyCatalogError(RuntimeError):
    """`refuse_legacy_catalog` refused a store dir whose only writer catalog is the legacy
    pre-DuckDB file. The message is the one refusal line every entry prints (the CLI as its
    `Error:` line, MCP as an `isError` reply, the daemon as its exit reason)."""


def refuse_legacy_catalog(root: "Path | str") -> None:
    """THE legacy-catalog check (task S1 R5, 2026-11-19, rulings L182 and L190): raise
    `LegacyCatalogError` when the store dir `root` holds `catalog.db` and none of the DuckDB
    writer files (`catalog.duckdb`, `catalog.A.duckdb`, `catalog.B.duckdb`). Reads two to four
    `stat`s; creates and changes nothing.

    Why: until S1 `backend.select_backend` autodetected that layout and opened it with the
    second backend, so a legacy root silently got the dead backend, and a zero-byte
    `catalog.db` was turned into a fresh catalog of it. S1 deleted that backend; opening such a
    dir as DuckDB instead would create an empty `catalog.duckdb` beside the user's data and
    answer every query with nothing. So the dir is refused, by name, with the fix.

    `catalog.db` beside any DuckDB writer file does not make the dir legacy (a store converted
    in place keeps the old file; a rotated store has no `catalog.duckdb`, only a slot).

    Called by `Store.__init__` (every opener, the daemon's included), by the CLI group before
    any command runs (`cli._refuse_legacy_root`: nothing is written and no daemon is spawned
    first), by the CLI's telemetry write (no `cli.log` under a refused root), and by the MCP
    root resolution (`mcp._resolve_root`: the call gets an error reply and the server keeps
    serving)."""
    root = Path(root)
    legacy = root / "catalog.db"
    if not legacy.exists():
        return
    if any((root / name).exists() for name in WRITER_CATALOG_FILES if name.endswith(".duckdb")):
        return
    raise LegacyCatalogError(
        f"{legacy}: legacy SQLite catalog, this rmx reads DuckDB only. Convert it with "
        f"refmatrix {LAST_CONVERTING_RELEASE} (rmx migrate-to-duckdb), or move it aside and "
        f"run rmx init")


# The repository-local variables `git rev-parse --local-env-vars` lists (git 2.x). A process a
# git hook started inherits the HOOK's repository through them (`GIT_DIR`, `GIT_INDEX_FILE`,
# ...); `git_tracked_catalogs` asks about the repository that CONTAINS the store, so it drops
# them and lets git discover that repository from the store's own path.
_GIT_LOCAL_ENV_VARS: tuple[str, ...] = (
    "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_CONFIG", "GIT_CONFIG_PARAMETERS",
    "GIT_CONFIG_COUNT", "GIT_OBJECT_DIRECTORY", "GIT_DIR", "GIT_WORK_TREE",
    "GIT_IMPLICIT_WORK_TREE", "GIT_GRAFT_FILE", "GIT_INDEX_FILE", "GIT_NO_REPLACE_OBJECTS",
    "GIT_REPLACE_REF_BASE", "GIT_PREFIX", "GIT_INTERNAL_SUPER_PREFIX", "GIT_SHALLOW_FILE",
    "GIT_COMMON_DIR")


class TrackedCatalogCheckError(RuntimeError):
    """Whether git tracks a store's catalog is UNKNOWN: `git ls-files` failed or timed out
    inside the repository that contains the store, or `git rev-parse` failed or timed out
    with a `.git` at or above the store dir. Callers treat unknown as tracked (fail closed)."""


class TrackedCatalogRefused(RuntimeError):
    """`refuse_tracked_catalog_open` refused to let this process open a store's catalog
    read-write: git tracks it, or whether git tracks it is unknown. The message is the one
    refusal line every in-process opener prints (the CLI as its `Error:` line, the verbs as
    a `VerbError`, MCP as an `isError` reply)."""


# Each git call of the tracked-catalog check is bounded (bug-212 r4, ch-bsd r2 m-3, ruling
# L72, 2026-11-13): a hanging git (a stuck mount, an fsmonitor) hung every in-process writer
# silently. A timeout is an unknown answer -> `TrackedCatalogCheckError` -> refused, loudly.
GIT_CHECK_TIMEOUT_S = 10


def _git_dir_at_or_above(root: Path) -> Path | None:
    """The first `.git` (a dir, or a worktree's `.git` file) at `root` or any parent, else
    None. Only "no `.git` anywhere up" makes a failed `rev-parse` mean "not a repository"."""
    for d in (root, *root.parents):
        if (d / ".git").exists():
            return d / ".git"
    return None


def _run_git_check(args: list[str], *, root: Path, env: dict) -> "subprocess.CompletedProcess":
    """One bounded git call of the tracked-catalog check; a timeout raises
    `TrackedCatalogCheckError` naming the call and the bound."""
    import subprocess
    try:
        return subprocess.run(["git", "-C", str(root), *args], env=env, capture_output=True,
                              text=True, timeout=GIT_CHECK_TIMEOUT_S)
    except subprocess.TimeoutExpired as exc:
        raise TrackedCatalogCheckError(
            f"cannot tell whether git tracks the catalog under {root}: git {args[0]} timed "
            f"out after {GIT_CHECK_TIMEOUT_S}s") from exc


def git_tracked_catalogs(root: Path) -> list[str]:
    """The `WRITER_CATALOG_FILES` directly under the dir `root` that git TRACKS, in that
    tuple's order; `[]` when none is, when no `.git` exists at or above `root`, or when git is
    not installed.

    (A `names` parameter let the catalog conversion command ask about the one file it
    replaced, bug-212 r7, L102; task S1, 2026-11-19, deleted that command, its only caller.)

    Why (bug-212 r1, lead decision a2, 2026-11-13): fleet repos (cliquet, atldb,
    prep_prolific) commit their catalog files. The generated git hooks' gate lets a stale
    daemon socket through (it cannot tell live from stale), and the CLI then fell to an
    in-process sync that wrote the committed binary -- the b-1 incident behind the new gate.
    So every in-process opener asks git first (`refuse_tracked_catalog_open`).

    "Not in a repository" and "git not installed" answer `[]`: nothing commits the file then,
    and a store outside any repo must keep its in-process writes. Everything else that leaves
    the answer unknown raises `TrackedCatalogCheckError` (fail closed, never "untracked"):
    a failed `ls-files`; a failed `rev-parse` while a `.git` exists at or above `root` (r4,
    ch-bsd r2 m-4: a corrupt `.git/HEAD` read as "not a repository" let the write through);
    and either call running past `GIT_CHECK_TIMEOUT_S` (r4, m-3). Both calls run without the
    caller's repository-local `GIT_*` variables (`_GIT_LOCAL_ENV_VARS`), so a hook's
    repository cannot answer for the store's."""
    import shutil

    root = Path(root)
    if shutil.which("git") is None or not root.is_dir():
        return []
    env = {k: v for k, v in os.environ.items() if k not in _GIT_LOCAL_ENV_VARS}
    inside = _run_git_check(["rev-parse", "--is-inside-work-tree"], root=root, env=env)
    if inside.returncode != 0:
        dotgit = _git_dir_at_or_above(root.resolve())
        if dotgit is None:
            return []
        said = " ".join(ln.strip() for ln in inside.stderr.splitlines() if ln.strip())
        raise TrackedCatalogCheckError(
            f"cannot tell whether git tracks the catalog under {root}: git rev-parse exited "
            f"{inside.returncode} although {dotgit} exists: {said or '(git printed nothing)'}")
    if inside.stdout.strip() != "true":
        return []
    names = WRITER_CATALOG_FILES
    ls = _run_git_check(["ls-files", "-z", "--", *names], root=root, env=env)
    if ls.returncode != 0:
        said = " ".join(ln.strip() for ln in ls.stderr.splitlines() if ln.strip())
        raise TrackedCatalogCheckError(
            f"cannot tell whether git tracks the catalog under {root}: git ls-files exited "
            f"{ls.returncode}: {said or '(git printed nothing)'}")
    listed = {Path(p).name for p in ls.stdout.split("\0") if p}
    return [name for name in names if name in listed]


def refuse_tracked_catalog_open(root: Path, target: Path) -> None:
    """THE tracked-catalog check: raise `TrackedCatalogRefused` -- one line, `refusing to open
    <target> read-write in-process: ...`, naming both remedies -- when git tracks a writer
    catalog of the store `root`, or when whether it does is unknown. `target` is the file the
    caller is about to open read-write (its resolved `db_path`).

    Why one store-level function (bug-212 r4, ch-bsd r2 b-1, ruling L72, 2026-11-13): r2 put
    the refusal in `cli._store_rw()` as "the one in-process write control point". It was not:
    `verbs.local_write` (every no-daemon verb write) was a second, and five sites hand-rolled
    `Store(root)` read-write (`cli.init`, `cli.partition_drop`, `mcp._t_memory_add`,
    `handoff._promote_digest`, `verbs.change_subject`). Each wrote a committed catalog. Now
    both openers call this, the five route through `local_write`, and an AST census test
    fails on a read-write `Store(` outside its allowlist.

    The wording says "open", never "write", and the tail stays neutral (r3 + r4 m-1): a READ
    that finds no reader file falls to `cli._store_rw()` and gets this same line."""
    remedy = "start the daemon (rmx daemon start) so the daemon opens it instead"
    try:
        tracked = git_tracked_catalogs(root)
    except TrackedCatalogCheckError as exc:
        raise TrackedCatalogRefused(
            f"refusing to open {target} read-write in-process: {exc}; untrack the catalog "
            f"(git rm --cached) if git tracks it, or {remedy}") from exc
    if not tracked:
        return
    raise TrackedCatalogRefused(
        f"refusing to open {target} read-write in-process: git tracks this store's catalog "
        f"({', '.join(tracked)}), and opening it read-write would modify a committed file. "
        f"Untrack it (git rm --cached .refmatrix/catalog*, then ignore .refmatrix/ catalog "
        f"files), or {remedy}")


def _canonical_for_kind(kind: str, name: str) -> str | None:
    """Compute the canonical_name column value for an entities row.

    Concept entities get the full identifier-aware canonical form (lowercase
    underscore split on whitespace/_/-/camelCase/PascalCase-w-acronym/digit-
    boundary). Doc/code entities get NULL — their literal name is the only
    addressable form and canonicalization would collide unrelated paths."""
    if kind != "concept":
        return None
    from refmatrix.identifier import canonicalize_name
    return canonicalize_name(name)


# `bulk_upsert_entity`'s one upsert (bug-178, 2026-11-09): the column list, Arrow types and
# conflict clause of its one set-based statement, named once.
_ENTITY_UPSERT_COLS = (
    "partition_id, kind, name, path, tldr, meta, created_at, updated_at, "
    "protected, canonical_name")
_ENTITY_UPSERT_TYPES = {
    "partition_id": "int64", "kind": "string", "name": "string", "path": "string",
    "tldr": "string", "meta": "string", "created_at": "float64",
    "updated_at": "float64", "protected": "int64", "canonical_name": "string",
}
_ENTITY_UPSERT_CONFLICT = (
    "ON CONFLICT(partition_id, kind, name) DO UPDATE SET "
    "path = COALESCE(excluded.path, entities.path), "
    "tldr = COALESCE(excluded.tldr, entities.tldr), "
    "meta = COALESCE(excluded.meta, entities.meta), "
    "updated_at = CASE WHEN "
    "  (excluded.path IS NOT NULL AND (entities.path IS NULL OR entities.path <> excluded.path)) "
    "OR (excluded.tldr IS NOT NULL AND (entities.tldr IS NULL OR entities.tldr <> excluded.tldr)) "
    "OR (excluded.meta IS NOT NULL AND (entities.meta IS NULL OR entities.meta <> excluded.meta)) "
    "OR (entities.canonical_name IS NULL AND excluded.canonical_name IS NOT NULL) "
    "THEN excluded.updated_at ELSE entities.updated_at END, "
    "protected = GREATEST(entities.protected, excluded.protected), "
    "canonical_name = COALESCE(entities.canonical_name, excluded.canonical_name)")


class _ReplaceScope:
    """One open `Store.replacing_links(keys)` scope (task 33.1 D3, bug-517): the keys a
    re-derive would have cleared, and the weight each re-written key would carry on a row that
    did not exist. `cleared` is set at exit: the `unlink` events its one `unlink_many` logged
    (the meaning `links_cleared` keeps)."""

    __slots__ = ("keys", "written", "cleared")

    def __init__(self, keys: "set[tuple[str, int, int]]"):
        self.keys = keys
        self.written: "dict[tuple[str, int, int], float | None]" = {}
        self.cleared = 0

    def record(self, key: "tuple[str, int, int]", weight: "float | None", rule: str) -> None:
        """The write sequence's weight on a fresh row: the first write inserts its weight; a
        later one applies its mode's rule (`last`: last non-NULL, as `link()` and
        `bulk_link(update_weight=True)`; `first`: first wins, as `bulk_link`'s default and
        `link_many`)."""
        if key not in self.written:
            self.written[key] = weight
        elif rule == "last" and weight is not None:
            self.written[key] = weight


_CONTENT_COLS = ("path", "tldr", "meta", "canonical_name")
# A key absent from a keyed read (task 33.1 D3): not the same as a stored NULL weight.
_MISSING = object()
_UPDATE_TYPES = {"id": "int64", "path": "string", "tldr": "string", "meta": "string",
                 "protected": "int64", "canonical_name": "string", "updated_at": "float64"}


def _classify_entity_rows(con, pid: int, rows: "list[tuple]") -> "tuple[list, list, list]":
    """Sort upsert payload rows `(partition_id, kind, name, path, tldr, meta_json, created_at,
    updated_at, protected, canonical_name)` against the stored rows of the bound partition by
    `_ENTITY_UPSERT_CONFLICT`'s own rules, which stay the definition (task 33.1 D1, bug-515):

    - unchanged: every non-NULL input of path / tldr / meta (its `json.dumps` text) equals the
      stored value, `protected` does not rise and `canonical_name` does not fill a NULL;
    - changed: anything else on a stored key, with the set of columns that change;
    - new: no stored row under `(partition_id, kind, name)`.

    One keyed read for the whole batch (a point read for one row). Returns `(new, changed,
    unchanged)`: `new` the payload rows; `changed` `(row, cols, id, has_concepts_row)`;
    `unchanged` `(row, id, has_concepts_row)`. A conflict clause that rewrites an indexed
    column deletes and re-inserts the row and draws a sequence id even when every value is
    equal (17.0 M row slots for 211,244 live rows), so the upserts write only `new` and
    `changed`, and `changed` only its own columns."""
    if not rows:
        return [], [], []
    cols = ("SELECT e.kind, e.name, e.id, e.path, e.tldr, e.meta, e.protected, "
            "e.canonical_name, c.id IS NOT NULL FROM entities e "
            "LEFT JOIN concepts c ON c.id = e.id ")
    if len(rows) == 1:
        got = con.execute(cols + "WHERE e.partition_id = ? AND e.kind = ? AND e.name = ?",
                          (pid, rows[0][1], rows[0][2])).fetchall()
    else:
        import pyarrow as pa
        ktbl = pa.table({
            "kind": pa.array([r[1] for r in rows], type=pa.string()),
            "name": pa.array([r[2] for r in rows], type=pa.string()),
        })
        con._duck.register("_rmx_classify_keys", ktbl)
        try:
            got = con._duck.execute(
                cols + "JOIN _rmx_classify_keys k ON e.kind = k.kind AND e.name = k.name "
                "WHERE e.partition_id = ?", [pid]).fetchall()
        finally:
            con._duck.unregister("_rmx_classify_keys")
    stored = {(r[0], r[1]): tuple(r)[2:] for r in got}
    new: list = []
    changed: list = []
    unchanged: list = []
    for r in rows:
        st = stored.get((r[1], r[2]))
        if st is None:
            new.append(r)
            continue
        eid, path, tldr, meta, prot, canon, has_c = st
        diff = set()
        for col, val, cur in (("path", r[3], path), ("tldr", r[4], tldr), ("meta", r[5], meta)):
            if val is not None and val != cur:
                diff.add(col)
        if int(r[8] or 0) > int(prot or 0):
            diff.add("protected")
        if canon is None and r[9] is not None:
            diff.add("canonical_name")
        if diff:
            changed.append((r, frozenset(diff), int(eid), bool(has_c)))
        else:
            unchanged.append((r, int(eid), bool(has_c)))
    return new, changed, unchanged


def _write_changed_entities(con, changed: "list") -> None:
    """One UPDATE per changed-column set, setting only those columns (task 33.1 D1), plus
    `updated_at` when a content column changes (path, tldr, meta or a first canonical_name:
    today's rule), so a `tldr` or `meta` change touches no indexed column."""
    groups: "dict[frozenset, list]" = {}
    for r, diff, eid, _c in changed:
        groups.setdefault(diff, []).append((r, eid))
    idx = {"path": 3, "tldr": 4, "meta": 5, "protected": 8, "canonical_name": 9}
    for diff, items in groups.items():
        names = sorted(diff)
        if diff & set(_CONTENT_COLS):
            names.append("updated_at")
            idx_u = 7
        else:
            idx_u = None
        payload = [(eid, *[(r[idx_u] if n == "updated_at" else r[idx[n]]) for n in names])
                   for r, eid in items]
        if len(payload) == 1:
            con.execute(
                f"UPDATE entities SET {', '.join(f'{n} = ?' for n in names)} WHERE id = ?",
                (*payload[0][1:], payload[0][0]))
            continue
        bulk_write(
            con,
            f"UPDATE entities SET {', '.join(f'{n} = v.{n}' for n in names)} "
            "FROM {view} v WHERE entities.id = v.id",
            ["id", *names], payload,
            types={k: _UPDATE_TYPES[k] for k in ("id", *names)},
            view="_rmx_entity_changes",
        )


def _collapse_entity_payload(payload: "list[tuple]") -> "tuple[list[tuple], list[tuple]]":
    """Collapse `bulk_upsert_entity` payload rows sharing a (partition, kind,
    name) key into the ONE row whose upsert leaves what the row-by-row
    sequence (HEAD's DuckDB executemany fallback, before bug-178) left.

    DuckDB refuses two rows for one key inside a single `ON CONFLICT DO
    UPDATE`, so the set-based path needs one row per key. Per key, in input
    order: path / tldr / meta — the LAST non-NULL wins (each step was
    `COALESCE(excluded, entities)`); protected — the max (`GREATEST`
    ratchet); canonical_name — the FIRST non-NULL (`COALESCE(entities,
    excluded)`); created_at — the first; updated_at — the max. Order of first
    occurrence is kept (sequence values are drawn in the same order).

    `updated_at` is the one column the collapsed row cannot reproduce alone:
    the sequence bumps it whenever ANY step changes a field, and a key whose
    batch carries two DIFFERENT non-NULL values for one field always has such
    a step, even if the final value equals the stored one. Those keys are
    returned as `touch` rows `(partition_id, kind, name, updated_at)` to set
    explicitly. A key whose non-NULL values agree per field changes in the
    sequence exactly when the collapsed row differs from the stored row — the
    upsert's own CASE decides it identically."""
    merged: "dict[tuple, list]" = {}
    distinct: "dict[tuple, list[set]]" = {}
    for p in payload:
        key = (p[0], p[1], p[2])
        cur = merged.get(key)
        if cur is None:
            merged[key] = list(p)
            distinct[key] = [{p[i]} if p[i] is not None else set() for i in (3, 4, 5)]
            continue
        for j, i in enumerate((3, 4, 5)):          # path, tldr, meta
            if p[i] is not None:
                cur[i] = p[i]
                distinct[key][j].add(p[i])
        cur[7] = max(cur[7], p[7])                   # updated_at
        cur[8] = max(cur[8], p[8])                   # protected ratchet
        if cur[9] is None:                           # first canonical_name
            cur[9] = p[9]
    rows = [tuple(v) for v in merged.values()]
    touch = [(k[0], k[1], k[2], merged[k][7]) for k, sets in distinct.items()
             if any(len(s) > 1 for s in sets)]
    return rows, touch


def _snapshot_ident(path: "Path") -> "tuple[int, int, int] | None":
    """(inode, mtime_ns, size) of the daemon's `catalog.read.duckdb` snapshot,
    or None for any other file. The snapshot is replaced by rename on every
    snapshot, so this names exactly one frozen catalog: the adjacency cache's
    freshness key for a reader of it (`pagerank._adj_freshness`, bug-499)."""
    try:
        if Path(path).name != "catalog.read.duckdb":
            return None
        st = Path(path).stat()
        return (st.st_ino, st.st_mtime_ns, st.st_size)
    except OSError:
        return None


def _env_f(name: str, default: float = 0.0) -> float:
    try:
        return float(os.environ.get(name) or default)
    except ValueError:
        return default


def _term_boost_linkages() -> "dict[str, float]":
    """Structural linkages that add `boost * idf` to a term's contribution.

    All default 0.0 — off. `titles` and `lead` only exist in a store ingested
    with `RMX_SPLIT_TITLE_LINKS` / `RMX_LEAD_TERMS`, so a boost is a no-op on
    a store that predates them; a missing linkage is skipped silently."""
    return {
        # Measured neutral: the fabricated `tf=2.0` it replaces was not doing
        # much either way, and re-adding the boost properly did not recover a
        # gain because there was none to recover.
        "titles": _env_f("RMX_BOOST_TITLES", 0.0),
        # Measured, replicated on held-out questions, and ON by default.
        # Retuned 0.5 -> 0.25 on the post-0.49.1 CLEAN stores, where three
        # views converge on 0.25: MemAware context (MRR 0.153 off -> 0.188,
        # hit@20 0.478 at 0.25 vs 0.433 at 0.5), the cliquedb merge-arm
        # paired sweep (net +51, dMRR +0.124, on a 0.25-1.0 plateau), and
        # the deliberately anti-lead lines construction (queries sampled
        # from NON-lead body lines), which is neutral at 0.25 and degrades
        # monotonically above it (-36 at 0.5, -40 at 2.0). The old 0.5 was
        # tuned on stores whose bodies were largely termless, where lead
        # terms stood in for missing content. A store without a `lead`
        # linkage ignores this silently, so it is safe to leave on
        # everywhere.
        "lead": _env_f("RMX_BOOST_LEAD", 0.25),
        # NOTE: `coref` is deliberately NOT in this dict. These boosts only
        # reorder entities already retrieved through `mentions`, and a
        # within-doc antecedent always has an organic mention -- measured
        # byte-identical output at boost 1.0. Cross-doc coref exists to grow
        # REACH, so RMX_BOOST_COREF gates a postings source inside
        # content_rank instead (see the coref-postings block there).
    }


def _doc_prior_weights() -> "dict[str, float]":
    """Per-DOCUMENT multipliers, all default 0.0 (off).

    `depth`     — heading level. `ingest_gmd` already records `"level"` in the
                  entity meta and nothing has ever ranked with it, so an H1
                  section and an H4 subsection score identically today.
    `protected` — a human pinned this concept. Currently consulted only by
                  vacuum and prune-noise; never by ranking.
    `rel`       — count of typed (non-`mentions`) edges. Author-asserted
                  relations drive graph walks but contribute nothing to term
                  ranking."""
    return {
        "depth": _env_f("RMX_PRIOR_DEPTH"),
        "protected": _env_f("RMX_PRIOR_PROTECTED"),
        "rel": _env_f("RMX_PRIOR_REL"),
    }


def _expand_cfg() -> "tuple[int, str, int]":
    """`(hops, mode, seeds)` for typed-edge candidate expansion. Hops 0 = off.

    `mode` is how a graph-reached candidate joins the lexical ranking:

    `rrf` (default) fuses the two as RANKED LISTS via `query.fuse_rrf`, which
    is scale-free. `decay` multiplies the parent's BM25 score by a constant.
    The decay form is kept only for comparison, and it is the wrong model: a
    BM25 score means "contains these terms with this tf/idf profile" while a
    propagated score means "is linked to something that does". Those are
    incommensurate, and a constant that makes one comparable to the other is
    the same category error as storing a `2.0` importance in a term-frequency
    column. Measured, the constant did not place candidates thoughtfully — it
    placed them at ranks 32-78, outside the window entirely, for every value
    tried.

    MEASURED AND REJECTED; kept behind the flag as a documented negative.

    The motivation was sound: on cliquedb known-item retrieval the baseline is
    hit@1 0.447 against hit@20 0.537, and a full-pool diagnostic showed 0% of
    failures are ranking failures — when the gold document is retrieved at all
    it is always inside the top 20, and 44% of queries never retrieve it. Only
    something that ADDS candidates can move that, which a walk does.

    It does not work. hit@20 is 0.5367 in EVERY arm — both scoring models, one
    and two hops, ten and twenty seeds. Under `decay` the candidates never
    entered the window (ranks 32-78), so that null said nothing. Under `rrf`
    they entered hard enough to take hit@1 from 0.447 to 0.143, and recall
    STILL did not move. The walk is not under-scored; it reaches the wrong
    documents. Being reachable by a typed edge from SOMEWHERE in the graph
    (343 of 563 zero-term docs are) is not the same as being reachable from
    the documents a given query actually retrieves.

    Distinct from `enrich`'s rejected degree-2 walk, which was 5x worse: that
    one traversed the concept<->entity `mentions` graph, where hop 2 from any
    hub concept is most of the corpus. This walks TYPED edges only (`amends`,
    `depends-on`, `part-of`, `derives-from`, ...), which are sparse and
    curated — measured fan-out 4.65 on cliquedb, against `mentions`' thousands.
    `same_as` is excluded: it is variant aliasing, not a relation.
    """
    return (int(_env_f("RMX_EXPAND_HOPS", 0.0)),
            (os.environ.get("RMX_EXPAND_MODE") or "rrf").strip().lower(),
            int(_env_f("RMX_EXPAND_SEEDS", 10.0)))


def _null_tf_fn():
    """How a NULL `mentions.weight` becomes a tf for BM25.

    `zero` (default) is the shipped behaviour, `float(w or 0.0)` — and it is an
    asymmetry: the edge scores NOTHING in BM25, but `concept_df` is a COUNT(*)
    that still counts it and `_mentions_doclen` is a SUM that does not. So a
    NULL-weight edge (tags, 4451 rows on the MemAware store) purely depresses
    its own concept's idf while contributing no score. A penalty for existing.

    `one` treats it as a single occurrence, which is what the edge's existence
    actually asserts: the concept was attached to the document at least once.
    `RMX_NULL_TF=one` selects it.

    As of the tag fix in `ingest_gmd`, freshly ingested tags carry tf=1.0 at
    the WRITE side, so this read-side knob only matters for rows written before
    that change. Fixing the stored value is preferable to reinterpreting it:
    the column then means one thing."""
    import os as _os
    if (_os.environ.get("RMX_NULL_TF") or "zero").strip().lower() == "one":
        return lambda w: (1.0 if w is None else float(w))
    return lambda w: float(w or 0.0)


def _concept_variants(name: str) -> tuple[str, list[str]]:
    """For a multi-word concept name, return (canonical, alias_variants).

    Canonical is the underscore form. Aliases are the space and dash forms
    that differ from canonical. Single-token names return (name, []).
    """
    stripped = name.strip()
    # `phrase/a_b` keys are generated pair identities, not identifiers anyone
    # types, so there is no spelling of them to alias. Expanding them anyway
    # wrote three rows and two `same_as` links per pair -- and the alias rows
    # carry no `mentions`, so they are pure bloat in the concept table and in
    # the df statistics the noise pruner reads.
    if stripped.startswith("phrase/"):
        return stripped, []
    parts = [p for p in _CONCEPT_WORD_SPLIT_RE.split(stripped) if p]
    if len(parts) < 2:
        return stripped, []
    canonical = "_".join(parts)
    variants: list[str] = []
    for v in (" ".join(parts), "-".join(parts)):
        if v != canonical and v not in variants:
            variants.append(v)
    return canonical, variants

# Packing: concept_id occupies the high 32 bits, entity_id the low 32. Both
# come from the same `entities.id` autoincrement so they share a counter; 32
# bits each gives ~4B headroom on each side, well past anything realistic.
_CONCEPT_SHIFT = 32
_ENTITY_MASK = (1 << 32) - 1

def remap_fragment(bm: "BitMap64", id_map: "dict[int, int]") -> "tuple[BitMap64, int]":
    """`bm` with `id_map` (old entity id -> new) applied to BOTH halves of every
    packed (concept, entity) bit; returns `(remapped, bits_changed)`. THE kernel
    for moving fragment bits with their entities: `Store.repair_fragments(id_map=)`
    (merge_partition's collisions) and `replica_merge` step 12 (B-only rows after
    B's ids were remapped, bug-216 remedy B2b) both call it."""
    from pyroaring import BitMap64 as _BM
    out = _BM()
    changed = 0
    for bit in bm:
        c, e = bit >> _CONCEPT_SHIFT, bit & _ENTITY_MASK
        nb = (id_map.get(c, c) << _CONCEPT_SHIFT) | id_map.get(e, e)
        changed += nb != bit
        out.add(nb)
    return out, changed


# Append-only fact log. Source-of-truth-in-progress: every mutation also
# writes a JSON line to .refmatrix/facts.log unless RMX_LOG=0. The log is
# keyed by names (not auto-IDs), so two branches that ingest disjoint
# material can be merged with a plain text-line merge and rebuilt via
# rebuild_index_from_log(). The catalog and fragments stay authoritative for
# reads; phase-2 will flip that.
LOG_FILENAME = "facts.log"
# task 24.2 R8: idempotency keys (rows and the host's pending markers) are kept 7 days; the
# mod's outbox drops an entry older than 3 days (24.5 d10), so no replay outlives its key.
IDEMPOTENCY_RETENTION_S = 7 * 86400.0


def _json_obj(text: "str | None") -> "dict | None":
    """A recorded `result_json` back to its dict (a rebuild replays the key with its answer)."""
    if not text:
        return None
    try:
        out = json.loads(text)
    except (TypeError, ValueError):
        return None
    return out if isinstance(out, dict) else {"result": out}


def _log_enabled() -> bool:
    return os.environ.get("RMX_LOG", "1") not in ("0", "false", "False")


# ---- the transaction's event spool (task 33.1 D4, bug-248) --------------------------------
#
# Inside the outermost `Store.transaction()` the events go to `facts.log.txn` beside the log,
# never to facts.log: a ROLLBACK removes the spool, so a replay never brings back rows the
# catalog did not commit (bug-248: the C2 hook-writes drain retried a rolled-back entry each
# tick and logged its `memory_content` each time). At COMMIT the spool is renamed
# `facts.log.txn.committed.<size>` (`<size>` = the log's size before the append: the one rename
# commits it, and the spool's bytes stay exactly the lines appended; red-331 A1), appended to
# facts.log and removed. A writer's open recovers what a crash left (`_recover_log_spools`).
TXN_SPOOL_NAME = LOG_FILENAME + ".txn"
TXN_COMMITTED_PREFIX = TXN_SPOOL_NAME + ".committed."
TXN_REFUSED_PREFIX = TXN_SPOOL_NAME + ".refused-"
# Spool paths a live Store of THIS process is writing or publishing: a second writer Store
# opened on the same root (`link_canon`'s same-process connection) must not take them for a
# crash's leftovers.
_ACTIVE_SPOOLS: "set[str]" = set()


class LogBehindError(OSError):
    """A transaction COMMITTED, and appending its events to facts.log then failed (task 33.1
    D4). `committed` is always True: the caller must not retry or reject what it applied. The
    events wait in `facts.log.txn.committed.<size>`: this Store appends them, in order, before
    its next facts.log append (bsd-331 S1), and a writer's open appends any still left; until
    then the log is behind the catalog."""

    committed = True

    def __init__(self, spool: "Path", cause: BaseException):
        super().__init__(f"facts.log append failed after COMMIT ({cause!r}); the events wait "
                         f"in {spool.name} for the next facts.log append or writer open")
        self.spool = spool
        self.cause = cause


def _spool_say(msg: str) -> None:
    import sys
    print(f"[rmx] {msg}", file=sys.stderr)


def _refuse_spool(spool: "Path", why: str) -> "Path":
    dest = spool.with_name(f"{TXN_REFUSED_PREFIX}{time.time_ns()}")
    spool.rename(dest)
    _spool_say(f"{spool.name} refused ({why}): nothing cut or appended; kept as {dest.name} "
               f"for the lead (the catalog holds its rows; the next compact-log writes their "
               f"events)")
    return dest


def _recover_log_spools(root: "Path") -> "dict[str, int]":
    """At a writer's open: remove a leftover plain spool (its transaction never committed) and
    recover each leftover `.committed.<size>` one so every committed event is in the log once
    (task 33.1 D4 point 1). The log at the recorded size: the spool is appended whole. Larger:
    the bytes past the size are compared with the spool's first bytes BEFORE anything is cut;
    a prefix (a partial append of this spool) is cut back and the spool appended whole; not a
    prefix, or a log smaller than the size, refuses it (renamed `.refused-<ts>`, said on
    stderr and in `rmx daemon status`). Each recovery is one stderr line."""
    out = {"removed": 0, "appended": 0, "refused": 0}
    log = Path(root) / LOG_FILENAME
    try:
        names = [p for p in Path(root).iterdir() if p.name.startswith(TXN_SPOOL_NAME)]
    except FileNotFoundError:
        return out
    committed: "list[tuple[int, Path]]" = []
    for p in names:
        if str(p) in _ACTIVE_SPOOLS or p.name.startswith(TXN_REFUSED_PREFIX):
            continue
        if p.name.startswith(TXN_COMMITTED_PREFIX):
            tail = p.name[len(TXN_COMMITTED_PREFIX):]
            if not tail.isdigit():
                _refuse_spool(p, "its name holds no log size")
                out["refused"] += 1
                continue
            committed.append((int(tail), p))
            continue
        if p.name == TXN_SPOOL_NAME or p.name.startswith(TXN_SPOOL_NAME + "-"):
            p.unlink()
            _spool_say(f"{p.name} removed at the writer's open: its transaction never "
                       f"committed")
            out["removed"] += 1
    for size, p in sorted(committed):
        out[_publish_committed_spool(log, size, p, "at the writer's open")] += 1
    return out


def _publish_committed_spool(log: "Path", size: int, p: "Path", when: str) -> str:
    """Append one `.committed.<size>` spool to facts.log once (task 33.1 D4 point 1): the log
    at the recorded size, appended whole; larger, the bytes past `size` compared with the
    spool's first bytes BEFORE anything is cut (a prefix is cut back, then appended whole);
    else, or smaller, refused. Returns "appended" or "refused"; a failed write raises (the
    spool stays). Shared by the writer's open and a live Store's catch-up (bsd-331 S1)."""
    data = p.read_bytes()
    cur = log.stat().st_size if log.exists() else 0
    if cur < size:
        _refuse_spool(p, f"facts.log is {cur} bytes, smaller than the recorded {size}")
        return "refused"
    if cur > size:
        with open(log, "rb") as fh:
            fh.seek(size)
            tail = fh.read()
        if not data.startswith(tail):
            _refuse_spool(p, f"the {cur - size} bytes past {size} are not its prefix")
            return "refused"
        with open(log, "r+b") as fh:
            fh.truncate(size)
    with open(log, "ab") as fh:
        fh.write(data)
    p.unlink()
    _spool_say(f"{p.name} appended {when} ({len(data)} bytes"
               + (f", a partial append of {cur - size} cut first" if cur > size else "")
               + ")")
    return "appended"


def refused_log_spools(root: "Path") -> "list[str]":
    """Names of the refused spools under `root`, for `rmx daemon status` (task 33.1 D4)."""
    try:
        return sorted(p.name for p in Path(root).iterdir()
                      if p.name.startswith(TXN_REFUSED_PREFIX))
    except FileNotFoundError:
        return []

# A single .refmatrix/ root can host multiple named partitions so several agents
# can write to a shared store without colliding on (kind, name). Each entity
# carries a partition_id; its fragments are `bitmap_fragments` rows keyed by partition_id.


def default_partition_name(root: "Path") -> str:
    """The default partition for an unconfigured store or CLI invocation:
    the project name (basename of the directory that holds `.refmatrix/`).

    This is THE default — there is no separate baked-in partition. An
    explicit `partition=` argument or the `RMX_PARTITION` env var override
    it; env vars are overrides only, never required to reach the default.
    Store() and the CLI both resolve through here, so the same root always
    maps to the same partition regardless of which layer opens it.

    The user-level global store (`~/.refmatrix`, the hub home) is the one
    exception — it maps to the partition "global" rather than its parent dir
    name, so a bare `rmx` command falling back to it reads/writes the global
    behavior memories."""
    p = Path(root).resolve()
    try:
        from refmatrix.taxonomy import user_home
        if p == user_home().resolve():
            return "global"
    except Exception:
        pass
    return p.parent.name or "default"

# A path-less concept -> the doc/memory whose GMD id is the concept's name
# (bug-216 R7, 2026-11-13). Registered on first use (`Store.link_denotes`), so a
# store that never had a misbound concept never carries the type.
DENOTES = "denotes"
# Linkages whose concept side is a TERM -- the concept occurs in the entity's
# text or heading, it is not a relation the author asserted. The zero-cost
# `denotes` hop never carries these (bug-216 remedy M2, ruling L81,
# 2026-11-13): PageRank's fold, `build_context`'s one-hop walk and
# `QueryEngine.neighbors` all read this ONE set. Without it the term concept
# `claude` (808 mentions) denoting CLAUDE.md made every doc that says "Claude"
# in prose a neighbour of CLAUDE.md. G30 decides whether a term hop ever
# crosses; until then none does.
DENOTES_TERM_LINKAGES = frozenset({"mentions", "titles", "aliases", "lead", "coref"})

DEFAULT_LINKAGES = [
    ("mentions",     1, None, "entity mentions concept"),
    ("defines",      1, None, "entity defines / declares concept"),
    ("calls",        1, None, "entity (function) calls concept (function)"),
    ("called_by",    1, "calls", "inverse of calls"),
    ("imports",      1, None, "entity imports module/concept"),
    ("is_a",         1, None, "concept is a subtype of concept"),
    ("related-to",   0, None, "undirected association"),
    # Provenance: a plan / spec / issue entity specifies a concept that some
    # downstream code is meant to realize. Lets queries trace "what produced
    # this class?" back through the spec that drove it.
    ("specifies",    1, None, "plan/spec entity specifies concept"),
    ("specified_by", 1, "specifies", "inverse of specifies"),
    # Cross-partition canonicalization: a per-partition concept points at a
    # canonical concept (typically in a 'canon' partition) so queries in one
    # repo's partition can find sibling concepts in another repo's partition
    # via the canon hub. Stored in entity_links (partition-blind) so traversal
    # works without enumerating partitions.
    ("same_as",      0, None, "concept is the same as a canonical concept"),
    # Reinforcement semantics for the intuition memory layer (ADR-0001).
    # Weighted: + reinforces / − contradicts feeds the signed-reinforcement
    # scoring signal. recalls / informs carry zero default weight but mark
    # provenance edges between memories and concepts.
    ("reinforces",   1, None, "memory amplifies confidence in a concept"),
    ("contradicts",  1, None, "memory undermines confidence in a concept"),
    ("recalls",      1, None, "memory references / recalls a concept"),
    ("informs",      1, None, "memory provides context informing a concept"),
]


# Verb canonicalization. The graph mixes two naming conventions: GMD/memory
# `rel:` edges are kebab-case (the regex only admits `[a-z0-9-]`), while the
# seeded defaults + code emitters (ADR ingest, graphify map) historically used
# snake_case for the same relations. Where both forms denote the SAME relation
# they would otherwise live under two `linkage_types` ids — a split-brain that
# makes `related-to:x` miss the `related_to` edges and vice versa. This map
# folds each known snake twin to its kebab canonical at every verb choke point
# (link/query/bitmap-key), so no emitter can re-split. Snake verbs WITHOUT a
# kebab twin (`same_as`, `is_a`, `called_by`, `similar_to`, `shares_data_with`,
# `specified_by`) are intentional distinct relations and are NOT remapped.
_VERB_ALIASES = {
    "related_to": "related-to",
}


def is_memory_only_root(root: "Path") -> bool:
    """True when `root` is the user-level global store (`~/.refmatrix`).

    That store holds cross-project memories ONLY — it must never track
    filesystem code/doc paths (a historical $HOME ingest filled it with
    ~/Library cache churn and a perpetual stale count). Both the daemon ops
    and the direct in-process ingest/sync paths consult this predicate, so
    the class of bug is refused structurally on every route, not by
    convention."""
    return Path(root).resolve() == (Path.home() / ".refmatrix").resolve()


def _canonical_verb(name: str) -> str:
    """Fold a linkage verb to its canonical form (see `_VERB_ALIASES`).
    Idempotent: a verb with no alias (incl. already-canonical) returns
    unchanged, so applying this at multiple layers is harmless."""
    return _VERB_ALIASES.get(name, name)


def _loads_or_raw(blob):
    """Parse a JSON text column, falling back to the raw string when the
    column holds something that was never valid JSON (legacy rows wrote
    free text into `meta`). None stays None."""
    if blob is None or isinstance(blob, (dict, list)):
        return blob
    try:
        return json.loads(blob)
    except (TypeError, ValueError):
        return blob


class RepairAbort(RuntimeError):
    """`rebuild_entities_indexes` refused: the table holds REAL duplicate
    rows (not an index phantom), so a rebuild would fail its own constraints
    or silently drop data. Operator surgery is required."""


class MemoryOwnershipError(ValueError):
    """`purge_path` cannot decide whether a memory owns the anchors at a path:
    the memory row's metadata does not parse to an object (task 26.2 r1 #b-1,
    2026-11-10). Raised, never guessed -- deleting would lose the anchors for
    good, keeping silently would hide a corrupt row.

    Its own class (a ValueError, so existing handlers still see it) so the
    sync CLI can turn exactly THIS refusal into a clean `Error:` line while
    every other failure keeps its traceback (user requirement 2026-11-10: a
    sync that stops in an error fails loudly on the command line)."""


@dataclass
class Entity:
    id: int
    kind: str
    name: str
    path: str | None
    tldr: str | None
    meta: dict
    protected: bool = False
    noise: bool = False


# The modules whose CHANGE makes a derived graph out of date. A version bump
# does not: this project shipped 34 of them in ten days, and gating an alert on
# version inequality would turn every store in the fleet permanently hot at
# roughly 1-in-34 signal (measured by ch-bsd plan-12 r2). What matters is
# whether the code that DERIVES the graph moved since the graph was built.
_DERIVE_CODE_MODULES = ("ingest.py", "ingest_gmd.py", "store.py")

# The memory compile's pass name: its derive stamp AND the `compiled_by` mark on
# every subject it writes (consolidate.COMPILED_BY is this constant).
MEMORY_COMPILE_PASS = "memory-compile"

# ONE stamp PER compile scope (task 26.6 r1 remedy #rm-stamp-per-scope, ch-bsd
# 26.6 r1 #s-1, 2026-11-10). With one `memory-compile` stamp per partition, a
# `--scope pattern --apply` stamped the pass and cleared the warning while the
# memory scope's 2026-07-31 subjects stayed un-recompiled: the line that exists
# to name exactly that state went quiet. Each scope now stamps its own pass and
# is reported on its own line. The memory scope keeps the original pass name,
# so every stamp already on disk still means what it meant.
MEMORY_COMPILE_PATTERN_PASS = "memory-compile:pattern"
MEMORY_COMPILE_SCOPE_PASSES: "dict[str, str]" = {
    "memory": MEMORY_COMPILE_PASS,
    "pattern": MEMORY_COMPILE_PATTERN_PASS,
}

# WHICH modules derive WHICH pass (task 15.1). The union above is kept for the
# no-argument call that existing readers use; per-pass sets are what make a
# staleness verdict attributable, and what stop an unrelated edit from implying
# one.
#
# `store.py` is in NO pass's set, deliberately. It is in the union because the
# schema and the write helpers live there, but no pass's EXTRACTION depends on a
# read method — and on 2026-10-06 bug-067's fix added `Store.grep_evidence`
# (+80 lines, a read path) and flipped this project's partition to
# `behind_code: True` with nothing about the graph changed.
#
# The risk this accepts, named so the next reader can weigh it: a shared helper
# in `store.py` that a pass genuinely derives THROUGH would now go unnoticed.
# That is why the sets are declared here per pass rather than computed — adding
# a module is a one-line, reviewable change, and a wrong set is visible as a
# wrong list instead of hiding inside a call-graph walk.
_DERIVE_PASS_MODULES: "dict[str, tuple]" = {
    # The tree walk: metadata / tldr / tree extraction into the project graph.
    "ingest": ("ingest.py",),
    # The Python/markdown semantic passes — same module, same extractor family.
    "semantic": ("ingest.py",),
    # GMD: frontmatter, anchors and `rel:` edges. `gmd_syntax.py` holds the parser's edge-line
    # patterns since task 34.2 D3 (2026-12-08): an edit there changes the edges the pass reads.
    "gmd": ("ingest_gmd.py", "gmd_syntax.py"),
    # Claude Code session JSONLs -> GMD cards -> the sessions partition
    # (task 15.4). Two modules because the pass is two stages: the card is
    # written by `session_ingest.py` and indexed by `ingest_gmd.py`, and a
    # change to either one changes what the sessions graph contains.
    "sessions": ("session_ingest.py", "ingest_gmd.py", "gmd_syntax.py"),
    # Dense vectors. `embedder.py` decides WHICH TEXT a row is embedded from —
    # the defect that made code retrieval search filenames lived there
    # (`project_dense_was_searching_filenames`) — and `vectors.py` writes the
    # Lance datasets.
    "embed": ("embedder.py", "vectors.py"),
    # The centrality prior scan-prompt salience and `--rank ppr` read.
    "pagerank": ("pagerank.py",),
    # `rmx memory compile --apply` (task 26.6 R-C, 2026-11-09). The live store's
    # junk subject labels were compiled on 2026-07-31, before the 0.34.0 label
    # stoplist existed, and nothing said so. Unmapped, this pass would fall back
    # to the ingest union, so an ingest edit would read as a stale compile and a
    # consolidate edit as nothing. Kept OUT of the partition verdict
    # (`_DERIVE_VERDICT_EXCLUDED`).
    MEMORY_COMPILE_PASS: ("consolidate.py",),
    # The pattern scope's own stamp (26.6 r1 #rm-stamp-per-scope): the same
    # clusterer, so the same module.
    MEMORY_COMPILE_PATTERN_PASS: ("consolidate.py",),
}

# Passes stamped and hashed like any other but reported on their OWN line, never
# in the partition verdict (`stale` / `behind_code` / `oldest_version` /
# `reason` / `missing_passes`). Task 26.6 R-C (S6), 2026-11-09: on a post-merge
# store the memory partition IS the project partition, so a compile stamped by
# an older consolidate.py would make the whole graph read derive-stale and send
# the reader to `rmx reingest --force`, which does not re-compile anything.
# Deliberately NOT in `_DERIVE_EXPECTED_PASSES` either: a store that never
# compiled is not missing a derive.
_DERIVE_VERDICT_EXCLUDED: "frozenset[str]" = frozenset(MEMORY_COMPILE_SCOPE_PASSES.values())

# WHICH passes a partition of each KIND can run (task 15.4). Declared here, as
# one named constant, because the alternative is a literal list inside the
# reporter — and a pass added to `reingest` but not to the reporter reads as
# complete, which is the blind spot this task closes one level down.
#
# Per KIND, not one global set: a `sessions-<project>` partition holds cards and
# never runs the tree passes, and a memory partition is never walked by the
# sessions pass. Reporting a partition as missing a pass it is structurally
# unable to run is a false positive with the same cost as the one task 15.1
# removed — it trains the reader to skip the line.
_DERIVE_EXPECTED_PASSES: "dict[str, tuple]" = {
    # The repo tree + the curated memory dir both land here on a post-merge
    # host (`_memory_partition_default` returns the project partition), so the
    # project kind expects `gmd` as well as the tree passes.
    "project": ("ingest", "semantic", "gmd", "embed", "pagerank"),
    "sessions": ("sessions", "embed", "pagerank"),
    "memory": ("gmd", "embed", "pagerank"),
}

# The partition-name prefixes the CLI mints. Canonical HERE rather than in
# `cli.py` (which imported nothing from this layer and grew its own copies)
# because `derive_status` has to classify a partition without importing the CLI.
MEMORY_PARTITION_PREFIX = "memory-"
SESSIONS_PARTITION_PREFIX = "sessions-"


def partition_kind(name: str, *, root: "Path | None" = None) -> str:
    """Which KIND of partition `name` is: `project`, `sessions` or `memory`.

    Name-based, with one root-based exception: the user-level global store's
    partition is called `global`, not `memory-*`, and it is memory-ONLY by
    construction (`is_memory_only_root` — a historical `$HOME` ingest filled it
    with `~/Library` churn and it has refused filesystem paths ever since). A
    `root` that is memory-only answers `memory` whatever its partition is
    called, so a store that CANNOT run `ingest` is never reported as missing it.
    """
    if name.startswith(SESSIONS_PARTITION_PREFIX):
        return "sessions"
    if name.startswith(MEMORY_PARTITION_PREFIX) or name == "global":
        return "memory"
    if root is not None and is_memory_only_root(Path(root)):
        return "memory"
    return "project"


def derive_expected_passes(name: str, *, root: "Path | None" = None) -> tuple:
    """The passes a partition of this kind is expected to have stamped.

    An UNKNOWN kind would be a programming error here (the kinds are closed and
    computed by `partition_kind`), so this falls back to the project set — the
    widest one — rather than to an empty tuple: a reporter that expects nothing
    reports nothing missing, which is the shape of a gate that cannot fire.
    """
    kind = partition_kind(name, root=root)
    return _DERIVE_EXPECTED_PASSES.get(kind, _DERIVE_EXPECTED_PASSES["project"])

# The identity scheme a stored hash was written under. `p1` = per-pass module
# sets. An untagged hash predates this and is a union over every deriving
# module — see `derive_code_hash`.
_DERIVE_HASH_SCHEME = "p1"


# Overridable for tests: the directory the deriving modules are read from.
# Tests edit real COPIES and point this at them, because a test that
# monkeypatches the hash cannot catch a wrong MAPPING — the mapping is the
# thing worth testing.
_DERIVE_SRC_DIR: "Path | None" = None


def derive_pass_modules(pass_name: "str | None") -> tuple:
    """The modules whose change makes `pass_name`'s derived state out of date.

    An UNMAPPED pass gets the union, not an empty set. A new pass must read as
    maximally stale until someone maps it: the tempting default — no modules,
    nothing to compare, therefore fresh — is a gate that cannot fire, and this
    project has shipped that shape more than once (ch-bsd: guards built for the
    fixed state, `impression_bsd_guard_cannot_fire`).
    """
    if pass_name is None:
        return _DERIVE_CODE_MODULES
    return _DERIVE_PASS_MODULES.get(pass_name, _DERIVE_CODE_MODULES)


# Cache keyed on (path, mtime_ns, ctime_ns, ino, size) of every deriving module.
#
# `(mtime, size)` alone is NOT a content identity, and this repo has the scar:
# bug-037 was a mutation check editing "45" -> "20" — the same byte length —
# and restoring from a backup, after which CPython served stale bytecode
# because it keys a `.pyc` on exactly that pair. `tools/pyc_guard.py` exists
# for it. The first version of this cache reproduced it one layer up, inside
# the function that replaced mtime with a hash BECAUSE mtime was unreliable:
# an mtime-preserving restore at the same size (`cp -p`, `rsync -t`, `tar -p`,
# any `os.utime`) returned a cache HIT carrying the OLD hash, so `behind_code`
# read False and the gate silently failed to fire — bug-039's blind spot,
# rebuilt inside its own detector (ch-bsd plan-12 r4, reproduced).
#
# `ctime_ns` moves on both restore shapes (in-place utime, and
# replace-then-utime); `ino` catches the replace shape a second way.
#
# Unbounded on purpose: measured at ~145 B/entry, and the key only changes when
# a deploy rewrites one of the three modules — about one entry per deploy. An
# eviction policy would be more code than the leak.
_DERIVE_CODE_HASH_CACHE: "dict[tuple, str]" = {}


def derive_code_hash(pass_name: "str | None" = None) -> str:
    """Hash of the modules that derive a graph, or "" if none can be read.

    With `pass_name`, hashes only that pass's modules (`derive_pass_modules`),
    so a verdict names a pass and an unrelated edit implicates nothing. With no
    argument, the union — the meaning every pre-15.1 caller already relies on.

    CONTENT, not mtime. mtime was the first implementation and it was wrong in
    a way that fires rather than hides: an identical-content rewrite —
    a formatter, `sed -i`, a backup restore, a fresh clone, a worktree, a
    `git checkout` round-trip, or (demonstrably, on this machine, 2026-09-16) a
    mutation-test harness restoring a file byte-for-byte — moves the mtime and
    would mark every store in the fleet as behind code that never changed
    (ch-bsd plan-12 r3).

    Version is the other wrong answer: 34 version bumps in ten days, against 16
    commits touching these three modules on 4 distinct days.
    """
    from hashlib import blake2b
    from pathlib import Path as _P

    here = _DERIVE_SRC_DIR or _P(__file__).resolve().parent
    paths = [_P(here) / name for name in derive_pass_modules(pass_name)]
    key = []
    for p in paths:
        try:
            st = p.stat()
            key.append((str(p), st.st_mtime_ns, st.st_ctime_ns,
                        st.st_ino, st.st_size))
        except OSError:
            key.append((str(p), None, None, None, None))
    # The pass is part of the key: without it the first pass to be hashed would
    # answer for every other one, which is the bug this task is removing.
    ck = (pass_name,) + tuple(key)
    hit = _DERIVE_CODE_HASH_CACHE.get(ck)
    if hit is not None:
        return hit
    h = blake2b(digest_size=16)
    read_any = False
    for p in paths:
        try:
            h.update(p.read_bytes())
            read_any = True
        except OSError:
            continue          # a missing module is not a freshness signal
    # SCHEME-TAGGED (task 15.1). A hash written before per-pass sets existed is
    # the union of three modules; a hash written now covers one pass's modules.
    # Those two are not comparable, and comparing them anyway is what made the
    # first cut of this task report every legacy stamp as `behind_code` — a
    # false positive with the same cost as the one the task set out to remove.
    # The tag makes the namespaces explicit instead of implicit, so a legacy
    # row reads as UNKNOWN (re-derive to know) rather than as known-stale, and
    # a future scheme change cannot silently mis-compare either.
    out = (_DERIVE_HASH_SCHEME + ":" + h.hexdigest()) if read_any else ""
    _DERIVE_CODE_HASH_CACHE[ck] = out
    return out


def evidence_line_matches(text: str, pattern: str, *, regex: bool,
                          ignore_case: bool, word: bool = False) -> bool:
    """Does this source line actually hold the pattern the caller asked for?

    `word` is grep's `-w` for a LITERAL pattern (ch-bsd r3 #s-7): a substring
    check kept `rmx grep -w err` rows on lines holding only `error` — 34 of 34
    on the live replica. A regex caller's `-w` is already in the pattern
    (`\\b...\\b`, built by the CLI), so it is not applied twice.
    """
    import re as _re

    if word and not regex:
        return _re.search(rf"\b{_re.escape(pattern)}\b", text,
                          _re.IGNORECASE if ignore_case else 0) is not None
    if regex:
        try:
            return _re.search(pattern, text,
                              _re.IGNORECASE if ignore_case else 0) is not None
        except _re.error:
            # An unparseable regex cannot verify anything; do not silently
            # claim the row is good.
            return False
    if ignore_case:
        return pattern.lower() in text.lower()
    return pattern in text


def identifier_variant_regex(pattern: str) -> "re.Pattern | None":
    """The identifier spellings of a MULTI-WORD literal pattern, as one regex.

    WHY (ch-bsd r3 #b-3). bug-067 lets `roaring bitmap` reach the concept
    `keyword/roaring_bitmap` through `canonical_name`, and bug-070 chose its
    predicate by measuring that reach. bug-074's literal line check then
    dropped every such row, because the line holds the IDENTIFIER
    (`roaring_bitmap`, `RoaringBitmap`), not the space spelling. On a copy of
    the live replica five of bug-070's sixteen instrument patterns lost their
    index answer (`build context`, `scan prompt`, `replica bundle`, ...).

    This keeps the bridge without giving back bug-074's precision: a row is
    still dropped unless ITS line holds the words joined by `_`, `-`, a space,
    or nothing (camelCase). Case-insensitive on purpose: identifier spellings
    differ in case by construction (`RoaringBitmap` vs `roaring_bitmap`).

    Single-word patterns get NO variants, so bug-073's case fidelity holds for
    `ERROR`, and `error:` (a punctuation canonicalisation, not a spelling one)
    still needs its colon. None when the pattern has fewer than two words.
    """
    import re as _re
    from refmatrix.identifier import canonicalize_name

    words = [w for w in canonicalize_name(pattern).split("_") if w]
    if len(words) < 2:
        return None
    return _re.compile(r"[_\-\s]?".join(_re.escape(w) for w in words),
                       _re.IGNORECASE)


def verify_evidence_rows(rows: list, pattern: str, *, regex: bool = False,
                         ignore_case: bool = False,
                         variants: "re.Pattern | None" = None,
                         word: bool = False,
                         stats: "dict | None" = None,
                         base: "Path | None" = None,
                         stop_after: "int | None" = None) -> list:
    """Keep only evidence rows whose `file:line` REALLY contains the pattern.

    WHY (bug-074). An index row is `(path, line)` from `linkage_evidence`, and
    for a code symbol the semantic ingest attaches a keyword concept to the
    enclosing SYMBOL'S DEFINITION LINE, not to the line the token is on. So
    `grep_evidence("error")` returned `brief.py:155` = `def _pairs(...)`, whose
    function body holds "error" at line 159. Hand-verified, 6 of 6 sampled
    rows were `def` lines. That is right for a graph ("this symbol mentions
    this concept") and WRONG for a grep drop-in, which promises lines that
    match — and it is why precision against a literal control measured 0.000
    for `error` and 0.087 for `bitmap` while the replay's learned-only rows
    measured 1.000.

    It also fixes the CASE half (bug-073) at the row level: `c.name ILIKE`
    cannot honour case, so `rmx grep ERROR` drew 66 rows on a corpus where
    real grep matches ERROR nowhere. A case-correct line check drops every one
    of them.

    SAFETY: emptying the result is safe by construction — every caller's shape
    is `if rows: render; return` followed by the tool floor, so a fully
    filtered answer degrades to real grep rather than to a false "no matches".
    That is the property that makes this a filter and not a truncation
    (bug-058 was a short read that looked successful).

    A row whose file cannot be read is DROPPED and COUNTED, never kept on
    faith: `stats["unreadable"]` carries the number of such rows READ before
    `stop_after` stopped the scan (rows past the cap are never read, so their
    files are never tried) so a caller can say it.

    `variants` (from `identifier_variant_regex`) is the spelling bridge: a
    row whose line holds none of the literal pattern but one of its
    identifier spellings is kept.
   
    `base` (ch-bsd r4 #b-5): a RELATIVE row path is resolved against it — the
    project root it was relative to when learned — never against the process
    cwd. 515 of 747 raw `error` rows on the replica are relative (learned
    before 321ff97), and reading them against the cwd made the index answer
    depend on where `rmx grep` ran: 96 rows from the root, 5 from `src/`.

    `stop_after`: stop once that many rows are kept. The caller wants a cap
    plus one; the remaining rows are never read.
    """
    out: list = []
    cache: dict = {}
    seen: set = set()
    unreadable = 0
    dropped = 0
    merged = 0
    for r in rows:
        path = r.get("path")
        line = r.get("line")
        if not path or not line:
            # Nothing to verify against; a row with no location cannot be
            # offered as a grep hit.
            dropped += 1
            continue
        # The row is PRINTED with the path it is READ from (ch-bsd r5 #b-1):
        # bug-084 resolved a relative row for reading and returned it with its
        # unresolved spelling, so from a subdirectory 7 of 10 printed paths did
        # not exist and one file split into two `-c` rows.
        if base is not None and not Path(path).is_absolute():
            path = str(Path(base) / path)
            r = {**r, "path": path}
        lines = cache.get(path)
        if lines is None:
            fp = Path(path)
            try:
                lines = fp.read_text(errors="replace").splitlines()
            except OSError:
                lines = []
            cache[path] = lines
        if not lines:
            unreadable += 1
            continue
        idx = int(line) - 1
        if idx < 0 or idx >= len(lines):
            dropped += 1
            continue
        if evidence_line_matches(lines[idx], pattern, regex=regex,
                                 ignore_case=ignore_case, word=word) or (
                variants is not None and variants.search(lines[idx])):
            # De-duplicated AFTER resolution: a relative and an absolute
            # spelling of one file are one hit.
            key = (path, line, r.get("linkage"), r.get("concept"))
            if key in seen:
                merged += 1
                continue
            seen.add(key)
            out.append(r)
            if stop_after is not None and len(out) >= stop_after:
                break
        else:
            dropped += 1
    if stats is not None:
        stats["kept"] = len(out)
        stats["dropped"] = dropped
        stats["unreadable"] = unreadable
        stats["merged"] = merged
    return out


def version_key(v: str) -> tuple:
    """Order version strings numerically, not lexicographically.

    Public because `daemon._store_health` ranks partitions by it: version
    ordering became shared vocabulary the moment a second module needed it,
    and a cross-module import of an underscore name is a rule saying "do not
    depend on this" beside a caller depending on it (ch-bsd plan-12 r5).

    `min("0.9.0", "0.71.0")` is "0.71.0" as text and 0.9.0 as a version. A
    non-numeric component sorts after any numeric one rather than raising, so a
    dev tag never crashes a status line (ch-bsd plan-12 #s-1).
    """
    parts: list = []
    for chunk in str(v).split("."):
        try:
            parts.append((0, int(chunk)))
        except ValueError:
            parts.append((1, chunk))
    return tuple(parts)


@dataclass(frozen=True)
class Binding:
    """One partition binding of a Store, as ONE value: the bound name, its id, and the
    vector-store handle cached for it (bug-586 R3, 2026-12-06).

    The daemon's single writer Store is re-bound per op, and bug-098 / bug-105 / bug-586 each
    came from code that moved two of these three fields by hand and left the third, or moved
    them outside the writer lock. `Store.binding()` reads all three, `Store.rebind()` installs
    all three, `Store.home_binding()` is the home partition's; `with_partition` and the daemon's
    cooperative yield move bindings only through them. `vectors=None` means no handle cached:
    `_vector_store` opens one for `name` on first use."""
    name: str
    id: "int | None"
    vectors: Any = None


class Store:
    def __init__(
        self,
        root: Path,
        partition: str | None = None,
        read_only: bool = False,
    ):
        from refmatrix.backend import DuckDBBackend
        self.root = Path(root).resolve()
        # FIRST, before any attribute names a file (task S1 R5, 2026-11-19): a dir holding
        # only the legacy pre-DuckDB catalog is refused, never opened (`refuse_legacy_catalog`).
        refuse_legacy_catalog(self.root)
        # One backend since task S1: no `backend=` argument, no environment switch, no
        # autodetect. `_backend.kind` is read only by the daemon's two reporters.
        self._backend = DuckDBBackend()
        # Read-only mode: open the backend connection in read-only mode and
        # skip every migration / ALTER / repair / backfill path. Used by
        # `--via-replica` CLI ops that open a frozen reader-slot file
        # without disturbing it. Writes raise via the backend driver.
        self._read_only: bool = bool(read_only)
        # The pre-rotation catalog file; a writer rebinds to its rotation slot
        # just below, a reader to the snapshot.
        self.db_path = self.root / self._backend.db_filename
        # Rotation-slot policy (WRITERS). A rotated store keeps its live
        # catalog in `catalog.A.duckdb` / `catalog.B.duckdb` with an `active`
        # marker naming the writer; `catalog.duckdb` is the pre-rotation
        # original and goes stale the moment rotation begins.
        #
        # Only the daemon used to resolve this, patching `db_path` after
        # construction. Everything else — every CLI invocation with the daemon
        # down, every tool that opens a Store directly — kept writing into the
        # legacy file, where the daemon would never read it again. That is the
        # documented `slot_rotation_drift`: "rows written outside the log are
        # structurally invisible to delta-apply", and it is why a replica
        # refresh reports `applied=0` while the slots diverge.
        #
        # Observed live: `rmx memory forget <name>` with the daemon stopped
        # reported success, mutated `catalog.duckdb`, and left the active slot
        # untouched. Resolving the marker HERE means one answer to "which file
        # is this store" for every caller.
        if not self._read_only:
            slot_path = self._active_slot_path()
            if slot_path is not None:
                self.db_path = slot_path
        # Snapshot-tier policy: read_only Stores prefer the daemon-maintained
        # snapshot file `catalog.read.duckdb` over the writer's primary file
        # because the writer never holds the snapshot open exclusively,
        # making it multi-process-safe to open READ_ONLY without the
        # "Could not set lock on catalog.A.duckdb" collision.
        #
        # Resolution order: snapshot file → legacy `read_only.duckdb`
        # symlink → primary catalog file. The legacy symlink path stays
        # because pre-snapshot-tier stores still rely on it; once a
        # snapshot has been materialized the symlink path never gets hit.
        # Falls back to the primary file when neither exists (fresh
        # install, daemon never started).
        if self._read_only:
            snap = self.root / "catalog.read.duckdb"
            try:
                if snap.exists():
                    self.db_path = snap
                else:
                    # `exists()` follows the link, so a DANGLING symlink is
                    # excluded — binding one opens an empty database whose
                    # `partitions` table is missing, which surfaced as
                    # `TypeError: 'NoneType' object is not subscriptable`
                    # from `_ensure_partition` and sent the daemon into its
                    # legacy-catalog fallback. `is_symlink()` alone accepted
                    # exactly that case.
                    symlink = self.root / "read_only.duckdb"
                    if symlink.exists():
                        self.db_path = symlink
            except OSError:
                pass
        self.queries_dir = self.root / "queries"
        # Active partition. Explicit arg wins, then the RMX_PARTITION env
        # override, then the project-scoped default (basename of the
        # project dir). The partition row is auto-created on first connect
        # — passing a brand-new name "just works" without an explicit
        # register.
        self._partition_name: str = (
            partition
            or os.environ.get("RMX_PARTITION")
            or default_partition_name(self.root)
        )
        self._partition_id: int | None = None
        # The home partition (bug-586 R1): the name this Store was given or defaulted, fixed for
        # its lifetime; only `rename_partition` moves it, when it renames home. The binding
        # above moves per op; home does not, so a default read from home cannot be the
        # partition some other holder of the daemon's writer lock left bound.
        self._home_partition: str = self._partition_name
        # (inode, mtime_ns, size) of the `catalog.read.duckdb` snapshot a
        # read-only connection opened; None for any other store (bug-499).
        self._snapshot_ident: "tuple[int, int, int] | None" = None
        # The `DuckDBConnection` wrapper, opened lazily by `_connect`.
        self._conn: Any = None
        # See `deferred_links()`. None = direct mode (default); list =
        # buffering link/weighted_link calls for one bulk_link flush.
        self._link_buffer: list[tuple[str, int, int, float | None]] | None = None
        self._link_protect_buffer: list[tuple[int, int]] | None = None
        # See `transaction()`. True = we've issued BEGIN; subsequent
        # nested scopes are no-ops.
        self._in_transaction: bool = False
        # Lazy-loaded fragment cache, one per partition binding:
        # (partition_id, partition_name) -> {linkage_name -> BitMap64}, plus the
        # matching dirty sets. `_fragments` / `_dirty_fragments` are properties
        # that return the CURRENT binding's view. bug-105 (2026-10-14): this was
        # one dict keyed by linkage only, on the assumption that "the Store is
        # bound to one partition for its lifetime". It is not — `with_partition`
        # and several daemon paths rebind `_partition_id` — so a fragment loaded
        # under partition A absorbed B's links and was flushed under whichever
        # partition was bound at flush time (195,003 of 422,811 bits of the live
        # `sessions-refmatrix mentions` fragment belonged to another partition).
        # Keying on the binding makes every rebind, however it is done, switch
        # caches; `flush_fragments` writes every binding's dirty set under its
        # own partition.
        self._fragment_cache: dict[tuple, dict[str, BitMap64]] = {}
        self._dirty_by_binding: dict[tuple, set[str]] = {}
        # When True, _log_event is a no-op. Used by rebuild_index_from_log so
        # replaying events through link()/upsert_entity() doesn't duplicate
        # them back into the log.
        self._replay_mode = False
        # The outermost `transaction()`'s own state (task 33.1 D4, bug-248): the spool its
        # events go to (None outside a scope), and the fragments it may have to restore,
        # keyed by (binding, linkage) -> (a copy or None for "first loaded inside: evict",
        # the dirty flag at first access). None outside a scope.
        self._txn_spool: "Path | None" = None
        self._txn_frag_saved: "dict[tuple, tuple] | None" = None
        # `.committed.<size>` spools this Store left on a failed post-COMMIT append, in append
        # order: appended before its next facts.log append (bsd-331 S1).
        self._log_behind: "list[tuple[int, Path]]" = []
        # Open `replacing_links` scopes, innermost last (task 33.1 D3).
        self._replace_scopes: "list[_ReplaceScope]" = []

    def _fragment_binding(self) -> tuple:
        """The cache key for the current partition binding (bug-105)."""
        if self._partition_id is None:
            self._connect()
        return (self._partition_id, self._partition_name)

    @property
    def _fragments(self) -> "dict[str, BitMap64]":
        return self._fragment_cache.setdefault(self._fragment_binding(), {})

    @property
    def _dirty_fragments(self) -> "set[str]":
        return self._dirty_by_binding.setdefault(self._fragment_binding(), set())

    def _dirty_bindings(self) -> "list[tuple]":
        return [k for k, v in self._dirty_by_binding.items() if v]

    def _clear_fragment_caches(self) -> None:
        self._fragment_cache.clear()
        self._dirty_by_binding.clear()

    def has_dirty_fragments(self) -> bool:
        """True when ANY partition binding has unflushed fragments (bug-105 audit #b-1:
        checking only the current binding's view left `with_partition` writes unflushed)."""
        return bool(self._dirty_bindings())

    def dirty_fragment_count(self) -> int:
        return sum(len(v) for v in self._dirty_by_binding.values())

    @property
    def partition_name(self) -> str:
        return self._partition_name

    @property
    def home_partition(self) -> str:
        """The partition this Store was opened for (bug-586 R1). Every default and every
        "active" or "own" partition in the daemon reads THIS, never the current binding."""
        return self._home_partition

    def binding(self) -> Binding:
        """The current binding as one value (bug-586 R3): name, id, cached vector store."""
        return Binding(self._partition_name, self._partition_id, getattr(self, "_vs", None))

    def rebind(self, b: Binding) -> None:
        """Install binding `b` whole (bug-586 R3): name, id and vector-store handle together,
        so no caller can move two of them and leave the third."""
        self._partition_name = b.name
        self._partition_id = b.id
        self._vs = b.vectors

    def home_binding(self) -> Binding:
        """Home's binding, with no vector store cached (bug-586 R3). Resolved the way
        `with_partition` resolves a name: a read-write Store creates the row if it is
        missing, a read-only one binds an id no row carries."""
        self._connect()
        if self._partition_name == self._home_partition:
            return Binding(self._home_partition, self._partition_id, None)
        return self._resolve_binding(self._home_partition)

    def _resolve_binding(self, name: str) -> Binding:
        """The binding for partition `name`, no vector store cached. A read-write Store
        auto-creates the partition row if new; a READ-ONLY Store never writes, so a
        partition it lacks binds to id -1 and reads EMPTY rather than another partition's
        rows (task 3.7, `verbs.snapshot_read`; pinned by remedy r1 R-S2).

        The row is looked up first and inserted (and committed) only when missing: the
        daemon's cooperative yield resolves home on every unit (bug-586 R3), and an
        unconditional INSERT + commit there would commit on every yield."""
        con = self._conn
        sel = "SELECT id FROM partitions WHERE name=?"
        row = con.execute(sel, (name,)).fetchone()
        if row is None and not self._read_only:
            con.execute(
                "INSERT OR IGNORE INTO partitions(name, kind, created_at) "
                "VALUES (?, 'repo', ?)",
                (name, time.time()),
            )
            con.commit()
            row = con.execute(sel, (name,)).fetchone()
        return Binding(name, row[0] if row is not None else -1, None)

    def resolve_bound_id_readonly(self) -> int:
        """Resolve the bound partition's id on the already-open connection without writing:
        the read-only open's rule, shared with the daemon's in-memory mirror (bug-586 R1: the
        mirror set `_partition_id` itself). A missing row, or a catalog that cannot answer,
        is id 1, the default partition."""
        try:
            row = self._conn.execute(
                "SELECT id FROM partitions WHERE name=?",
                (self._partition_name,),
            ).fetchone()
            self._partition_id = row[0] if row else 1
        except Exception:
            self._partition_id = 1
        return self._partition_id

    @property
    def partition_id(self) -> int:
        if self._partition_id is None:
            self._connect()
        assert self._partition_id is not None
        return self._partition_id

    @property
    def log_path(self) -> Path:
        return self.root / LOG_FILENAME

    def _log_event(self, op: str, **fields) -> None:
        """Append one JSON event to facts.log if RMX_LOG=1 and not replaying.

        Called after the catalog commit on every mutation. facts.log is a
        VERIFICATION and replay log; the catalog is authoritative and stays
        that way. The 2026-09 facts.log audit found no edge-time history to
        recover from it and three write paths that never logged at all, so
        the log cannot be promoted to the source of truth without being
        rebuilt first -- it is an observability surface, not a journal."""
        if self._replay_mode or not _log_enabled():
            return
        rec = {"ts": time.time(), "op": op, **fields}
        line = json.dumps(rec, sort_keys=True, ensure_ascii=False)
        self._append_log_text(line + "\n")

    def _append_log_text(self, text: str) -> None:
        """The one writer of event lines: facts.log outside a `transaction()`, its spool
        inside one (task 33.1 D4). A spool write that fails raises inside the scope, so the
        transaction rolls back and nothing is half logged."""
        if self._txn_spool is not None:
            with self._txn_spool.open("a", encoding="utf-8") as f:
                f.write(text)
            return
        # Outside a scope the catalog write has landed: a committed spool this Store left goes
        # first (bsd-331 S1). Still pending, these lines queue behind it as one more committed
        # spool, so no later append can put the log past a recorded size.
        if self._log_behind and not self._catch_up_log():
            p = self._queue_committed(text.encode("utf-8"))
            raise LogBehindError(p, OSError("an earlier committed spool is still pending"))
        with self.log_path.open("a", encoding="utf-8") as f:
            f.write(text)

    def _pending_bytes(self) -> int:
        return sum(p.stat().st_size for _s, p in self._log_behind if p.exists())

    def _queue_committed(self, data: bytes) -> "Path":
        """Write `data` as a `.committed.<size>` spool behind this Store's pending ones: its
        recorded size is the log's plus theirs, the offset it will be appended at."""
        log = self.log_path
        size = (log.stat().st_size if log.exists() else 0) + self._pending_bytes()
        p = self.root / f"{TXN_COMMITTED_PREFIX}{size}"
        p.write_bytes(data)
        self._log_behind.append((size, p))
        return p

    def _catch_up_log(self) -> bool:
        """Append this Store's pending `.committed` spools in order (bsd-331 S1: a failed
        post-COMMIT append is kept, not overtaken: the next append that would succeed first
        appends what is waiting). True when none is left; a spool another open already
        appended is dropped from the list; a write that fails again leaves the rest
        pending."""
        while self._log_behind:
            size, p = self._log_behind[0]
            if p.exists():
                try:
                    _publish_committed_spool(self.log_path, size, p, "before the next append")
                except OSError as exc:
                    _spool_say(f"{p.name} still pending: facts.log append failed ({exc!r})")
                    return False
            self._log_behind.pop(0)
        return True

    def _log_events(self, records: "list[dict]") -> None:
        """Append MANY events in one open/write/close.

        `_log_event` opens the file per call, which is fine at one write per
        mutation and ruinous at one write per LINK: the GMD body
        term-frequency sweep emits ~608k of them for a 1307-document corpus,
        and at roughly a millisecond of open/append/close each the log alone
        outlasts the work it describes. Callers that already hold a batch pass
        it whole."""
        if self._replay_mode or not _log_enabled() or not records:
            return
        now = time.time()
        lines = [
            json.dumps({"ts": now, **rec}, sort_keys=True, ensure_ascii=False)
            for rec in records
        ]
        self._append_log_text("\n".join(lines) + "\n")

    def _names_of(self, eids: "Iterable[int]") -> "dict[int, tuple[str, str]]":
        """(kind, name) for many entity ids in one query — the batch form of
        `_name_of`, which the per-link logger otherwise calls once per id."""
        ids = list({int(e) for e in eids})
        if not ids:
            return {}
        out: dict[int, tuple[str, str]] = {}
        con = self._read()
        self._connect()
        CHUNK = 900   # bounded IN-list: one prepared statement per 900 ids
        for i in range(0, len(ids), CHUNK):
            part = ids[i:i + CHUNK]
            ph = ",".join("?" * len(part))
            for row in con.execute(
                f"SELECT id, kind, name FROM entities WHERE id IN ({ph})",
                tuple(part),
            ):
                out[row["id"]] = (row["kind"], row["name"])
        return out

    # ---- lifecycle ---------------------------------------------------------

    def init(self) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        # No `fragments/` or `bitmaps/` dir: fragments are catalog rows
        # (`bitmap_fragments`), and the schema is created by `_connect`'s
        # `init_catalog`.
        self.queries_dir.mkdir(exist_ok=True)
        with self._connect() as con:
            existing = {r[0] for r in con.execute("SELECT name FROM linkage_types")}
            for name, directed, inverse_name, desc in DEFAULT_LINKAGES:
                if name in existing:
                    continue
                con.execute(
                    "INSERT INTO linkage_types(name, directed, description) VALUES (?,?,?)",
                    (name, directed, desc),
                )
            for name, directed, inverse_name, desc in DEFAULT_LINKAGES:
                if inverse_name is None:
                    continue
                con.execute(
                    "UPDATE linkage_types SET inverse_of=(SELECT id FROM linkage_types WHERE name=?) WHERE name=?",
                    (inverse_name, name),
                )

    def _active_slot_path(self) -> "Path | None":
        """The rotation slot this store should WRITE to, or None when the
        store has not been rotated (no marker, or the named slot is missing).

        Deliberately tolerant: a store with no `active` marker is a
        pre-rotation store and belongs on `catalog.duckdb`; a marker naming a
        slot whose file is absent is a half-finished bootstrap and also falls
        back, rather than creating an empty slot out from under the daemon."""
        try:
            marker = (self.root / "active").read_text().strip()
        except OSError:
            return None
        if marker not in ("A", "B"):
            return None
        cand = self.root / f"catalog.{marker}.duckdb"
        return cand if cand.exists() else None

    def _connect(self) -> Any:
        # -> Any: the `DuckDBConnection` wrapper (backend.py). Never returns
        # None.
        if self._conn is None:
            if self._read_only:
                # Fast path: replica reader. Open the backend in read-only
                # mode, skip every migration / repair / backfill path, set
                # the partition id from disk if present. The schema is
                # assumed current (the replica file was just file-copied
                # from a 0.3.3+ primary that already migrated). Writes via
                # this connection will raise from the driver, which is
                # exactly what we want.
                ident_before = _snapshot_ident(self.db_path)
                con = self._backend.connect(self.db_path, read_only=True)
                self._conn = con
                # The identity of the snapshot file this connection holds,
                # for the adjacency cache's key (bug-499). Taken around the
                # open: a snapshot swapped in meanwhile leaves it unknown
                # (None), and the cache falls back to the facts.log size.
                self._snapshot_ident = (
                    ident_before if ident_before == _snapshot_ident(self.db_path)
                    else None)
                # Resolve partition_id without writing (1 = the default partition).
                self.resolve_bound_id_readonly()
                return self._conn
            con = self._backend.connect(self.db_path)
            # A writer's open recovers the event spools a crash left (task 33.1 D4): a plain
            # spool is removed, a `.committed.<size>` one appended once or refused.
            _recover_log_spools(self.root)
            # The schema is created up-front by the native DDL
            # (refmatrix.duckdb_catalog): every table, index and column is
            # present from the start. Post-DDL `entities` columns
            # (canonical_name, vectors_updated_at, vectors_partition) are
            # added by init_catalog itself through
            # `duckdb_catalog.upgrade_catalog` — one schema for every DuckDB
            # catalog builder, the Store included (bug-113).
            self._backend.init_catalog(con)
            self._conn = con
            # ADR-0001 / Phase B: relax the kind CHECK constraint on
            # pre-Phase-B catalogs so 'memory' rows can land. DuckDB
            # auto-names CHECK constraints; query duckdb_constraints
            # to find the one that mentions 'doc'/'code'/'concept'
            # but not 'memory', drop it, leave Python-side validation
            # in upsert_entity as the kind whitelist. Idempotent: a
            # post-migration catalog returns no matching row.
            self._migrate_entities_kind_check_if_needed()
            # Ensure the active partition row exists and resolve the active
            # partition_id. Auto-creates the partition the first time a Store
            # is opened with a new name (a fresh `rmx init` lands you in the
            # project-scoped default without a register step).
            self._ensure_partition()
            # Backfill any DEFAULT_LINKAGES that were introduced after this
            # catalog was first init'd (e.g. 'same_as' for canon hops). Pure
            # INSERT OR IGNORE — fresh catalogs see this as a no-op since
            # init() already seeded the same set.
            for name, directed, _inverse, desc in DEFAULT_LINKAGES:
                con.execute(
                    "INSERT OR IGNORE INTO linkage_types(name, directed, description) "
                    "VALUES (?,?,?)",
                    (name, directed, desc),
                )
            con.commit()
            # One-shot backfill of canonical_name for legacy concept rows. Runs
            # exactly once per catalog (after the ALTER ADD COLUMN above
            # populated the column as NULL). Safe to re-run: WHERE clause
            # skips rows already populated.
            self._backfill_canonical_name_if_needed()
        return self._conn

    def _migrate_entities_kind_check_if_needed(self) -> None:
        """Relax the kind CHECK constraint on `entities` so
        pre-Phase-B catalogs accept 'memory' rows. The DDL was tightened
        to allow 4 kinds in Phase B; existing stores baked the old 3-kind
        constraint into their catalog at init time and DuckDB 1.5 does
        not support `ALTER TABLE DROP CONSTRAINT` for CHECK constraints.

        Strategy: detect the old CHECK via duckdb_constraints, then
        rebuild the entities table — CREATE entities_new with the new
        constraint, INSERT SELECT all rows, DROP old, RENAME. Sequence
        binding survives because the column DEFAULT references the
        named sequence rather than copying its current value.

        Idempotent: a post-migration catalog returns no matching row
        and the call is a no-op."""
        assert self._conn is not None
        con = self._conn
        try:
            rows = con.execute(
                "SELECT constraint_name, constraint_text "
                "FROM duckdb_constraints "
                "WHERE table_name='entities' AND constraint_type='CHECK'"
            ).fetchall()
        except Exception:
            # Older DuckDB releases may not expose duckdb_constraints.
            # Without visibility we can't safely rebuild — leave the
            # old CHECK in place and let upsert raise a Python-side
            # ConstraintException for 'memory' rows.
            return
        needs_rebuild = False
        for _cname, ctext in rows:
            text = (ctext or "").lower()
            if "memory" in text:
                continue
            if all(k in text for k in ("'doc'", "'code'", "'concept'")):
                needs_rebuild = True
                break
        if not needs_rebuild:
            return
        # Resync the seq_entities_id default-sequence past the current max
        # id so the rebuild's INSERT SELECT (which preserves ids) doesn't
        # collide with future nextval() calls. The DEFAULT clause on the
        # new column references the same named sequence so its state
        # carries over implicitly; this select_setval is belt-and-
        # suspenders against an empty table where the sequence was never
        # advanced past 1.
        max_id = con.execute(
            "SELECT COALESCE(MAX(id), 0) FROM entities"
        ).fetchone()[0]
        try:
            con.execute(
                "SELECT setval('seq_entities_id', ?)",
                (max(int(max_id), 1),),
            )
        except Exception:
            # setval is supported on DuckDB sequences; if it fails we
            # accept the risk — the rebuild itself still preserves ids.
            pass
        try:
            con.execute("BEGIN")
            con.execute("""
                CREATE TABLE entities_kind_migrate (
                    id                 INTEGER PRIMARY KEY
                                         DEFAULT nextval('seq_entities_id'),
                    partition_id       INTEGER NOT NULL DEFAULT 1,
                    kind               TEXT NOT NULL
                                         CHECK (kind IN ('doc','code','concept','memory')),
                    path               TEXT,
                    name               TEXT NOT NULL,
                    tldr               TEXT,
                    meta               TEXT,
                    created_at         DOUBLE NOT NULL,
                    updated_at         DOUBLE NOT NULL,
                    protected          INTEGER NOT NULL DEFAULT 0,
                    noise              INTEGER NOT NULL DEFAULT 0,
                    canonical_name     TEXT,
                    vectors_updated_at DOUBLE,
                    UNIQUE(partition_id, kind, name)
                )
            """)
            con.execute("""
                INSERT INTO entities_kind_migrate
                    (id, partition_id, kind, path, name, tldr, meta,
                     created_at, updated_at, protected, noise,
                     canonical_name, vectors_updated_at)
                SELECT id, partition_id, kind, path, name, tldr, meta,
                       created_at, updated_at, protected, noise,
                       canonical_name, vectors_updated_at
                FROM entities
            """)
            con.execute("DROP TABLE entities")
            con.execute("ALTER TABLE entities_kind_migrate RENAME TO entities")
            # Recreate the secondary indexes that lived on the old table.
            for idx_sql in (
                "CREATE INDEX IF NOT EXISTS idx_entities_kind ON entities(kind)",
                "CREATE INDEX IF NOT EXISTS idx_entities_path ON entities(path)",
                "CREATE INDEX IF NOT EXISTS idx_entities_partition ON entities(partition_id)",
                "CREATE INDEX IF NOT EXISTS idx_entities_protected ON entities(protected)",
                "CREATE INDEX IF NOT EXISTS idx_entities_noise ON entities(noise)",
                "CREATE INDEX IF NOT EXISTS idx_entities_canonical "
                "ON entities(partition_id, kind, canonical_name)",
            ):
                con.execute(idx_sql)
            con.execute("COMMIT")
        except Exception:
            try:
                con.execute("ROLLBACK")
            except Exception:
                pass
            raise

    def rename_partition(self, old: str, new: str) -> None:
        """Rename partition `old` to `new`: update the catalog row and move
        its on-disk fragment + vector directories so partition-scoped paths
        keep resolving. Idempotent-safe guards:

          - raises ValueError if `old` doesn't exist or `new` already exists
            (the `partitions.name` column is UNIQUE);
          - refuses to overwrite an existing `new` fragment/vector dir.

        Entity rows reference the partition by id, not name, so they need no
        update. A daemon bound to `old` should be restarted afterwards."""
        if old == new:
            return
        # bug-105 audit #b-2: the fragment cache is keyed on (partition_id, name). Persist every
        # binding's dirty bits under the OLD name first, then drop the cache, so nothing stays
        # cached under a key the rename makes unreachable.
        self.flush_fragments()
        self._clear_fragment_caches()
        con = self._connect()
        if con.execute(
            "SELECT 1 FROM partitions WHERE name=?", (old,)
        ).fetchone() is None:
            raise ValueError(f"no partition named {old!r}")
        if con.execute(
            "SELECT 1 FROM partitions WHERE name=?", (new,)
        ).fetchone() is not None:
            raise ValueError(f"partition {new!r} already exists")
        # Move dirs first: if a target dir already exists, bail before
        # mutating the catalog so name and on-disk layout never diverge.
        # Only `vectors/` is per-partition on disk: fragments are catalog rows
        # keyed by partition id (the `fragments/` file arm went in task S1,
        # bsd-s1 r1 #s-1, 2026-11-19).
        moves: list[tuple[Path, Path]] = []
        for base in (self.root / "vectors",):
            src = base / old
            if src.is_dir():
                dst = base / new
                if dst.exists():
                    raise ValueError(
                        f"{dst} already exists; refusing to overwrite"
                    )
                moves.append((src, dst))
        for src, dst in moves:
            src.rename(dst)
        con.execute(
            "UPDATE partitions SET name=? WHERE name=?", (new, old)
        )
        con.commit()
        # Keep the in-memory binding correct if we renamed the active one; its cached vector
        # handle points at the moved directory, so it goes too.
        if self._partition_name == old:
            self.rebind(Binding(new, self._partition_id, None))
        # Home follows a rename of home (bug-586 R1): the one place home moves.
        if self._home_partition == old:
            self._home_partition = new

    def _merge_pending_refs(self, con, src_id: int, dst_id: int,
                            collisions: "list[tuple[int, int]]") -> "tuple[int, int]":
        """`merge_partition`'s `pending_refs` step (bug-216 S2, ruling L81,
        2026-11-13): repoint SRC's rows to DST (a collided source entity's rows
        to the DST entity that survives it), collapse rows the move made
        identical, and delete -- counting -- every DST row whose source entity
        no longer exists. Before this the rows kept SRC's dropped
        `partition_id` (and a deleted `source_id` on a collision): they could
        never resolve and nothing cleaned them up. Returns `(merged, dropped)`."""
        merged = int(con.execute("SELECT count(*) FROM pending_refs WHERE partition_id=?",
                                 (src_id,)).fetchone()[0])
        for src_eid, dst_eid in collisions:
            con.execute("UPDATE pending_refs SET source_id=? WHERE source_id=?",
                        (dst_eid, src_eid))
        con.execute("UPDATE pending_refs SET partition_id=? WHERE partition_id=?",
                    (dst_id, src_id))
        key = "partition_id, source_id, linkage, target_name, file, line"
        for row in con.execute(
                # min() per column: a deterministic pick of one duplicate's
                # values.
                f"SELECT {key}, min(created_at) AS c, min(ref) AS ref, "
                f"min(weight) AS w, min(detail) AS d, count(*) AS n "
                f"FROM pending_refs WHERE partition_id=? GROUP BY {key} HAVING count(*) > 1",
                (dst_id,)).fetchall():
            ident = tuple(row[i] for i in range(6))
            con.execute(
                "DELETE FROM pending_refs WHERE partition_id=? AND source_id=? AND linkage=? "
                "AND target_name=? AND file=? AND line=?", ident)
            con.execute(
                "INSERT INTO pending_refs(partition_id, source_id, linkage, target_name, file, "
                "line, ref, weight, detail, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
                (*ident, row[7], row[8], row[9], row[6]))
        dropped = int(con.execute(
            "SELECT count(*) FROM pending_refs pr WHERE pr.partition_id=? AND NOT EXISTS "
            "(SELECT 1 FROM entities e WHERE e.id = pr.source_id)", (dst_id,)).fetchone()[0])
        if dropped:
            con.execute(
                "DELETE FROM pending_refs WHERE partition_id=? AND source_id NOT IN "
                "(SELECT id FROM entities)", (dst_id,))
        return merged, dropped

    def merge_partition(
        self, src_name: str, dst_name: str, *, dry_run: bool = False,
        lock=None, chunk: int = 200, progress=None,
    ) -> dict:
        """Merge SRC partition into DST partition. Drops SRC on success.

        Built for the `memory-<project>` → `<project>` consolidation: the
        memory partition split made cross-partition wikilinks unresolvable
        and produced orphan rows during ingest. Single-partition layout
        kills both bug classes; recall's existing kind=memory filter
        already separates memory hits at query time.

        Behavior:
          * For every entity in SRC with no (kind, name) collision in
            DST: reparent (UPDATE partition_id = DST.id).
          * For colliding entities: remap SRC entity_id → DST entity_id
            across entity_links, linkage_evidence, memory_content,
            concepts. Prefer the longer/non-empty memory_content side.
            Delete the SRC entity row.
          * saved_queries: reparent; skip dup name.
          * tracked_files: reparent; on path dup keep the row with the
            newer last_synced.
          * Lance vector datasets under `vectors/<src>/`: any `*.lance`
            sub-tree gets moved/merged into `vectors/<dst>/`. Per-kind
            files are concatenated via lance.dataset.merge when both
            exist; otherwise the file is renamed.
          * Bitmap fragments: catalog rows, rebuilt by the fragment repair below.
          * Drop SRC `partitions` row when empty.

        `dry_run=True` returns the resolved counts without mutating.
        Returns `{src, dst, entities_reparented, entities_merged,
        saved_queries, tracked_files, dry_run}`, plus `fragments_repair` (the
        repair report, with its manifest path) on a real merge.

        Lock-yield batching (no production caller since bug-105 r4 fenced the live merge,
        d9ae; kept for the helix plan's merge redesign, d9ac, which is its intended caller):
        `lock` (a NON-re-entrant context manager, e.g. the daemon's `_store_lock`; never nest it) is acquired PER CHUNK of `chunk`
        collisions/reparents rather than around the whole merge, so queued
        ops (the always-on prompt hooks above all) interleave instead of
        timing out behind a minutes-long merge. `progress(phase, done,
        total)` fires between chunks; failures in it are swallowed. With
        `lock=None` behavior is the classic single-pass merge.
        """
        from contextlib import nullcontext
        _lk = lock if lock is not None else nullcontext()

        # bug-105 audit #b-2/#s-1: persist every binding's dirty bits before the merge
        # remaps entity ids and drops SRC; the fragment rows are re-homed after it. Under the
        # writer lock when one is given (r2 #b2-1): flush_fragments rebinds _partition_id while
        # it writes. Since bug-105 r4 the only caller is the OFFLINE merge (`lock=None`, no
        # concurrent writer); the lock path is the helix merge's (d9ac).
        if not dry_run:
            with _lk:
                self.flush_fragments()
                self._clear_fragment_caches()

        def _tick(phase: str, done: int, total: int) -> None:
            if progress is None:
                return
            try:
                progress(phase, done, total)
            except Exception:
                pass

        con = self._connect()
        with _lk:
            src_row = con.execute(
                "SELECT id FROM partitions WHERE name=?", (src_name,),
            ).fetchone()
            dst_row = con.execute(
                "SELECT id FROM partitions WHERE name=?", (dst_name,),
            ).fetchone()
        if src_row is None:
            raise ValueError(f"no partition named {src_name!r}")
        if dst_row is None:
            raise ValueError(f"no partition named {dst_name!r}")
        if src_row["id"] == dst_row["id"]:
            return {
                "src": src_name, "dst": dst_name,
                "entities_reparented": 0, "entities_merged": 0,
                "saved_queries": 0, "tracked_files": 0,
                "dry_run": dry_run, "note": "src == dst",
            }
        src_id = int(src_row["id"])
        dst_id = int(dst_row["id"])

        # Classify SRC entities: collide vs reparent. ONE join, not one
        # point-SELECT per src entity — the per-entity loop took >300s on a
        # 59k-entity partition and blew every RPC deadline in front of it.
        collisions: list[tuple[int, int, str, str]] = []
        reparents: list[int] = []
        with _lk:
            rows = con.execute(
                "SELECT s.id AS sid, d.id AS did, s.kind AS kind, "
                "       s.name AS name "
                "FROM entities s LEFT JOIN entities d "
                "  ON d.partition_id = ? AND d.kind = s.kind "
                " AND d.name = s.name "
                "WHERE s.partition_id = ?",
                (dst_id, src_id),
            ).fetchall()
        for r in rows:
            if r["did"] is None:
                reparents.append(int(r["sid"]))
            else:
                collisions.append(
                    (int(r["sid"]), int(r["did"]), r["kind"], r["name"])
                )

        with _lk:
            sq_count = con.execute(
                "SELECT COUNT(*) AS n FROM saved_queries WHERE partition_id=?",
                (src_id,),
            ).fetchone()["n"]
            tf_count = con.execute(
                "SELECT COUNT(*) AS n FROM tracked_files WHERE partition_id=?",
                (src_id,),
            ).fetchone()["n"]

        if dry_run:
            return {
                "src": src_name, "dst": dst_name,
                "entities_reparented": len(reparents),
                "entities_merged": len(collisions),
                "saved_queries": int(sq_count),
                "tracked_files": int(tf_count),
                "dry_run": True,
            }

        # ---- collisions: remap child refs, prefer longer content ------
        _n_coll = len(collisions)
        _step = max(1, chunk)
        for _ci in range(0, _n_coll, _step):
          with _lk:
            for src_eid, dst_eid, _kind, _name in collisions[_ci:_ci + _step]:
                # memory_content: prefer the side whose content is longer
                # (longer == more authoritative; null/empty loses).
                src_mc = con.execute(
                    "SELECT content, mtype, tags, metadata, created_at, "
                    "       updated_at FROM memory_content WHERE entity_id=?",
                    (src_eid,),
                ).fetchone()
                dst_mc = con.execute(
                    "SELECT content FROM memory_content WHERE entity_id=?",
                    (dst_eid,),
                ).fetchone()
                if src_mc is not None:
                    src_len = len(src_mc["content"] or "")
                    dst_len = len(dst_mc["content"] or "") if dst_mc else 0
                    if src_len > dst_len:
                        if dst_mc is None:
                            con.execute(
                                "INSERT INTO memory_content "
                                "(entity_id, content, mtype, tags, metadata, "
                                " created_at, updated_at) "
                                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                                (dst_eid, src_mc["content"], src_mc["mtype"],
                                 src_mc["tags"], src_mc["metadata"],
                                 src_mc["created_at"], src_mc["updated_at"]),
                            )
                        else:
                            con.execute(
                                "UPDATE memory_content "
                                "SET content=?, mtype=?, tags=?, metadata=?, "
                                "    updated_at=? "
                                "WHERE entity_id=?",
                                (src_mc["content"], src_mc["mtype"],
                                 src_mc["tags"], src_mc["metadata"],
                                 src_mc["updated_at"], dst_eid),
                            )
                    con.execute(
                        "DELETE FROM memory_content WHERE entity_id=?",
                        (src_eid,),
                    )
                # entity_links: replace SRC id with DST id (both source +
                # concept sides). Conflicts (same (entity_id, linkage_id,
                # concept_id) row already exists for DST) are dropped — the
                # PK constraint already covered them.
                con.execute(
                    "DELETE FROM entity_links "
                    "WHERE entity_id=? AND concept_id IN ("
                    "  SELECT concept_id FROM entity_links WHERE entity_id=?"
                    ")",
                    (dst_eid, src_eid),
                )
                con.execute(
                    "UPDATE entity_links SET entity_id=? WHERE entity_id=?",
                    (dst_eid, src_eid),
                )
                con.execute(
                    "DELETE FROM entity_links "
                    "WHERE concept_id=? AND entity_id IN ("
                    "  SELECT entity_id FROM entity_links WHERE concept_id=?"
                    ")",
                    (dst_eid, src_eid),
                )
                con.execute(
                    "UPDATE entity_links SET concept_id=? WHERE concept_id=?",
                    (dst_eid, src_eid),
                )
                # linkage_evidence: re-point both sides.
                con.execute(
                    "UPDATE linkage_evidence SET entity_id=? WHERE entity_id=?",
                    (dst_eid, src_eid),
                )
                con.execute(
                    "UPDATE linkage_evidence SET concept_id=? WHERE concept_id=?",
                    (dst_eid, src_eid),
                )
                # concepts: PK is entity_id; if a concept row sits on the
                # SRC id, the DST id may or may not already have one.
                con.execute(
                    "INSERT OR IGNORE INTO concepts (id, description) "
                    "SELECT ?, description FROM concepts WHERE id=?",
                    (dst_eid, src_eid),
                )
                con.execute("DELETE FROM concepts WHERE id=?", (src_eid,))
                # Finally drop the SRC entity row.
                con.execute("DELETE FROM entities WHERE id=?", (src_eid,))

          _tick("merge-collisions", min(_ci + _step, _n_coll), _n_coll)
        # ---- reparent the non-colliding survivors --------------------
        for _ri in range(0, len(reparents), _step):
            batch = reparents[_ri:_ri + _step]
            placeholders = ",".join("?" * len(batch))
            with _lk:
                con.execute(
                    f"UPDATE entities SET partition_id=? "
                    f"WHERE id IN ({placeholders})",
                    [dst_id, *batch],
                )
            _tick("merge-reparent", min(_ri + _step, len(reparents)),
                  len(reparents))

        with _lk:
            # ---- saved_queries / tracked_files ---------------------------
            # saved_queries: composite PK (partition_id, name); skip dup names.
            for r in con.execute(
                "SELECT name, body, created_at FROM saved_queries "
                "WHERE partition_id=?",
                (src_id,),
            ).fetchall():
                con.execute(
                    "INSERT OR IGNORE INTO saved_queries "
                    "(partition_id, name, body, created_at) "
                    "VALUES (?, ?, ?, ?)",
                    (dst_id, r["name"], r["body"], r["created_at"]),
                )
            con.execute(
                "DELETE FROM saved_queries WHERE partition_id=?", (src_id,),
            )
            # tracked_files: prefer the newer last_synced on collision.
            for r in con.execute(
                "SELECT path, mtime, last_synced FROM tracked_files "
                "WHERE partition_id=?",
                (src_id,),
            ).fetchall():
                existing = con.execute(
                    "SELECT last_synced FROM tracked_files "
                    "WHERE partition_id=? AND path=?",
                    (dst_id, r["path"]),
                ).fetchone()
                if existing is None:
                    con.execute(
                        "INSERT INTO tracked_files "
                        "(partition_id, path, mtime, last_synced) "
                        "VALUES (?, ?, ?, ?)",
                        (dst_id, r["path"], r["mtime"], r["last_synced"]),
                    )
                elif r["last_synced"] > existing["last_synced"]:
                    con.execute(
                        "UPDATE tracked_files SET mtime=?, last_synced=? "
                        "WHERE partition_id=? AND path=?",
                        (r["mtime"], r["last_synced"], dst_id, r["path"]),
                    )
            con.execute(
                "DELETE FROM tracked_files WHERE partition_id=?", (src_id,),
            )

            # ---- pending_refs (bug-216 S2) -------------------------------
            pending_merged, pending_dropped = self._merge_pending_refs(
                con, src_id, dst_id, [(se, de) for se, de, _k, _n in collisions])

            # ---- on-disk side: vectors (fragments are catalog rows) -------
            import shutil as _shutil
            for base in (self.root / "vectors",):
                src_dir = base / src_name
                if not src_dir.is_dir():
                    continue
                dst_dir = base / dst_name
                dst_dir.mkdir(parents=True, exist_ok=True)
                for child in src_dir.iterdir():
                    target = dst_dir / child.name
                    if not target.exists():
                        child.rename(target)
                    # Existing target: best-effort skip. Per-kind Lance
                    # dataset merge is tricky (id collisions, schema
                    # checks); leaving the SRC copy in place to be
                    # rebuilt by `rmx embed --gc` + re-embed is safer.
                try:
                    src_dir.rmdir()
                except OSError:
                    pass

            # ---- drop SRC partition row ----------------------------------
            con.execute("DELETE FROM partitions WHERE id=?", (src_id,))
        con.commit()

        # bug-105 audit #s-1: SRC's fragment rows still sit under the dropped partition id, and
        # colliding entities were remapped to DST ids. Re-home every bit to its entity's
        # partition (the same repair `rmx repair-index --fragments` runs; a manifest of any
        # dropped bit goes to backups/). r2 #b2-1: under the writer lock (the repair opens a
        # transaction on the shared connection), and FLUSH rather than clear the cache first —
        # an op that ran between chunks may have unlinked a persisted bit, and clearing would
        # discard that unlink so the union repair wrote the bit back from the stale row.
        # r3 #b3-1: the home-binding rebind runs under the same hold (bug-098 class: a rebind
        # outside the lock let an interleaved op write under a half-moved binding). r3 #s3-1:
        # colliding SRC entities became DST ids in every table but the fragments, so the repair
        # gets the collision map and remaps both halves of each bit instead of dropping them.
        with _lk:
            if self._partition_name == src_name:
                self._partition_name = dst_name
                self._partition_id = dst_id
            self.flush_fragments()
            repair = self.repair_fragments(
                dry_run=False, manifest_dir=self.root / "backups",
                id_map={int(s): int(d) for s, d, _k, _n in collisions})

        return {
            "src": src_name, "dst": dst_name,
            "entities_reparented": len(reparents),
            "entities_merged": len(collisions),
            "saved_queries": int(sq_count),
            "tracked_files": int(tf_count),
            "dry_run": False,
            # r2 #s2-1: the repair's counts and manifest path reach the caller.
            "fragments_repair": repair,
            # bug-216 S2: SRC's pending refs now in DST; rows whose source
            # entity is gone, deleted and counted.
            "pending_refs_merged": pending_merged,
            "pending_refs_dropped": pending_dropped,
        }

    def with_partition(self, name: str):
        """Context manager: temporarily switch self._partition_id to the
        partition row matching `name` for the duration of the block, then
        restore. A read-write Store auto-creates the partition row if new; a
        READ-ONLY Store never writes — a partition it lacks binds to id -1, so
        the block reads EMPTY rather than another partition's rows (task 3.7,
        `verbs.snapshot_read`; pinned by remedy r1 R-S2). The daemon binds
        to one partition for writes, but memory ops need to land in
        whichever partition the CLI requested; this lets the daemon
        re-target per call without re-binding the Store.

        Not safe under concurrent ops on the same Store: the daemon binds only
        through `_daemon_bind`, which holds its writer lock (bug-586 R2). The
        binding moves through `binding()` / `rebind()` (bug-586 R3), so the
        name, the id and the cached vector store move together; the new
        binding caches no vector store (its partition would mismatch)."""
        from contextlib import contextmanager

        @contextmanager
        def _scope():
            self._connect()
            if name == self._partition_name:
                yield self
                return
            prev = self.binding()
            self.rebind(self._resolve_binding(name))
            try:
                yield self
            finally:
                self.rebind(prev)

        return _scope()

    def _ensure_partition(self) -> None:
        """Resolve self._partition_id, auto-creating the partition row if the
        configured name is new. Always runs after `init_catalog`, so the
        partitions table is guaranteed to exist."""
        assert self._conn is not None
        con = self._conn
        # Ensure the active partition row exists. The active partition IS the
        # default (project-scoped) unless an explicit arg/RMX_PARTITION
        # overrode it — either way a brand-new name auto-registers on first
        # connect, no separate baked-in default row needed.
        con.execute(
            "INSERT OR IGNORE INTO partitions(name, kind, created_at) "
            "VALUES (?, 'repo', ?)",
            (self._partition_name, time.time()),
        )
        con.commit()
        row = con.execute(
            "SELECT id FROM partitions WHERE name=?", (self._partition_name,)
        ).fetchone()
        if row is None:
            # The INSERT above just guaranteed this row. Getting None back means
            # the equality predicate cannot see a row that exists — a damaged
            # zonemap will do exactly that, silently pruning the row group
            # instead of erroring. Seen live: `SELECT id FROM partitions WHERE
            # name='cliquet'` returned [] while `WHERE name||''='cliquet'`
            # returned [(1,)] on the same connection.
            #
            # Retry once through an expression that defeats filter pushdown. If
            # THAT also finds nothing the catalog is genuinely empty, and either
            # way the caller gets a diagnosis rather than
            # `TypeError: 'NoneType' object is not subscriptable` from `row[0]`
            # forty frames down.
            row = con.execute(
                "SELECT id FROM partitions WHERE name || '' = ?",
                (self._partition_name,),
            ).fetchone()
            if row is None:
                raise RuntimeError(
                    f"partition {self._partition_name!r} is missing from "
                    f"{self.db_path} immediately after an INSERT — the catalog "
                    f"is empty or its partitions table is unreadable"
                )
            raise RuntimeError(
                f"partition {self._partition_name!r} exists in {self.db_path} "
                f"but an indexed equality predicate cannot find it — the "
                f"catalog's column statistics are corrupt. Rebuild it: copy "
                f"every table into a fresh file (see the cliquet repair)."
            )
        self._partition_id = row[0]

    def _read(self):
        """Return the connection used for SELECTs: the store's own connection.

        Until 2026-11-18 an environment flag could route SELECTs through a
        phase-1 scanner facade over the pre-DuckDB catalog. Nothing set the
        flag and the catalog is DuckDB-native, so plan-6 Q1 ("Delete") was
        executed by task T0.4 (R4.1) and the facade is gone. The method stays as
        the one SELECT entry point the read sites call.
        """
        return self._connect()

    def close(self) -> None:
        # Persist any in-memory fragment edits before tearing down the
        # connection. Safe to call on a never-modified Store (no-op).
        # Each step is best-effort and isolated so a failure in one
        # (e.g. flush_fragments raising on a DuckDB FatalException-
        # invalidated catalog) does not skip the connection close that
        # actually releases the file lock. Without this, a failed
        # rotation/refresh leaves the slot file locked for the rest of
        # the process's lifetime. Each failed step is recorded in
        # `close_errors` (bug-538), never raised: a caller that must say
        # it (the daemon's read path, `_close_read_store`) reads it.
        self.close_errors: list[str] = []
        try:
            self.flush_fragments()
        except Exception as exc:  # noqa: BLE001 -- recorded in close_errors
            self.close_errors.append(f"flush_fragments: {type(exc).__name__}: {exc}")
        if self._conn is not None:
            try:
                self._conn.close()
            except Exception as exc:  # noqa: BLE001 -- recorded in close_errors
                self.close_errors.append(f"connection close: {type(exc).__name__}: {exc}")
            self._conn = None

    # ---- entities / concepts ----------------------------------------------

    def upsert_entity(
        self,
        kind: str,
        name: str,
        path: str | None = None,
        tldr: str | None = None,
        meta: dict | None = None,
        protected: bool = False,
    ) -> int:
        if kind not in ("doc", "code", "concept", "memory"):
            raise ValueError(f"unknown kind: {kind}")
        now = time.time()
        meta_json = json.dumps(meta) if meta else None
        prot = 1 if protected else 0
        con = self._connect()
        pid = self._partition_id
        # canonical_name is populated for concept rows only; doc/code retain
        # their literal name as the only addressable form.
        canon = _canonical_for_kind(kind, name)
        # On conflict: only ratchet protected upward — re-ingestion by an
        # auto-source must never clear a flag the user set manually.
        # updated_at advances ONLY when an embedding-/content-relevant field
        # (path/tldr/meta, or a first-time canonical_name) actually changes. A
        # no-op re-ingest of an unchanged entity must NOT bump it: otherwise
        # `pending_embeddings` (vectors_updated_at < updated_at) re-stales every
        # row each cycle (the ~2709-vector re-embed tax), and replica-merge /
        # concept-timeline both read updated_at as "last real write".
        # The probe first (task 33.1 D1, bug-515): an unchanged row writes no statement, draws
        # no sequence id and logs nothing; a changed one updates only its own columns; only a
        # new key reaches the INSERT, whose conflict clause stays as the guard.
        row = (pid, kind, name, path, tldr, meta_json, now, now, prot, canon)
        new, changed, unchanged = _classify_entity_rows(con, pid, [row])
        if unchanged:
            _r, eid, has_c = unchanged[0]
            rose = False
        elif changed:
            _r, diff, eid, has_c = changed[0]
            _write_changed_entities(con, changed)
            rose = "protected" in diff
        else:
            cur = con.execute(
                f"INSERT INTO entities({_ENTITY_UPSERT_COLS}) VALUES (?,?,?,?,?,?,?,?,?,?) "
                f"{_ENTITY_UPSERT_CONFLICT} RETURNING id",
                row,
            )
            eid = cur.fetchone()[0]
            has_c = False
            rose = bool(protected)
        if kind == "concept" and not has_c:
            con.execute(
                "INSERT OR IGNORE INTO concepts(id, description) VALUES (?, ?)",
                (eid, (meta or {}).get("description")),
            )
            self._maybe_commit(con)
        if unchanged:
            return eid
        self._maybe_commit(con)
        self._log_event(
            "entity",
            kind=kind, name=name, path=path, tldr=tldr, meta=meta,
        )
        if rose:
            self._log_event("protect", kind=kind, name=name, value=1)
        return eid

    def bulk_upsert_entity(
        self,
        rows: list[tuple[str, str, str | None, str | None, dict | None]],
    ) -> list[int]:
        """Upsert many entities in one prepared statement, returning the
        resulting ids in input order.

        Each input row is `(kind, name, path, tldr, meta)`. Same on-conflict
        semantics as `upsert_entity` (path/tldr/meta COALESCE, protected
        ratchets up only). Logging emits one entity event per input row of a
        new or changed key, so the fact log remains replayable; an unchanged
        key writes and logs nothing (task 33.1 D1).

        Intended for the file-walk + metadata passes where N is in the
        thousands -- one set-based write (`backend.bulk_write`: an Arrow
        batch and one statement) cuts per-row cursor + COMMIT
        overhead. Intra-batch duplicate keys merge in input order exactly as
        a row-by-row sequence would (bug-178, 2026-11-09).
        """
        if not rows:
            return []
        now = time.time()
        pid = self._partition_id
        con = self._connect()
        payload = [
            (pid, kind, name, path, tldr,
             json.dumps(meta) if meta else None, now, now, 0,
             _canonical_for_kind(kind, name))
            for (kind, name, path, tldr, meta) in rows
        ]
        # One set-based upsert through `bulk_write` (bug-178): an Arrow batch +
        # one INSERT ... SELECT ... ON CONFLICT (DuckDB's `executemany` is
        # per-row — ~1.3s per 1k-row chunk in profiling — and the writer lock
        # is held the whole time). No RETURNING: the ids come from one keyed
        # SELECT below.
        #
        # DuckDB rejects two rows for the same key inside ONE
        # `ON CONFLICT DO UPDATE`. Until bug-178 a batch with an intra-batch
        # duplicate (kind, name) fell back to DuckDB executemany (a sequential
        # merge); it is now collapsed IN PYTHON to the row that sequential
        # merge would leave (see `_collapse_entity_payload`), plus a touch of
        # `updated_at` for keys the sequence would have touched but the
        # collapsed row cannot prove.
        has_dups = len({(p[1], p[2]) for p in payload}) != len(payload)
        write_rows = payload
        touch_rows: list[tuple] = []
        if has_dups:
            write_rows, touch_rows = _collapse_entity_payload(payload)
        # The probe first (task 33.1 D1, bug-515): one keyed read sorts the batch into new,
        # changed and unchanged rows (the id read that ran after the write, moved before it).
        # Only new rows reach the INSERT (its conflict clause stays as the guard); a changed
        # row's UPDATE sets only its own columns; an unchanged row writes and logs nothing.
        new, changed, unchanged = _classify_entity_rows(con, pid, write_rows)
        if new:
            bulk_write(
                con,
                f"INSERT INTO entities({_ENTITY_UPSERT_COLS}) "
                f"SELECT {_ENTITY_UPSERT_COLS} FROM {{view}} "
                f"{_ENTITY_UPSERT_CONFLICT}",
                _ENTITY_UPSERT_COLS.split(", "),
                new,
                types=_ENTITY_UPSERT_TYPES,
                view="_rmx_bulk_entities",
            )
        if changed:
            _write_changed_entities(con, changed)
        if touch_rows:
            bulk_write(
                con,
                "UPDATE entities SET updated_at = v.updated_at FROM {view} v "
                "WHERE entities.partition_id = v.partition_id "
                "AND entities.kind = v.kind AND entities.name = v.name",
                ["partition_id", "kind", "name", "updated_at"],
                touch_rows,
                types={"partition_id": "int64", "kind": "string",
                       "name": "string", "updated_at": "float64"},
                view="_rmx_bulk_entity_touch",
            )
        id_by_key = {(r[1], r[2]): eid for r, _d, eid, _c in changed}
        id_by_key.update({(r[1], r[2]): eid for r, eid, _c in unchanged})
        needs_concept = {(r[1], r[2]) for r, _d, _e, has_c in changed if not has_c}
        needs_concept.update((r[1], r[2]) for r, _e, has_c in unchanged if not has_c)
        if new:
            # The new rows' ids: one keyed read of just those keys.
            import pyarrow as pa
            ktbl = pa.table({
                "kind": pa.array([r[1] for r in new], type=pa.string()),
                "name": pa.array([r[2] for r in new], type=pa.string()),
            })
            con._duck.register("_rmx_id_keys", ktbl)
            try:
                id_rows = con._duck.execute(
                    "SELECT e.kind, e.name, e.id FROM entities e "
                    "JOIN _rmx_id_keys k "
                    "ON e.kind = k.kind AND e.name = k.name "
                    "WHERE e.partition_id = ?",
                    [pid],
                ).fetchall()
            finally:
                con._duck.unregister("_rmx_id_keys")
            id_by_key.update({(r[0], r[1]): r[2] for r in id_rows})
            needs_concept.update((r[1], r[2]) for r in new)
        keys = [(kind, name) for (kind, name, *_rest) in rows]
        ids: list[int] = [id_by_key[(k, n)] for (k, n) in keys]
        # Concepts need a row in the concepts table: a new concept row, or a stored one
        # missing it (no statement for the rest: a `DO NOTHING` per row is not free).
        concept_payload = []
        seen_c: set = set()
        for i in range(len(rows)):
            key = (rows[i][0], rows[i][1])
            if rows[i][0] == "concept" and key in needs_concept and key not in seen_c:
                seen_c.add(key)
                concept_payload.append((ids[i], (rows[i][4] or {}).get("description")))
        if concept_payload:
            bulk_write(
                con,
                "INSERT INTO concepts(id, description) "
                "SELECT id, description FROM {view} ON CONFLICT(id) DO NOTHING",
                ["id", "description"],
                concept_payload,
                types={"id": "int64", "description": "string"},
                view="_rmx_bulk_concepts",
            )
        wrote = {(r[1], r[2]) for r in new} | {(r[1], r[2]) for r, *_x in changed}
        if wrote or touch_rows or concept_payload:
            self._maybe_commit(con)
        for (kind, name, path, tldr, meta) in rows:
            if (kind, name) in wrote:
                self._log_event(
                    "entity",
                    kind=kind, name=name, path=path, tldr=tldr, meta=meta,
                )
        return ids

    def add_concept(
        self,
        name: str,
        description: str | None = None,
        protected: bool = False,
    ) -> int:
        canonical, variants = _concept_variants(name)
        cid = self.upsert_entity(
            kind="concept",
            name=canonical,
            meta={"description": description} if description else None,
            protected=protected,
        )
        for variant in variants:
            vid = self.upsert_entity(
                kind="concept",
                name=variant,
                meta={"description": f"alias of '{canonical}'"},
            )
            if vid != cid:
                self.link("same_as", vid, cid)
        return cid

    # ---- intuition memory layer (ADR-0001, Phase B) -----------------------

    def add_memory(
        self,
        name: str,
        content: str,
        mtype: str = "observation",
        tags: list[str] | None = None,
        metadata: dict | None = None,
        protected: bool = False,
        updated_at: "float | None" = None,
    ) -> int:
        """Upsert a memory entity + its memory_content sidecar in one shot.

        Returns the entity id. Re-running with the same name updates the
        content (preserving created_at, ratcheting updated_at). Tags and
        metadata are stored as JSON text — readers parse them on the way
        out via get_memory().

        When content/mtype/tags actually change, entities.updated_at is
        ratcheted too so `pending_embeddings` re-queues the row. A re-upsert
        that only rewrites metadata is a no-op for the embedding clock.

        `updated_at` is the content's AUTHORING time (23.1 R11.3 item 1, built by
        task-hook-writes-queue, L212, 2026-11-24). `None` -- every caller before it: the
        bridge, `memory add`, MCP, `upsert_subject` -- is the old behaviour exactly. Given,
        the write is skipped (nothing written, no event, the existing id returned) when the
        stored `memory_content.updated_at` is at least as new; otherwise the row is stored
        with it (`created_at` too on an INSERT). Why: since bug-309 the Stop hook's digest
        can reach the store twice -- its timed-out dial lands when the writer frees AND its
        queued entry is drained -- and a queued entry can be applied after a newer
        synchronous promote. Ordering every writer by authoring time, in this one place,
        makes either order end in the newest content and ONE `memory_content` event.
        `add_memory_checked` is the same write reporting whether it happened.
        """
        return self.add_memory_checked(
            name=name, content=content, mtype=mtype, tags=tags, metadata=metadata,
            protected=protected, updated_at=updated_at)[0]

    def add_memory_checked(
        self,
        name: str,
        content: str,
        mtype: str = "observation",
        tags: list[str] | None = None,
        metadata: dict | None = None,
        protected: bool = False,
        updated_at: "float | None" = None,
    ) -> "tuple[int, bool]":
        """`add_memory`, returning `(entity id, written)`. `written` is False only when the
        authoring-time guard skipped the write (`updated_at` given and the stored row is at
        least as new). The hook-writes drain needs the outcome to count `superseded`
        (task-hook-writes-queue D2, 2026-11-24); the guard itself lives only here, so the
        drain and the daemon's `memory_add` op obey the same rule."""
        if updated_at is not None:
            authored = float(updated_at)
            con = self._connect()
            held = con.execute(
                "SELECT e.id, mc.updated_at FROM entities e "
                "JOIN memory_content mc ON mc.entity_id = e.id "
                "WHERE e.partition_id=? AND e.kind='memory' AND e.name=?",
                (self.partition_id, name),
            ).fetchone()
            # Live writes skip a TIE: the timed-out dial and its queued entry carry one
            # authoring time, and the second to land must be a no-op (one row, one event).
            # Replay applies a tie in log order: a log only holds writes that happened (a
            # skipped live write logs nothing), so an equal-time later event is a later state
            # -- 26.2's path-refresh event keeps the row's `updated_at` and must still apply.
            # The same rule as `newest_by_ts` and the rebuild's winner: a tie goes to the
            # later line.
            if held is not None and held[1] is not None and (
                    float(held[1]) > authored if self._replay_mode
                    else float(held[1]) >= authored):
                return int(held[0]), False
        eid = self.upsert_entity(kind="memory", name=name, protected=protected)
        # `entities.updated_at` (the embedding clock below) keeps the wall time; only the
        # sidecar carries the authoring time.
        now = time.time()
        stamp = now if updated_at is None else float(updated_at)
        tags_json = json.dumps(tags) if tags else None
        meta_json = json.dumps(metadata) if metadata else None
        con = self._connect()
        # Memory bodies live in the sidecar, but `pending_embeddings` keys
        # staleness off entities.updated_at — and upsert_entity's no-op gate
        # never bumps it for memory (path/tldr/meta are all NULL here). So an
        # edited body would embed against its pre-edit vector forever. Detect a
        # real change to the EMBEDDED fields (content/mtype/tags — see
        # embedder._extract_memory) and ratchet the entity clock ourselves.
        # metadata is deliberately excluded: sync-disk rewrites source_mtime on
        # every scan, so gating on it would re-stale every row each cycle.
        prior = con.execute(
            "SELECT content, mtype, tags FROM memory_content WHERE entity_id=?",
            (eid,),
        ).fetchone()
        embed_changed = prior is None or (
            prior[0] != content or prior[1] != mtype or prior[2] != tags_json
        )
        con.execute(
            """
            INSERT INTO memory_content
                (entity_id, content, mtype, tags, metadata,
                 created_at, updated_at)
            VALUES (?,?,?,?,?,?,?)
            ON CONFLICT(entity_id) DO UPDATE SET
                content    = excluded.content,
                mtype      = excluded.mtype,
                tags       = excluded.tags,
                metadata   = excluded.metadata,
                updated_at = excluded.updated_at
            """,
            (eid, content, mtype, tags_json, meta_json, stamp, stamp),
        )
        if embed_changed:
            con.execute(
                "UPDATE entities SET updated_at=? WHERE id=?", (now, eid)
            )
        # `_maybe_commit`, not `con.commit()` (task 26.2, ch-bsd plan-26 r6-lite
        # n1, 2026-11-10): a bare commit inside an outer `transaction()` ended
        # it early, so the bridge's move refresh (this id-row write + its
        # legacy rows' `refresh_memory_source_path`) could not be one write.
        # Outside a transaction this still commits here.
        self._maybe_commit(con)
        # Log the body too. upsert_entity above logged the entity row, but the
        # sidecar content was previously unlogged — so log-replay / catch-up /
        # `rebuild --from-log` reconstructed memory entities WITHOUT bodies.
        # Replayed by `_apply_one_event` + `rebuild_index_from_log`.
        # `updated_at` rides in the event (R11.3 (a)): replay restores the authoring time,
        # not the replay's wall time, so an entry queued before a `rebuild --from-log`
        # still compares newer than the rebuilt row.
        self._log_event(
            "memory_content", kind="memory", name=name,
            content=content, mtype=mtype, tags=tags, metadata=metadata,
            updated_at=stamp,
        )
        return eid, True

    # ---- idempotency keys (task 24.2 R8, d10, d10b) ------------------------

    def recorded_idempotency(self, key: str) -> "dict | None":
        """The result recorded for `key`, or None when the key is absent. Read inside the keyed
        write's transaction, before the effect (`daemon._keyed_write`)."""
        row = self._connect().execute(
            "SELECT result_json FROM idempotency_keys WHERE key=?", (key,)).fetchone()
        if row is None:
            return None
        try:
            out = json.loads(row[0]) if row[0] else {}
        except (TypeError, ValueError):
            out = {}
        return out if isinstance(out, dict) else {"result": out}

    def record_idempotency(self, key: str, verb: str, result: "dict | None",
                           *, key_ts: "float | None" = None) -> dict:
        """THE insert of a settled key (R8): `(key, verb, key_ts, result_json)` in the CALLER's
        transaction, so the row commits with the effect or not at all. Returns the
        `idempotency` facts.log record, which the caller appends after its commit beside the
        effect's own events (d10b). A key already present is left as it is (the first answer
        is the answer)."""
        ts = time.time() if key_ts is None else float(key_ts)
        blob = json.dumps(result if result is not None else {}, sort_keys=True, default=str)
        con = self._connect()
        con.execute(
            "INSERT INTO idempotency_keys (key, verb, key_ts, result_json) VALUES (?,?,?,?) "
            "ON CONFLICT (key) DO NOTHING", (key, verb, ts, blob))
        self._maybe_commit(con)
        return {"op": "idempotency", "key": key, "verb": verb, "key_ts": ts,
                "result_json": blob}

    def prune_idempotency_keys(self, *, now: "float | None" = None,
                               keep_s: float = IDEMPOTENCY_RETENTION_S) -> int:
        """Drop key rows older than the retention (R8's 7 days); returns how many."""
        cut = (time.time() if now is None else float(now)) - keep_s
        con = self._connect()
        n = con.execute("SELECT count(*) FROM idempotency_keys WHERE key_ts < ?",
                        (cut,)).fetchone()[0]
        if n:
            con.execute("DELETE FROM idempotency_keys WHERE key_ts < ?", (cut,))
            self._maybe_commit(con)
        return int(n)

    def refresh_memory_source_path(self, eids: "list[int]", source_path: str) -> int:
        """Point `memory_content.metadata.source_path` of each row in `eids` at
        `source_path`, changing NOTHING else, and log each as a `memory_content`
        event. Returns the number of rows refreshed.

        WHY (task 26.2 AC-1b, ch-bsd plan-26 r5 s1, 2026-11-10): a store older
        than the `sync-disk` alias can hold a second, legacy row for one memory
        file (`source: memory_sync_disk`, named by `name:`) on the same
        `source_path`. When the bridge refreshes a moved file it refreshes these
        rows too; only the path moves -- the id, name, content, vector,
        `created_at`, flags and edges are untouched, and `updated_at` is NOT
        bumped (a path refresh is not an edit; 23.1 reads `updated_at` as the
        authoring time).

        Logged (r6-lite n1): a bare UPDATE emits no event, so `rebuild
        --from-log` would restore the OLD path. Each event carries the row's
        full sidecar (replay's `memory_content` branch re-runs `add_memory`
        with it, last-writer-wins by name) plus its stored `updated_at`
        (r6 cross-plan note from 23.1). Uses `_maybe_commit`, so inside the
        bridge's `transaction()` it is one write with the id-row refresh."""
        con = self._connect()
        done: list[tuple] = []
        for eid in eids:
            row = con.execute(
                "SELECT e.name, mc.content, mc.mtype, mc.tags, mc.metadata, mc.updated_at "
                "FROM entities e JOIN memory_content mc ON mc.entity_id = e.id "
                "WHERE e.id = ? AND e.kind = 'memory'", (int(eid),)).fetchone()
            if row is None:
                raise ValueError(f"refresh_memory_source_path: entity {eid} is not a "
                                 f"memory row with a memory_content sidecar")
            name, content, mtype, tags_json, meta_json, updated_at = row
            try:
                meta = json.loads(meta_json) if meta_json else {}
            except (TypeError, ValueError) as exc:
                raise ValueError(f"refresh_memory_source_path: memory {name!r} (id {eid}) "
                                 f"has unreadable metadata JSON: {exc}") from exc
            if not isinstance(meta, dict):
                raise ValueError(f"refresh_memory_source_path: memory {name!r} (id {eid}) "
                                 f"metadata is a {type(meta).__name__}, not an object")
            meta["source_path"] = source_path
            con.execute("UPDATE memory_content SET metadata = ? WHERE entity_id = ?",
                        (json.dumps(meta), int(eid)))
            tags = json.loads(tags_json) if tags_json else None
            done.append((name, content, mtype, tags, meta, updated_at))
        self._maybe_commit(con)
        for name, content, mtype, tags, meta, updated_at in done:
            self._log_event(
                "memory_content", kind="memory", name=name, content=content,
                mtype=mtype, tags=tags, metadata=meta, updated_at=updated_at,
            )
        return len(done)

    def get_memory(self, name_or_id: str | int) -> dict | None:
        """Resolve a memory by name (current partition) or id (any partition)
        and return entity + sidecar fields as a dict. Returns None if not
        found or if the row exists but isn't kind='memory'."""
        self._connect()
        if isinstance(name_or_id, int) or (
            isinstance(name_or_id, str) and name_or_id.isdigit()
        ):
            eid = int(name_or_id)
            ent_row = self._read().execute(
                "SELECT id, kind, name, partition_id FROM entities WHERE id=?",
                (eid,),
            ).fetchone()
        else:
            ent_row = self._read().execute(
                "SELECT id, kind, name, partition_id FROM entities "
                "WHERE partition_id=? AND kind='memory' AND name=?",
                (self._partition_id, name_or_id),
            ).fetchone()
        if ent_row is None or ent_row["kind"] != "memory":
            return None
        mc_row = self._read().execute(
            "SELECT content, mtype, tags, metadata, created_at, updated_at "
            "FROM memory_content WHERE entity_id=?",
            (ent_row["id"],),
        ).fetchone()
        prow = self._read().execute(
            "SELECT name FROM partitions WHERE id=?", (ent_row["partition_id"],),
        ).fetchone()
        return {
            "id": ent_row["id"],
            "name": ent_row["name"],
            "partition_id": ent_row["partition_id"],
            # The partition NAME of the row read (task 21.1 R10/R11): recall events and
            # `find_memory_any_partition`'s attached body carry it, never the bound one.
            "partition": prow["name"] if prow else None,
            "content": mc_row["content"] if mc_row else None,
            "mtype": mc_row["mtype"] if mc_row else None,
            "tags": json.loads(mc_row["tags"]) if mc_row and mc_row["tags"] else [],
            "metadata":
                json.loads(mc_row["metadata"])
                if mc_row and mc_row["metadata"] else {},
            "created_at": mc_row["created_at"] if mc_row else None,
            "updated_at": mc_row["updated_at"] if mc_row else None,
        }

    def item_meta(self, ids: "list[int]") -> "dict[int, dict]":
        """`{entity_id: {"kind", "name", "partition", "mtype"}}` for catalog rows, in ONE query —
        the partition NAME each row lives in (not the bound partition) and, for memory
        rows, the sidecar `mtype` (task 21.1 R10/R10a: recall events map kinds through it).
        Ids that are not catalog rows are absent. Read-only."""
        out: dict[int, dict] = {}
        ids = [int(i) for i in ids]
        for i in range(0, len(ids), 500):
            chunk = ids[i:i + 500]
            marks = ",".join("?" for _ in chunk)
            rows = self._read().execute(
                "SELECT e.id AS id, e.kind AS kind, e.name AS name, p.name AS partition, "
                "mc.mtype AS mtype "
                "FROM entities e JOIN partitions p ON p.id = e.partition_id "
                "LEFT JOIN memory_content mc ON mc.entity_id = e.id "
                f"WHERE e.id IN ({marks})", chunk).fetchall()
            for r in rows:
                out[int(r["id"])] = {"kind": r["kind"], "name": r["name"],
                                     "partition": r["partition"], "mtype": r["mtype"]}
        return out

    def find_memory_any_partition(self, name: str) -> dict | None:
        """Resolve a memory by NAME across ALL partitions (not just the active
        one) and return it via `get_memory(id)`. Used by `rmx context` to pull
        a mention neighbor's parent-doc body when that body lives in a
        different partition than the anchor (e.g. session cards live in
        `sessions-<project>` while the co-mention concept resolves in the
        project's memory/code partition). Read-only.

        A name can exist as a content-less stub in one partition and the full
        card in another (cross-partition mirrors of session/memory ids), so we
        pick the row with the LONGEST content — the real body — rather than
        the lowest partition_id, which can land on an empty mirror.

        The returned dict carries the chosen row's partition NAME (`partition`, task 21.1
        R11), so an attached body's event never takes the bound partition (bug-098)."""
        row = self._read().execute(
            "SELECT e.id FROM entities e "
            "LEFT JOIN memory_content mc ON mc.entity_id = e.id "
            "WHERE e.name=? AND e.kind='memory' "
            "ORDER BY length(COALESCE(mc.content, '')) DESC, e.partition_id "
            "LIMIT 1",
            (name,),
        ).fetchone()
        return self.get_memory(int(row["id"])) if row else None

    @staticmethod
    def _tag_filter_sql(
        tags: "list[str] | None", mode: str = "all",
    ) -> "tuple[str, list[Any]]":
        """Build a WHERE fragment that matches `mc.tags` (a json.dumps'd list)
        against `tags`. Uses a quoted LIKE (`%"tag"%`) so it matches whole
        tokens — `"git"` never matches inside `"github"`. `mode='all'` = AND
        (every tag present), `'any'` = OR. Returns ('', []) when no tags."""
        if not tags:
            return "", []
        clauses = ["mc.tags LIKE ?" for _ in tags]
        params: list[Any] = [f'%"{tg}"%' for tg in tags]
        joiner = " AND " if mode == "all" else " OR "
        return " AND (" + joiner.join(clauses) + ")", params

    def iter_memories(
        self, *, mtype: str | None = None, limit: int | None = None,
        tags: "list[str] | None" = None, tags_match: str = "all",
    ) -> Iterator[dict]:
        """Stream memories in the active partition (id ascending). `mtype`
        filters by sidecar mtype; `tags` filters by sidecar tags (AND when
        tags_match='all', OR when 'any'). None returns all kinds."""
        self._connect()
        sql = (
            "SELECT e.id, e.name, mc.content, mc.mtype, mc.tags, mc.metadata, "
            "       mc.created_at, mc.updated_at "
            "FROM entities e "
            "LEFT JOIN memory_content mc ON mc.entity_id = e.id "
            "WHERE e.partition_id=? AND e.kind='memory'"
        )
        params: list[Any] = [self._partition_id]
        if mtype is not None:
            sql += " AND mc.mtype = ?"
            params.append(mtype)
        tag_sql, tag_params = self._tag_filter_sql(tags, tags_match)
        sql += tag_sql
        params.extend(tag_params)
        sql += " ORDER BY e.id"
        if limit is not None:
            sql += f" LIMIT {int(limit)}"
        for row in self._read().execute(sql, params).fetchall():
            yield {
                "id": row["id"],
                "name": row["name"],
                "content": row["content"],
                "mtype": row["mtype"],
                "tags": json.loads(row["tags"]) if row["tags"] else [],
                "metadata":
                    json.loads(row["metadata"]) if row["metadata"] else {},
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
            }

    def search_memories(
        self, query: str, *, limit: int = 20,
        tags: "list[str] | None" = None, tags_match: str = "all",
    ) -> list[dict]:
        """Substring search over memory name + content (case-insensitive),
        optionally narrowed to `tags`. Returns rows newest-first. Intentionally
        lo-fi — the hybrid / BM25-fused recall path lives in `rmx memory recall`
        (ann_search op). This is the cheap symbolic fallback that works without
        the [dense] extra installed."""
        self._connect()
        like = f"%{query}%"
        tag_sql, tag_params = self._tag_filter_sql(tags, tags_match)
        sql = (
            "SELECT e.id, e.name, mc.content, mc.mtype, mc.tags, mc.metadata, "
            "       mc.created_at, mc.updated_at "
            "FROM entities e "
            "LEFT JOIN memory_content mc ON mc.entity_id = e.id "
            "WHERE e.partition_id=? AND e.kind='memory' "
            "  AND (lower(e.name) LIKE lower(?) OR lower(mc.content) LIKE lower(?)) "
            + tag_sql +
            " ORDER BY mc.updated_at DESC NULLS LAST "
            "LIMIT ?"
        )
        rows = []
        for r in self._read().execute(
            sql, (self._partition_id, like, like, *tag_params, int(limit)),
        ).fetchall():
            rows.append({
                "id": r["id"], "name": r["name"],
                # the partition the WHERE above read (task 21.1 R10)
                "partition": self._partition_name,
                "content": r["content"], "mtype": r["mtype"],
                "tags": json.loads(r["tags"]) if r["tags"] else [],
                "metadata":
                    json.loads(r["metadata"]) if r["metadata"] else {},
                "created_at": r["created_at"],
                "updated_at": r["updated_at"],
            })
        return rows

    # ---- subjects (durable face of an STM partition; ADR-0002) ----
    def upsert_subject(self, label: str, metadata: dict | None = None, *,
                       slug_prefix: str = "") -> dict:
        """Upsert a durable subject node (`mtype='subject'`) in the active
        partition. The STM-partition slug is the entity name (`subject_<slug>`);
        the human label lives in content + metadata. Protected so prune/vacuum
        never reaps a pursuit. Idempotent on the slug.

        `metadata` merges extra keys over the base `{label, slug}` — e.g.
        `memory compile` stamps `compiled_by` so a later run can tell its own
        derived subjects from hand-declared ones and re-file only its own.

        `slug_prefix` namespaces the identity (task 26.6 R-A, 2026-11-09): the
        identity IS the label slug, so a pattern-scope `daemon_ops` and a
        memory-scope `daemon_ops` were one row and each scope's compile re-filed
        the other's leaves (B3). The pattern scope passes `pattern_`."""
        from refmatrix.stm import subject_slug
        slug = f"{slug_prefix}{subject_slug(label)}"
        name = f"subject_{slug}"
        meta = {"label": label, "slug": slug, **(metadata or {})}
        eid = self.add_memory(
            name=name, content=label, mtype="subject",
            metadata=meta, protected=True,
        )
        return {"id": eid, "name": name, "slug": slug, "label": label}

    def link_part_of(self, leaf_id: int, subject_id: int) -> bool:
        """File a leaf memory under a subject via a `part-of` edge
        (entity=leaf → concept=subject). Ensures the linkage type exists."""
        self.add_linkage_type(
            "part-of", directed=True, description="entity is part of a container")
        return self.link("part-of", concept_id=subject_id, entity_id=leaf_id)

    def list_subjects(self) -> list[dict]:
        """Subject nodes in the active partition with leaf counts, most-recently
        -updated first."""
        self._connect()
        try:
            lid = self.get_linkage_id("part-of")
        except KeyError:
            lid = None
        rows = self._read().execute(
            "SELECT e.id, e.name, mc.metadata, mc.updated_at "
            "FROM entities e JOIN memory_content mc ON mc.entity_id=e.id "
            "WHERE e.partition_id=? AND e.kind='memory' AND mc.mtype='subject' "
            "ORDER BY mc.updated_at DESC",
            (self._partition_id,),
        ).fetchall()
        out = []
        for r in rows:
            leaves = 0
            if lid is not None:
                _row = self._read().execute(
                    "SELECT count(*) FROM entity_links "
                    "WHERE linkage_id=? AND concept_id=?",
                    (lid, r["id"]),
                ).fetchone()
                assert _row is not None  # COUNT(*) always returns one row
                leaves = _row[0]
            meta = json.loads(r["metadata"]) if r["metadata"] else {}
            out.append({
                "id": r["id"], "name": r["name"],
                "label": meta.get("label") or r["name"],
                "leaves": leaves, "updated_at": r["updated_at"],
                # Parsed metadata rides along so callers can tell a derived
                # subject (`compiled_by`) from a hand-declared one without a
                # second get_memory round-trip per row.
                "metadata": meta,
            })
        return out

    def subject_leaves(self, name_or_id: "str | int") -> list[dict]:
        """Memories filed under a subject (walk part-of: concept=subject →
        entity=leaf), newest first. Empty if the subject or linkage is
        unknown. Accepts a memory id, `subject_<slug>` name, or a bare label."""
        subj = self.get_memory(name_or_id)
        if subj is None and not str(name_or_id).isdigit():
            from refmatrix.stm import subject_slug
            subj = self.get_memory(f"subject_{subject_slug(str(name_or_id))}")
        if subj is None:
            return []
        try:
            lid = self.get_linkage_id("part-of")
        except KeyError:
            return []
        rows = self._read().execute(
            "SELECT el.entity_id FROM entity_links el "
            "JOIN memory_content mc ON mc.entity_id=el.entity_id "
            "WHERE el.linkage_id=? AND el.concept_id=? "
            "ORDER BY mc.updated_at DESC",
            (lid, subj["id"]),
        ).fetchall()
        out = []
        for r in rows:
            m = self.get_memory(int(r["entity_id"]))
            if m:
                out.append(m)
        return out

    def recent_memories(
        self, since_seconds: float | None = None, limit: int = 20,
        *, tags: "list[str] | None" = None, tags_match: str = "all",
    ) -> list[dict]:
        """Phase C2: return memories in the active partition ordered by
        `entities.created_at` DESC. When `since_seconds` is set, only
        include rows newer than `now - since_seconds`. Optionally narrowed to
        `tags`. Powers `rmx memory recall --recent --since <duration>` and the
        SessionStart / PreCompact hook templates."""
        import time as _time
        self._connect()
        sql = (
            "SELECT e.id, e.name, e.created_at AS entity_created_at, "
            "       mc.content, mc.mtype, mc.tags, mc.metadata, "
            "       mc.created_at, mc.updated_at "
            "FROM entities e "
            "LEFT JOIN memory_content mc ON mc.entity_id = e.id "
            "WHERE e.partition_id=? AND e.kind='memory'"
        )
        params: list[Any] = [self._partition_id]
        if since_seconds is not None and since_seconds > 0:
            sql += " AND e.created_at >= ?"
            params.append(_time.time() - since_seconds)
        tag_sql, tag_params = self._tag_filter_sql(tags, tags_match)
        sql += tag_sql
        params.extend(tag_params)
        sql += " ORDER BY e.created_at DESC LIMIT ?"
        params.append(int(limit))
        rows = []
        for r in self._read().execute(sql, params).fetchall():
            rows.append({
                "id": r["id"], "name": r["name"],
                # the partition the WHERE above read (task 21.1 R10)
                "partition": self._partition_name,
                "content": r["content"], "mtype": r["mtype"],
                "tags": json.loads(r["tags"]) if r["tags"] else [],
                "metadata":
                    json.loads(r["metadata"]) if r["metadata"] else {},
                "created_at": r["created_at"] or r["entity_created_at"],
                "updated_at": r["updated_at"],
            })
        return rows

    def forget_memory(self, name_or_id: str | int) -> bool:
        """Drop a memory entity + its sidecar + all entity_links it owns.
        Returns True if a row was removed, False if nothing matched.
        Defers all the bitmap/forward-index housekeeping to purge_entity;
        purge_entity also drops the memory_content row via the explicit
        DELETE we added in that path.

        Resolves the row WITHOUT reading its sidecar (task 26.2 r2, 2026-11-10):
        `get_memory` parses `metadata`, so a memory whose metadata does not
        parse -- the row `purge_path` refuses over (`MemoryOwnershipError`) --
        could not be forgotten, and the audited remedy for that refusal raised
        the same JSON error."""
        eid = self._memory_entity_id(name_or_id)
        if eid is None:
            return False
        blocks = self._memory_block_rows([eid])
        self.purge_entity(eid)
        self._purge_memory_blocks(blocks)
        return True

    def _memory_entity_id(self, name_or_id: str | int) -> "int | None":
        """The id of the `kind=memory` row `get_memory` would resolve (by id in
        any partition, by name in the active one), reading no sidecar."""
        self._connect()
        if isinstance(name_or_id, int) or (
            isinstance(name_or_id, str) and name_or_id.isdigit()
        ):
            row = self._read().execute(
                "SELECT id FROM entities WHERE id=? AND kind='memory'",
                (int(name_or_id),),
            ).fetchone()
        else:
            row = self._read().execute(
                "SELECT id FROM entities WHERE partition_id=? AND kind='memory' "
                "AND name=?",
                (self._partition_id, name_or_id),
            ).fetchone()
        return int(row["id"]) if row is not None else None

    def _memory_block_rows(
        self, memory_ids: "Iterable[int]"
    ) -> "list[tuple[int, str, str]]":
        """`(id, 'concept', name)` of every GMD block node the memories with
        `memory_ids` own, for a forget to purge with them (bug-302, 2026-11-24).

        WHY: a GMD memory's `{#anchor}` blocks are `kind=concept` rows named
        `<memory>#<anchor>` with `meta.doc` = the memory's name (ingest_gmd pass
        1), and every forget path dropped only the memory row. The blocks and
        their `mentions` edges outlived it (3 on the live dev store), so a NEW
        memory re-added under that name was credited the dead body through
        bug-300's by-name block join (bsd-b300 r1 s-1).

        A block is matched in the MEMORY'S OWN partition (an `id` forget may
        name another partition's row), by EXACT name prefix `<name>#` or by
        `meta.doc == name`, never by a SQL LIKE: `_` is a LIKE wildcard and
        memory ids contain it, so `a_b#%` would take `axb`'s blocks. A
        prefix-matched row whose readable `meta.doc` names a DIFFERENT doc is
        not this memory's (memory `a` vs a doc whose id is `a#b`). A row whose
        meta does not parse is decided by its name alone."""
        con = self._connect()
        out: dict[int, tuple[int, str, str]] = {}
        for mid in memory_ids:
            mem = con.execute(
                "SELECT partition_id, name FROM entities WHERE id=? AND kind='memory'",
                (int(mid),)).fetchone()
            if mem is None:
                continue
            pid, name = int(mem[0]), str(mem[1])
            prefix = f"{name}#"
            for eid, bname, meta in con.execute(
                    "SELECT id, name, meta FROM entities "
                    "WHERE partition_id=? AND kind='concept' "
                    "AND (substr(name, 1, ?) = ? OR instr(meta, ?) > 0)",
                    (pid, len(prefix), prefix, json.dumps(name))).fetchall():
                try:
                    m = json.loads(meta) if meta else {}
                except (TypeError, ValueError):
                    m = {}
                doc = m.get("doc") if isinstance(m, dict) else None
                if doc == name or (doc is None and str(bname).startswith(prefix)):
                    out[int(eid)] = (int(eid), "concept", str(bname))
        return sorted(out.values())

    def _purge_memory_blocks(self, blocks: "list[tuple[int, str, str]]") -> int:
        """Purge the block rows `_memory_block_rows` found (bug-302): one batched
        purge (one Lance drop, chunked SQL, a tombstone per row so a log replay
        drops them too). Counted on `memory_blocks_purged`, a running total the
        caller reads as a delta like `vector_delete_failures`, and every forget
        path reports it: never a silent removal."""
        if not blocks:
            return 0
        self._bulk_purge_ids(blocks)
        self.memory_blocks_purged = getattr(self, "memory_blocks_purged", 0) + len(blocks)
        return len(blocks)

    def memory_facets(self) -> dict:
        """Distinct mtypes + tags (with counts) for memories in the active
        partition — populates the UI filter dropdowns. Tags are stored as a
        JSON list per row, so they're unpacked + counted in Python."""
        self._connect()
        rows = self._read().execute(
            "SELECT mc.mtype, mc.tags FROM entities e "
            "JOIN memory_content mc ON mc.entity_id = e.id "
            "WHERE e.partition_id=? AND e.kind='memory'",
            (self._partition_id,),
        ).fetchall()
        from collections import Counter
        mtypes: Counter = Counter()
        tags: Counter = Counter()
        for r in rows:
            mtypes[r["mtype"] or "?"] += 1
            if r["tags"]:
                try:
                    for t in json.loads(r["tags"]):
                        tags[t] += 1
                except (json.JSONDecodeError, TypeError):
                    pass
        return {
            "mtypes": dict(mtypes.most_common()),
            "tags": dict(tags.most_common()),
            "total": len(rows),
        }

    def reclassify_memories(
        self, *, to_mtype: str, like: "str | None" = None,
        names: "list[str] | None" = None, from_mtype: "str | None" = None,
        dry_run: bool = False,
    ) -> dict:
        """Bulk-change the `mtype` of memories in the active partition.

        Selection (intersected): `like` (SQL glob on name, `*`→`%`), explicit
        `names`, and/or `from_mtype`. Re-logs each change so log-replay keeps
        the new mtype. Returns {matched, changed, names:[...], dry_run}."""
        con = self._connect()
        where = ["e.partition_id = ?", "e.kind = 'memory'"]
        params: list[Any] = [self._partition_id]
        if like:
            where.append("e.name LIKE ?")
            params.append(like.replace("*", "%"))
        if names:
            where.append("e.name IN (" + ",".join("?" * len(names)) + ")")
            params.extend(names)
        if from_mtype:
            where.append("mc.mtype = ?")
            params.append(from_mtype)
        rows = self._read().execute(
            "SELECT e.id, e.name FROM entities e "
            "JOIN memory_content mc ON mc.entity_id = e.id "
            "WHERE " + " AND ".join(where),
            params,
        ).fetchall()
        matched = [(r["id"], r["name"]) for r in rows]
        if dry_run or not matched:
            return {"matched": len(matched), "changed": 0,
                    "names": [n for _, n in matched], "dry_run": dry_run}
        now = time.time()
        for eid, _name in matched:
            con.execute(
                "UPDATE memory_content SET mtype=?, updated_at=? WHERE entity_id=?",
                (to_mtype, now, eid),
            )
        con.commit()
        # re-log each so rebuild-from-log preserves the reclassification
        for eid, name in matched:
            m = self.get_memory(int(eid))
            if m:
                self._log_event(
                    "memory_content", kind="memory", name=name,
                    content=m["content"] or "", mtype=to_mtype,
                    tags=m["tags"] or None, metadata=m["metadata"] or None,
                    updated_at=now,
                )
        return {"matched": len(matched), "changed": len(matched),
                "names": [n for _, n in matched], "dry_run": False}

    def retag_memory(
        self, name_or_id: "str | int", *,
        add: "list[str] | None" = None,
        remove: "list[str] | None" = None,
        replace: "list[str] | None" = None,
    ) -> "list[str] | None":
        """Mutate a memory's tags. `replace` sets the whole list; otherwise
        `remove` then `add` are applied to the current tags (order-preserving,
        deduped). Leaves content/mtype/protected/created_at untouched. Returns
        the new tag list, or None if the memory doesn't exist."""
        m = self.get_memory(name_or_id)
        if m is None:
            return None
        if replace is not None:
            new = list(dict.fromkeys(replace))
        else:
            rm = set(remove or [])
            new = [t for t in (m["tags"] or []) if t not in rm]
            for t in (add or []):
                if t not in new:
                    new.append(t)
        now = time.time()
        con = self._connect()
        con.execute(
            "UPDATE memory_content SET tags=?, updated_at=? WHERE entity_id=?",
            (json.dumps(new) if new else None, now, m["id"]),
        )
        con.commit()
        # Re-log the full sidecar so log-replay / rebuild keeps the new tags.
        self._log_event(
            "memory_content", kind="memory", name=m["name"],
            content=m["content"] or "", mtype=m["mtype"] or "observation",
            tags=new, metadata=m["metadata"] or None, updated_at=now,
        )
        return new

    def bulk_forget_memories(
        self,
        *,
        ids: "list[int] | None" = None,
        names: "list[str] | None" = None,
        mtypes: "list[str] | None" = None,
        dry_run: bool = False,
    ) -> dict:
        """Bulk-delete memory rows + sidecars + linkages.

        Selection is the UNION of any of:
          - `ids`: explicit entity-id list
          - `names`: explicit name list (resolved within the active partition)
          - `mtypes`: every memory whose sidecar mtype is in this list

        Resolution scope: name + mtype resolution is partition-scoped to
        prevent a stray purge from crossing into another project's
        memory rows. `ids` are global by entity-id (callers that want
        partition safety should pre-filter with `iter_memories`).

        `dry_run=True` returns the resolved id set + per-mtype counts
        without touching the catalog — exactly the same shape as the
        real run minus the row deletion.

        Returns `{forgotten: N, ids: [...], by_mtype: {mtype: count, ...},
        dry_run: bool}`.
        """
        con = self._connect()
        resolved_ids: set[int] = set()
        per_mtype: dict[str, int] = {}

        if ids:
            for eid in ids:
                resolved_ids.add(int(eid))
        if names:
            placeholders = ",".join("?" * len(names))
            for row in con.execute(
                f"SELECT id FROM entities "
                f"WHERE partition_id=? AND kind='memory' "
                f"  AND name IN ({placeholders})",
                [self._partition_id, *names],
            ).fetchall():
                resolved_ids.add(int(row["id"]))
        if mtypes:
            placeholders = ",".join("?" * len(mtypes))
            for row in con.execute(
                f"SELECT e.id FROM entities e "
                f"JOIN memory_content mc ON mc.entity_id = e.id "
                f"WHERE e.partition_id=? AND e.kind='memory' "
                f"  AND mc.mtype IN ({placeholders})",
                [self._partition_id, *mtypes],
            ).fetchall():
                resolved_ids.add(int(row["id"]))

        if not resolved_ids:
            return {
                "forgotten": 0, "ids": [], "by_mtype": {},
                "dry_run": dry_run,
            }

        id_list = sorted(resolved_ids)
        id_placeholders = ",".join("?" * len(id_list))
        for row in con.execute(
            f"SELECT mc.mtype, COUNT(*) AS n "
            f"FROM entities e "
            f"LEFT JOIN memory_content mc ON mc.entity_id = e.id "
            f"WHERE e.id IN ({id_placeholders}) "
            f"GROUP BY mc.mtype",
            id_list,
        ).fetchall():
            per_mtype[row["mtype"] or "(none)"] = int(row["n"])

        if dry_run:
            return {
                "forgotten": 0, "ids": id_list, "by_mtype": per_mtype,
                "dry_run": True,
            }

        # Batch the Lance side BEFORE the per-id catalog purges so a
        # 261-id forget pays one Lance open per kind (typically 1 — every
        # memory row is kind='memory') instead of 261. `purge_entity` is
        # then told to skip its per-id Lance drop via `_skip_lance=True`.
        ids_by_kind: dict[str, list[int]] = {}
        for row in con.execute(
            f"SELECT id, kind FROM entities "
            f"WHERE id IN ({id_placeholders})",
            id_list,
        ).fetchall():
            ids_by_kind.setdefault(row["kind"], []).append(int(row["id"]))
        failed0 = getattr(self, "vector_delete_failures", 0)
        self._drop_lance_for_purge_batch(ids_by_kind)

        # The memories' GMD block nodes go with them (bug-302); found before
        # the rows they are matched against are purged.
        blocks = self._memory_block_rows(id_list)
        for eid in id_list:
            self.purge_entity(eid, _skip_lance=True)
        blocks_purged = self._purge_memory_blocks(blocks)
        return {
            "forgotten": len(id_list), "ids": id_list,
            "by_mtype": per_mtype, "dry_run": False,
            "blocks_purged": blocks_purged,
            # ch-bsd r8 #s-1: a memory path; the failure reaches the caller.
            "vector_delete_failed":
                getattr(self, "vector_delete_failures", 0) - failed0,
        }

    def reinforcement_score(
        self, concept_id: int, *, now: float | None = None,
        halflife_days: float | None = None, cap: float | None = None,
    ) -> float:
        """Phase B5: signed per-concept reinforcement signal (decayed
        Σ reinforces.weight − Σ contradicts.weight). See
        `refmatrix.reinforcement` for the math and env-vars."""
        from refmatrix.reinforcement import reinforcement_score
        self._connect()
        return reinforcement_score(
            self, concept_id, now=now,
            halflife_days=halflife_days, cap=cap,
        )

    def reinforcement_scores(
        self, concept_ids: list[int], *, now: float | None = None,
        halflife_days: float | None = None, cap: float | None = None,
    ) -> dict[int, float]:
        """Batched form of reinforcement_score."""
        from refmatrix.reinforcement import reinforcement_scores
        self._connect()
        return reinforcement_scores(
            self, concept_ids, now=now,
            halflife_days=halflife_days, cap=cap,
        )

    def reinforcement_components(
        self, concept_id: int, *, now: float | None = None,
        halflife_days: float | None = None,
    ) -> list[dict]:
        """Per-row contribution breakdown for inspection / --explain."""
        from refmatrix.reinforcement import reinforcement_components
        self._connect()
        return reinforcement_components(
            self, concept_id, now=now, halflife_days=halflife_days,
        )

    def get_entity(self, kind: str, name: str) -> Entity | None:
        # Ensure schema/partition migration before going through the read path.
        self._connect()
        row = self._read().execute(
            "SELECT id, kind, name, path, tldr, meta, protected, noise "
            "FROM entities WHERE partition_id=? AND kind=? AND name=?",
            (self._partition_id, kind, name),
        ).fetchone()
        return self._row_to_entity(row) if row else None

    def get_entity_by_id(self, eid: int) -> Entity | None:
        # By-id lookup is intentionally cross-partition: entity ids are
        # globally unique, and call sites (logs, evidence, _name_of) need to
        # resolve any id they observe regardless of the active partition.
        self._connect()
        row = self._read().execute(
            "SELECT id, kind, name, path, tldr, meta, protected, noise "
            "FROM entities WHERE id=?", (eid,)
        ).fetchone()
        return self._row_to_entity(row) if row else None

    def resolve_entity(self, ref: str) -> Entity | None:
        """Resolve a string ref to an entity. Tries 'kind:name', then 'name'
        across kinds. The kind sweep includes 'memory' so `rmx context
        <memory-name>` lands the memory entity (and its body) instead of
        falling through to no-match."""
        if ":" in ref:
            kind, name = ref.split(":", 1)
            return self.get_entity(kind, name)
        for kind in ("concept", "code", "doc", "memory"):
            e = self.get_entity(kind, ref)
            if e:
                return e
        return self._doc_at_path_ref(ref)

    def _doc_at_path_ref(self, ref: str) -> "Entity | None":
        """The file-level doc whose path is `ref` (absolute, or relative to the project this
        store serves), when no entity is NAMED `ref`; None otherwise.

        bug-334 (task-I1.d AC-2, L329 (3), i1d-r1-S1): an authored GMD doc is now one entity,
        named by its `id:`, so the path ref a user or an agent types (`rmx context docs/x.md`,
        `rmx link a#b docs/x.md`) stopped reaching it; before, the markdown pass's path-named
        twin answered. `ingest_gmd._lenient_doc_id` promises that reference keeps working. Only
        a ref that looks like a path is looked up, and a file's section docs (`<rel>::<name>`)
        are not the file's doc."""
        if not ref or ("/" not in ref and Path(ref).suffix.lower() not in (".md", ".gmd")):
            return None
        p = Path(ref)
        if not p.is_absolute():
            p = self.root.parent / p
        cands = []
        for c in (str(p), str(p.resolve())):
            if c not in cands:
                cands.append(c)
        self._connect()
        row = self._read().execute(
            "SELECT id, kind, name, path, tldr, meta, protected, noise FROM entities "
            f"WHERE partition_id=? AND kind='doc' AND path IN ({', '.join('?' for _ in cands)}) "
            "AND name NOT LIKE '%::%' ORDER BY id LIMIT 1",
            (self._partition_id, *cands),
        ).fetchone()
        return self._row_to_entity(row) if row else None

    def resolve_concept_ids(self, name: str, strict: bool = False) -> list[int]:
        """Resolve a name to all matching concept entity ids.

        Default (`strict=False`): lookup by canonical_name — every concept
        whose canonicalized form equals canonicalize_name(`name`). Covers
        camelCase / PascalCase-with-leading-acronym / dash / space /
        digit-boundary variants in a single indexed SELECT against
        idx_entities_canonical. Used by the query/context/neighbors path so
        an LLM passing any surface form lands on the same set of mentions.

        Strict (`strict=True`): exact-name lookup only. Returned list has at
        most one id.

        Ids returned in a stable order (exact-name match first if present,
        then remaining canonical matches by entity id). Empty list if
        nothing matches."""
        from refmatrix.identifier import canonicalize_name

        if strict:
            e = self.get_entity("concept", name)
            return [e.id] if e else []

        self._connect()
        canon = canonicalize_name(name)
        rows = self._read().execute(
            "SELECT id, name FROM entities "
            "WHERE partition_id=? AND kind='concept' AND canonical_name=?",
            (self._partition_id, canon),
        ).fetchall()
        if not rows:
            return []
        # Surface exact-name match first so callers that downstream-truncate
        # still see the user's literal intent. Remaining ids in id order for
        # determinism.
        exact = [r[0] for r in rows if r[1] == name]
        others = sorted(r[0] for r in rows if r[1] != name)
        return exact + others

    def grep_evidence(self, pattern: str, *, regex: bool = False,
                      linkage: "str | None" = None, kind: "str | None" = None,
                      limit: "int | None" = 100,
                      ignore_case: bool = False, verify: bool = True,
                      verify_stats: "dict | None" = None,
                      word: bool = False) -> "list[dict]":
        """THE index-backed grep read: concepts whose name matches `pattern`,
        returned as their `linkage_evidence` rows.

        ONE implementation. This SQL existed in three copies — the daemon's
        `_op_grep_indexed` (matching regexes with `regexp_matches`), the CLI's
        direct branch and the CLI's replica branch (both with `~`) — which had
        already drifted in dialect. bug-058, bug-059 and bug-060 were each one
        rule implemented per render path; this is the same family on the read
        side and it does not get a fourth copy.

        bug-067: the substring match also consults `canonical_name`, and that is
        what makes a LEARNED concept findable by the query that created it.
        `add_concept` runs `_concept_variants`, which writes the canonical
        underscore row plus space/dash ALIAS rows as separate entities, while
        `_learn_grep_hits` attaches every piece of evidence to the canonical id:

            query/roaring bitmap   evidence=0    <- the literal the next grep seeks
            query/roaring-bitmap   evidence=0
            query/roaring_bitmap   evidence=10   <- where the evidence went

        Matching `c.name` alone therefore found an EMPTY concept and fell
        through to the tool floor on every repeat, so `rmx grep`'s promise that
        "future searches hit the index" held only for patterns whose literal
        form already was their canonical one. Measured over this project's 121
        repeated grep patterns: 24 of 76, and 0 of 18 multi-word ones.

        `canonicalize_name` is the same function `resolve_concept_ids` uses for
        the query/context/neighbors path — the read side of the identifier
        unification, finally applied to grep.

        A REGEX pattern is never canonicalized: a regex is not an identifier, and
        rewriting `^quer` into an identifier form would answer a question the
        caller did not ask.
        """
        from refmatrix.identifier import canonicalize_name

        variants = None
        if regex:
            preds = ["regexp_matches(c.name, ?)"]
            params: list = [pattern]
        else:
            preds = ["c.name ILIKE ?"]
            params = [f"%{pattern}%"]
            canon = canonicalize_name(pattern)
            if canon and canon != pattern.strip().lower():
                # The bridge is engaged, so verification must accept the
                # spellings it bridges to (ch-bsd r3 #b-3).
                variants = identifier_variant_regex(pattern)
                if variants is not None and word:
                    # `-w` bounds the bridged spelling too (#s-7).
                    variants = re.compile(rf"\b(?:{variants.pattern})\b",
                                          variants.flags)
                # SEGMENT-ANCHORED, not a bare substring (bug-070).
                #
                # This predicate exists to bridge a SPELLING: `roaring bitmap`
                # -> `roaring_bitmap`, `error:` -> `error`. As
                # `canonical_name ILIKE '%error%'` it also joined every
                # `error`-family concept, so on a real src+docs store
                # `rmx grep 'error:'` drew 74 evidence rows from 26 DISTINCT
                # concepts — `keyword/errors`, `keyword/eoferror`,
                # `keyword/brokenpipeerror` — when the caller asked for
                # something narrower.
                #
                # Two narrower predicates were MEASURED and rejected
                # (`docs/measurements/grep-canonical-breadth.md`):
                #   * plain equality lost every multi-word pattern (10 of 16
                #     stopped getting an index answer), because a concept's
                #     canonical name is namespace-prefixed —
                #     `keyword_roaring_bitmap`, not `roaring_bitmap`;
                #   * anchoring on `c.name`'s post-slash tail lost
                #     `replica bundle`, whose concept is
                #     `keyword/_replica_bundle` — a leading underscore the
                #     name carries and the canonical form folds away.
                # The trailing SEGMENT of the canonical name is the form that
                # keeps the bridge: `error:` draws 5 concepts instead of 26,
                # and reachability over the same 132-pattern workload is
                # identical on every metric (42 first-call index answers, 46
                # taught, precision median 1.000).
                #
                # `_` and `%` are LIKE wildcards, so the canon is ESCAPED:
                # unescaped, `%_build_context` would also match
                # `keyword_buildXcontext`.
                esc = (canon.replace("\\", "\\\\")
                            .replace("_", "\\_").replace("%", "\\%"))
                preds.append("(c.canonical_name = ? OR c.canonical_name "
                             "LIKE ? ESCAPE '\\')")
                params.append(canon)
                params.append(f"%\\_{esc}")
        where = ["(" + " OR ".join(preds) + ")"]
        if linkage:
            where.append("lt.name = ?")
            params.append(linkage)
        if kind:
            where.append("e.kind = ?")
            params.append(kind)
        # DISTINCT because the canonical and its aliases can both match: a hit
        # must not be returned once per spelling. bug-058's symptom was exactly
        # this shape — 1000 rows covering ~100 distinct lines.
        sql = (
            "SELECT DISTINCT e.path AS path, e.name AS entity_name, "
            "       ev.line AS line, lt.name AS linkage, c.name AS concept_name "
            "FROM linkage_evidence ev "
            "JOIN entities e ON e.id = ev.entity_id "
            "JOIN entities c ON c.id = ev.concept_id "
            "JOIN linkage_types lt ON lt.id = ev.linkage_id "
            "WHERE " + " AND ".join(where) +
            # A TOTAL order (ch-bsd r4 #b-1): `(path, line)` ties whenever
            # several concepts share one line, and a non-total order is not
            # stable between two reads. Every selected column is in the key.
            " ORDER BY e.path, ev.line, lt.name, c.name, e.name"
        )
        capped = limit is not None and limit > 0
        self._connect()

        def _fetch(page_sql: str, page_params: list) -> list:
            rows = self._read().execute(page_sql, tuple(page_params)).fetchall()
            return [{"path": r[0], "entity": r[1], "line": r[2],
                     "linkage": r[3], "concept": r[4]} for r in rows]

        if not verify:
            if capped:
                # Omitted rather than passed as NULL when there is no cap: a
                # drop-in read of named paths has its cap deliberately off
                # (bug-058), and `LIMIT NULL` is not portable.
                return _fetch(sql + " LIMIT ?", params + [limit])
            return _fetch(sql, params)
        # VERIFY each row against the real line (bug-074). The predicate above
        # picks the right CONCEPTS; it cannot know that a concept's evidence
        # points at a symbol's `def` line rather than the token's line, nor
        # that `ILIKE` threw the caller's case away. One line read per distinct
        # file, cached, and far cheaper than the tool floor this read exists to
        # avoid. Opt out with `verify=False` for a caller that wants concept
        # provenance rather than grep-shaped hits.
        #
        # The cap counts VERIFIED rows (ch-bsd r3 #b-1). Verifying after a SQL
        # `LIMIT` spent the cap on `def`-line rows verification then dropped:
        # on the live replica `rmx grep error` returned 13 of 96 real matches
        # with exit 0 and nothing on stderr — bug-058's silent short read.
        #
        # ONE read, verified LAZILY until `limit + 1` rows are kept (ch-bsd r4
        # #b-1). The r3 fix paged `LIMIT ? OFFSET ?`, which over a tie-prone
        # order duplicated one row and lost another at each page boundary, and
        # was up to 11x slower than a single read (1004 ms vs 87 ms on the
        # replica): the SELECT is cheap, the line reads are not, so the line
        # reads are what stop early. The `+ 1` lets `stats["capped"]` say the
        # cap bit without verifying the rest.
        stats = verify_stats if verify_stats is not None else {}
        rows = _fetch(sql, params)
        # Ordered on the RESOLVED path before the lazy cap (ch-bsd r6 #m-2).
        # The SQL order sorts the stored spelling and `/` sorts before `s`, so
        # the cap took every absolute-spelled row first and one file spelled
        # both ways printed as two runs out of line order. Joining a path is
        # cheap; the line reads stay lazy.
        base = self.root.parent
        for r in rows:
            p = r["path"]
            if p and not Path(p).is_absolute():
                r["path"] = str(base / p)
        rows.sort(key=lambda r: (r["path"] or "", r["line"] or 0, r["linkage"] or "",
                                 r["concept"] or "", r["entity"] or ""))
        cap = int(limit) if capped else None
        out = verify_evidence_rows(rows, pattern, regex=regex,
                                   ignore_case=ignore_case, variants=variants,
                                   word=word, stats=stats,
                                   base=self.root.parent,
                                   stop_after=(cap + 1) if cap else None)
        stats["capped"] = cap is not None and len(out) > cap
        if cap is not None:
            stats["kept"] = min(len(out), cap)
            return out[:cap]
        return out

    def resolve_concept_ids_many(
        self, names: "list[str]", *, all_partitions: bool = False,
    ) -> "dict[str, list[int]]":
        """Batched `resolve_concept_ids(strict=False)` — one indexed SELECT for
        a whole bag of query terms instead of one per term.

        `content_rank` calls this once per natural-language ref. Per-term it
        cost ~3.3 ms and a 16-term question spent 52.9 ms here, more than every
        other stage of the query combined once doclen and the leaf index were
        cached. The per-term SELECT is already index-backed; the cost is
        16 round trips, not the lookup.

        Same contract as the singular form: exact-name match first, remaining
        canonical matches in id order. `all_partitions` (task U1 L280 (2), 2026-11-26) drops the
        partition filter: a prompt recall runs bound to the MEMORY partition, while the concepts
        its prompt names live in the project's, and its `cue` wants the latter."""
        from refmatrix.identifier import canonicalize_name

        names = [n for n in (names or []) if n]
        if not names:
            return {}
        self._connect()
        canon_of = {n: canonicalize_name(n) for n in names}
        wanted = sorted({c for c in canon_of.values() if c})
        if not wanted:
            return {n: [] for n in names}
        by_canon: dict[str, list[tuple[int, str]]] = {}
        CHUNK = 900   # bounded IN-list: one prepared statement per 900 ids
        r = self._read()
        for i in range(0, len(wanted), CHUNK):
            part = wanted[i:i + CHUNK]
            ph = ",".join("?" * len(part))
            scope_sql, scope_args = (("", ()) if all_partitions
                                     else ("partition_id=? AND ", (self._partition_id,)))
            for row in r.execute(
                f"SELECT id, name, canonical_name FROM entities "
                f"WHERE {scope_sql}kind='concept' "
                f"AND canonical_name IN ({ph})",
                (*scope_args, *part),
            ):
                by_canon.setdefault(str(row[2]), []).append((int(row[0]), str(row[1])))
        out: dict[str, list[int]] = {}
        for n in names:
            rows = by_canon.get(canon_of[n], [])
            exact = [i for i, nm in rows if nm == n]
            others = sorted(i for i, nm in rows if nm != n)
            out[n] = exact + others
        return out

    def same_as_audit(self, limit: int = 20) -> dict:
        """Read-only health report on `same_as` — the identifier variant-
        unification edges (`_concept_variants`: space/dash forms linked to the
        underscore canonical).

        The variant-expansion query path (`resolve_concept_ids`) unifies via
        the `canonical_name` column, NOT these edges, so they carry no query
        weight; their only risk is the audit's #6 concern — a silent over-merge
        fusing DISTINCT symbols. A legitimate `same_as` edge connects surface
        variants of ONE identifier, so both endpoints share a `canonical_name`.
        An edge whose endpoints have DIFFERENT canonical_names is the tripwire:
        it means `canonicalize_name` collapsed two distinct identifiers. Empty
        `divergent` = healthy. Reports edge count + variants-per-canonical
        distribution so growth stays observable (it should be ~2/concept)."""
        self._connect()
        r = self._read()
        _erow = r.execute(
            "SELECT count(*) FROM entity_links el JOIN linkage_types lt "
            "ON lt.id=el.linkage_id WHERE lt.name='same_as'"
        ).fetchone()
        assert _erow is not None  # COUNT(*) always returns one row
        edges = _erow[0]
        dist = r.execute(
            "SELECT cnt, count(*) FROM ("
            "  SELECT el.entity_id, count(*) cnt FROM entity_links el "
            "  JOIN linkage_types lt ON lt.id=el.linkage_id AND lt.name='same_as' "
            "  GROUP BY el.entity_id) GROUP BY cnt ORDER BY cnt"
        ).fetchall()
        _div_where = (
            "JOIN linkage_types lt ON lt.id=el.linkage_id AND lt.name='same_as' "
            "JOIN entities v ON v.id=el.concept_id "
            "JOIN entities c ON c.id=el.entity_id "
            "WHERE v.canonical_name IS NOT NULL AND c.canonical_name IS NOT NULL "
            "  AND v.canonical_name <> c.canonical_name"
        )
        _drow = r.execute(
            f"SELECT count(*) FROM entity_links el {_div_where}"
        ).fetchone()
        assert _drow is not None  # COUNT(*) always returns one row
        divergent_count = _drow[0]
        sample = r.execute(
            "SELECT v.name, v.canonical_name, c.name, c.canonical_name "
            f"FROM entity_links el {_div_where} LIMIT ?",
            (limit,),
        ).fetchall()
        return {
            "edges": edges,
            "distribution": {int(k): int(v) for k, v in dist},
            "divergent_count": divergent_count,
            "divergent": [
                {"variant": s[0], "variant_canon": s[1],
                 "canonical": s[2], "canonical_canon": s[3]}
                for s in sample
            ],
        }

    # ---- dense vector wrappers (Lance-backed) -----------------------------
    #
    # The [dense] optional extra (pylance + numpy) is required for any of
    # these to do real work. They lazy-import refmatrix.vectors so installs
    # without the extra never pay the import cost. Calling without the extra
    # raises ImportError with a clear message; the daemon catches that and
    # surfaces it as a graceful "dense not installed" response.

    def _vector_store(self, dim: int,
                      partition: str | None = None) -> "LanceVectorStore":
        """Return a LanceVectorStore for <root>/vectors/<partition>/. `dim`
        must match the embedder's output dimension; mismatch raises.

        With `partition=None` (default) the Store's bound partition is
        used and the handle is cached. With `partition` set and != bound,
        a one-shot non-cached handle is returned — the daemon binds to
        ONE partition for its writes, but Lance datasets are filesystem-
        addressable so reads can reach any partition without re-binding.
        The cache invariant only covers the bound-partition handle.
        """
        from refmatrix.vectors import LanceVectorStore

        if partition is not None and partition != self._partition_name:
            return LanceVectorStore(
                self.root / "vectors", partition=partition, dim=dim,
            )
        existing = getattr(self, "_vs", None)
        if existing is not None:
            if existing.dim != dim or existing.partition != self._partition_name:
                raise ValueError(
                    "LanceVectorStore re-init with different dim/partition "
                    f"({existing.dim}/{existing.partition} -> {dim}/"
                    f"{self._partition_name}); reopen Store first"
                )
            return existing
        vroot = self.root / "vectors"
        vs = LanceVectorStore(vroot, partition=self._partition_name, dim=dim)
        self._vs = vs
        return vs

    def upsert_vector(
        self,
        entity_ids,
        vectors,
        *,
        kind: str,
        dim: int,
        mark_embedded: bool = True,
    ) -> None:
        """Persist `vectors` (N x dim) for `entity_ids` into the Lance
        dataset for this Store's partition + the given `kind`. When
        `mark_embedded=True` (default) also stamps `entities.vectors_updated_at`
        for those ids so `rmx embed --incremental` knows they're current.
        """
        vs = self._vector_store(dim)
        vs.upsert_vectors(list(entity_ids), vectors, kind=kind)
        if mark_embedded and len(entity_ids) > 0:
            import time as _t
            now = _t.time()
            con = self._connect()
            placeholders = ",".join("?" * len(entity_ids))
            # Stamp WHICH partition the vectors landed in, alongside the
            # freshness timestamp. `pending_embeddings` re-queues a row whose
            # recorded partition no longer matches the store's active one —
            # so vectors written to the wrong partition self-heal on the next
            # embed instead of being masked forever by the timestamp guard.
            con.execute(
                f"UPDATE entities SET vectors_updated_at = ?, "
                f"vectors_partition = ? WHERE id IN ({placeholders})",
                [now, self.partition_name, *list(entity_ids)],
            )
            con.commit()

    def ann_search(
        self,
        query_vec,
        k: int,
        *,
        dim: int,
        kinds=None,
        candidate_ids=None,
        partition: str | None = None,
    ) -> list[tuple[int, float]]:
        """Dense ANN search via Lance. Returns `[(entity_id, distance), ...]`
        sorted by L2 distance ascending. `kinds=None` searches every
        kind that has a Lance dataset under the target partition.
        `candidate_ids` (optional) narrows the ANN scan to those ids —
        the hybrid retrieval pre-filter.

        `partition` overrides the Store's bound partition for this call so
        a daemon bound to `local` can still serve memory recall against
        `intuition` (paired-subsystem isolation lives at the partition
        level, not at the daemon level)."""
        vs = self._vector_store(dim, partition=partition)
        return vs.ann_search(
            query_vec, k=k, kinds=kinds, candidate_ids=candidate_ids,
        )

    def read_vectors(
        self, *, kind: str, partition: str | None = None,
        ids: "Iterable[int] | None" = None,
    ):
        """Bulk-read `(ids, matrix)` for a kind's Lance dataset. Read-only —
        used by corpus-wide work (clustering, offline rerank) that needs every
        vector at once rather than a per-query ANN probe.

        The handle is built directly rather than through `_vector_store` on
        purpose: that helper caches per (dim, partition) and would poison the
        cache with the placeholder dim used here. The read path infers dim
        from the dataset, so no Embedder — and no model load — is involved.
        """
        from refmatrix.vectors import LanceVectorStore

        vs = LanceVectorStore(
            self.root / "vectors",
            partition=partition or self._partition_name,
            dim=0,
        )
        return vs.read_vectors(kind=kind, ids=ids)

    def gc_vectors(
        self, *, kinds: list[str] | None = None, dim: int,
        dry_run: bool = False,
    ) -> dict[str, dict]:
        """Remove vectors whose entity_id no longer exists in the catalog
        for this Store's partition+kind.

        Forget / purge ops drop catalog rows but leave vectors behind in
        the per-kind lance dataset. Those orphans then surface in
        `ann_search` top-k with score but no resolvable name — and the
        JSON output of `memory recall` silently drops them, masquerading
        as a "no recall hits" result.

        The INVERSE leak is repaired too: a catalog row whose
        `vectors_updated_at` is set but which has no vector in Lance. That
        row is invisible to `pending_embeddings` (its clock looks current), so
        `rmx embed` reports nothing pending while dense retrieval silently
        cannot see the entity — a permanent, self-concealing hole. Clearing
        the stamp re-queues it. Partition merges produce these in bulk, since
        colliding entities are remapped to new ids while their vectors stay
        keyed by the old ones.

        Returns a `{kind: {"orphans": N, "missing": N, "kept": N,
        "dry_run": bool}}` map.
        """
        vs = self._vector_store(dim)
        if kinds is None:
            kinds = vs.kinds_on_disk()
        out: dict[str, dict] = {}
        con = self._connect()
        for kind in kinds:
            lance_ids = vs.list_ids(kind=kind)
            # Catalog ids for this partition+kind, and which of them claim a
            # vector. Runs even with an empty dataset: "no vectors at all but
            # every row claims one" is the worst case of this leak, not a
            # reason to skip the check.
            rows = con.execute(
                "SELECT id, vectors_updated_at FROM entities "
                "WHERE partition_id=? AND kind=?",
                (self._partition_id, kind),
            ).fetchall()
            catalog_ids = {int(r[0]) for r in rows}
            claimed = {int(r[0]) for r in rows if r[1] is not None}
            have = set(lance_ids)
            missing = sorted(claimed - have)
            if missing and not dry_run:
                # Batched: a per-id UPDATE loop over a large kind is exactly
                # the shape that gets a fat daemon jetsammed.
                for start in range(0, len(missing), 500):
                    chunk = missing[start:start + 500]
                    ph = ",".join("?" * len(chunk))
                    con.execute(
                        f"UPDATE entities SET vectors_updated_at = NULL "
                        f"WHERE id IN ({ph})",
                        chunk,
                    )
                con.commit()
            if not lance_ids:
                out[kind] = {"orphans": 0, "missing": len(missing),
                             "kept": 0, "dry_run": dry_run}
                continue
            orphans = [i for i in lance_ids if i not in catalog_ids]
            if orphans and not dry_run:
                vs.drop_for(orphans, kind=kind)
            out[kind] = {
                "orphans": len(orphans),
                "missing": len(missing),
                "kept": len(lance_ids) - len(orphans),
                "dry_run": dry_run,
            }
        return out

    def drop_vectors(self, entity_ids, *, kind: str, dim: int) -> int:
        """Remove vectors for `entity_ids` from the kind's Lance dataset.
        Used when purge_path / purge_entity drop the relational row."""
        vs = self._vector_store(dim)
        n = vs.drop_for(entity_ids, kind=kind)
        # Clear the embedded timestamp so future `rmx embed` re-emits if
        # the entity row still exists.
        if n > 0:
            con = self._connect()
            placeholders = ",".join("?" * len(list(entity_ids)))
            con.execute(
                f"UPDATE entities SET vectors_updated_at = NULL "
                f"WHERE id IN ({placeholders})",
                list(entity_ids),
            )
            con.commit()
        return n

    def _lance_for_purge(self, kind: str, n: int, *, partition: "str | None" = None):
        """`lance`, or None -- and None is ALWAYS a counted, printed failure.

        Every caller asks only after finding the (partition, kind) table on
        disk, so None means `n` rows are left behind. A lance that IS installed
        but fails to import (a missing transitive dependency under `python -I`:
        `typing_inspection`) is a failure (ch-bsd r7 #s-2); so is a lance that
        is not installed at all (no [dense] extra) while the table exists --
        written by an interpreter that had it, purged by one that does not.
        That branch returned None in silence and both purge paths read it as
        "nothing to delete" (bug-216 remedy r6 M1, ruling L103)."""
        import importlib.util
        if importlib.util.find_spec("lance") is None:
            self._note_vector_delete_failure(kind, n, ModuleNotFoundError(
                "lance is not installed (no [dense] extra) but the vector table exists"),
                partition=partition)
            return None
        try:
            import lance
        except Exception as e:  # noqa: BLE001 — named and counted below
            self._note_vector_delete_failure(kind, n, e, partition=partition)
            return None
        return lance

    def _note_vector_delete_failure(self, kind: str, n: int, exc: BaseException, *,
                                    partition: "str | None" = None) -> None:
        """A failed vector delete leaves `n` orphan vectors for purged ids. The
        catalog purge still proceeds (the row must go), so the failure is
        PRINTED with its remedy and COUNTED on `vector_delete_failures`, which
        sync / prune / fold report (ch-bsd r7 #s-2: it was `except: pass`). The
        message names the table, `<partition>/<kind>.lance` (default: the bound
        partition), and says the rows were left behind."""
        import sys as _sys
        part = partition or self._partition_name
        self.vector_delete_failures = getattr(self, "vector_delete_failures", 0) + n
        print(f"rmx: vector delete FAILED for {n} {kind} id(s) in partition "
              f"{part!r} (table {part}/{kind}.lance; {type(exc).__name__}: {exc}); "
              f"their vector rows were left behind, orphaned until `rmx embed --gc` "
              f"reaps them (which needs a working `import lance`)", file=_sys.stderr)

    def _drop_lance_for_purge(self, entity_id: int, kind: str) -> bool:
        """Drop entity_id's vector from its (partition, kind) Lance dataset.
        Paired with `purge_entity` so a DuckDB row deletion also clears the
        corresponding dense vector instead of leaving an orphan for the next
        `embed --gc`.

        Quiet only when there is nothing to delete: the dataset directory is
        absent (kind never embedded in this partition). When the table exists,
        every failure -- `lance` not installed (no [dense] extra), a lance that
        will not import, a delete that raises -- is printed and counted
        (`_note_vector_delete_failure`, via `_lance_for_purge` for the first
        two) and the catalog purge proceeds (bug-216 remedy r6 M1: "`lance`
        not installed" was wrongly listed as nothing to delete).

        Returns True when a delete was issued, False otherwise.
        """
        path = self.root / "vectors" / self._partition_name / f"{kind}.lance"
        if not path.exists():
            return False
        lance = self._lance_for_purge(kind, 1)
        if lance is None:
            return False
        try:
            ds = lance.dataset(str(path))
            ds.delete(f"id = {int(entity_id)}")
            return True
        except Exception as e:  # noqa: BLE001 — named and counted
            self._note_vector_delete_failure(kind, 1, e)
            return False

    def _drop_lance_for_purge_batch(
        self, ids_by_kind: "dict[str, list[int]]",
    ) -> int:
        """Batched form of `_drop_lance_for_purge`, in the BOUND partition: one
        delete per kind (bug-085). Since bug-085 it is the only vector delete on
        file re-sync, concept fold, noise prune and bulk memory forget. A failed
        delete is printed and counted (`_note_vector_delete_failure`); quiet only
        when there is nothing to delete. Returns the rows actually removed."""
        return self._delete_vector_groups(
            {(self._partition_name, kind): ids for kind, ids in ids_by_kind.items()})["deleted"]

    def drop_vector_rows(self, rows: "Iterable") -> dict:
        """Delete Lance vector rows named as `(partition, kind, id)`: ONE batched
        delete per (partition, kind) table (bug-085). Returns `{"deleted": rows
        actually removed, "tables": tables touched, "errors": [...]}`; a failed
        table is named in `errors` and counted, never swallowed.

        `replica_merge` (bug-216 remedy r3 M1 + r4, rulings L97 / L99) passes
        the rows whose OWNER the merge changed (`merge_slots`' `vector_rows`):
        both slots' tables at a fresh-moved id, the moved entity's table at its
        fresh id, and the id an A loser vacated. The vector there was another
        entity's; deleted, a dense read misses it until `rmx embed` (the merge
        marks those ids unembedded) writes the right one."""
        groups: "dict[tuple[str, str], list[int]]" = {}
        for pname, kind, eid in rows:
            groups.setdefault((str(pname), str(kind)), []).append(int(eid))
        return self._delete_vector_groups(groups)

    def _delete_vector_groups(self, groups: "dict[tuple[str, str], list[int]]") -> dict:
        """The one executor behind both deletes above: per (partition, kind),
        `vectors.delete_vector_rows` (THE IN-list delete). Failures named,
        counted on `vector_delete_failures`, and returned."""
        from refmatrix.vectors import delete_vector_rows
        out: dict = {"deleted": 0, "tables": 0, "errors": []}
        for (pname, kind), gids in sorted(groups.items()):
            if not gids:
                continue
            path = self.root / "vectors" / pname / f"{kind}.lance"
            if not path.exists():
                continue
            lance = self._lance_for_purge(kind, len(gids), partition=pname)
            if lance is None:
                # The table EXISTS (checked above), so rows are left behind:
                # printed and counted by `_lance_for_purge`, and named in
                # `errors`, which the replica merge turns into
                # `vector_delete_error` and a non-zero exit (bug-216 remedy r5 M1,
                # ruling L101: r4 dropped this line and the skip went silent).
                out["errors"].append(f"{pname}/{kind}.lance: lance unavailable; "
                                     f"{len(gids)} vector(s) not deleted")
                continue
            try:
                out["deleted"] += delete_vector_rows(lance, path, gids)
                out["tables"] += 1
            except Exception as e:  # noqa: BLE001 — named, counted and returned
                self._note_vector_delete_failure(kind, len(gids), e, partition=pname)
                out["errors"].append(f"{pname}/{kind}.lance: {type(e).__name__}: {e}")
        return out

    def _pending_embeddings_where(
        self, kinds: "list[str] | None",
    ) -> "tuple[str, list]":
        """The WHERE for "this row's vector is missing or stale", once.

        Shared by `pending_embeddings` and `pending_embeddings_count` so the
        list and the COUNT cannot drift — this repo's recurring defect is one
        rule implemented per call path (bug-058/059/060, and the grep read SQL
        that existed in three divergent copies until bug-067).
        """
        sql = (
            "FROM entities "
            "WHERE partition_id = ? "
            "AND (vectors_updated_at IS NULL "
            "     OR vectors_updated_at < updated_at "
            "     OR (vectors_partition IS NOT NULL "
            "         AND vectors_partition != ?))"
        )
        params: list = [self._partition_id, self.partition_name]
        if kinds:
            in_list = ",".join("?" * len(kinds))
            sql += f" AND kind IN ({in_list})"
            params.extend(kinds)
        return sql, params

    def pending_embeddings(
        self, *, kinds: list[str] | None = None, limit: int | None = None
    ) -> list[tuple[int, str, str]]:
        """Return `(id, kind, name)` for entities whose vector is missing or
        stale: `vectors_updated_at` is NULL or older than `updated_at`, OR whose
        vectors were recorded against a DIFFERENT partition than this store's
        active one (`vectors_partition` set but mismatched — the fingerprint of
        a vector written to the wrong partition; re-queue so it self-heals).
        A NULL `vectors_partition` (rows embedded before this column existed) is
        trusted, so the migration does not trigger a mass re-embed.
        Filtered to `kinds` when provided. `limit` caps the result.

        NOT the way to ask "how many are left" — a `limit` makes the LENGTH of
        this result a capped number, and reading it as a count is ch-bsd r1
        #b-1: `len(pending_embeddings(limit=1))` is 0-or-1 by construction and
        was reported to operators as the remaining row count. Use
        `pending_embeddings_count`.
        """
        con = self._connect()
        where, params = self._pending_embeddings_where(kinds)
        sql = "SELECT id, kind, name " + where + " ORDER BY id"
        if limit is not None:
            sql += f" LIMIT {int(limit)}"
        rows = con.execute(sql, params).fetchall()
        return [(r[0], r[1], r[2]) for r in rows]

    def pending_embeddings_count(self, *, kinds: list[str] | None = None) -> int:
        """How many rows still need a vector — a REAL count (ch-bsd r1 #b-1).

        `_op_embed` reported `len(pending_embeddings(limit=1))`, so every
        surface that printed "N left" could only ever print 0 or 1. At a drain
        cap the operator read "2048 embedded, 1 still without vectors" with
        thousands outstanding, and "1 left" is exactly the reading that makes
        someone skip `rmx embed --kinds memory` — leaving memory rows durable
        and unreachable, which is bug-065's own harm.

        A COUNT over the same predicate, not a materialised list: the caller
        wants the number, and pulling N rows to measure N is the cost the
        `limit=1` was dodging in the first place.
        """
        where, params = self._pending_embeddings_where(kinds)
        row = self._connect().execute("SELECT count(*) " + where,
                                      params).fetchone()
        return int(row[0]) if row else 0

    def rebuild_entities_indexes(self) -> dict:
        """Rebuild the `entities` table with fresh PRIMARY KEY / UNIQUE
        constraints and its secondary indexes — the 2026-09-14 offline
        recipe (see memory `project_refmatrix_entities_index_crashloop_0914`)
        as a store method, so an index PHANTOM (a leaf the ART index still
        holds for a row that is gone: `Failed to delete all rows from
        index`, `duplicate key` on a re-insert) is repaired in-band instead
        of by hand. DuckDB rebuilds indexes from the table on CREATE, so
        CREATE new → INSERT … SELECT → DROP → RENAME → CREATE INDEX drops
        the phantom. Aborts (`RepairAbort`) when the table holds real
        duplicate groups on `(partition_id, kind, name)` or `id`: that is
        data, not an index, and needs an operator. Returns
        `{rows, indexes, constraints}`. Runs under the caller's writer
        lock; CHECKPOINTs at the end.

        DROP TABLE is safe here because the DuckDB schema declares no FOREIGN
        KEYs (duckdb_catalog.py's header note): nothing cascades from
        `entities`. (A guard refused the rebuild on the second backend, whose
        cascading FOREIGN KEYs would have wiped concepts, memory bodies and
        links, ch-bsd plan-4 r1 #b-5; task S1, 2026-11-19, deleted both.)"""
        con = self._connect()
        dups = con.execute(
            "SELECT partition_id, kind, name, COUNT(*) AS n FROM entities "
            "GROUP BY partition_id, kind, name HAVING COUNT(*) > 1"
        ).fetchall()
        if dups:
            sample = ", ".join(f"({r[0]},{r[1]},{r[2]!r})x{r[3]}" for r in dups[:5])
            raise RepairAbort(
                f"{len(dups)} real duplicate group(s) on (partition_id, kind, name): "
                f"{sample} — not an index phantom; resolve by hand before rebuilding")
        dup_ids = con.execute(
            "SELECT id, COUNT(*) AS n FROM entities GROUP BY id HAVING COUNT(*) > 1"
        ).fetchall()
        if dup_ids:
            raise RepairAbort(
                f"{len(dup_ids)} duplicate id(s) in entities (e.g. {dup_ids[0][0]}) — "
                f"not an index phantom; resolve by hand before rebuilding")
        cols = con.execute(
            "SELECT column_name, data_type, is_nullable, column_default "
            "FROM information_schema.columns WHERE table_name='entities' "
            "ORDER BY ordinal_position").fetchall()
        existing_idx = [r[0] for r in con.execute(
            "SELECT index_name FROM duckdb_indexes() WHERE table_name='entities'"
        ).fetchall()]
        names = [c[0] for c in cols]
        defs = []
        for name, dtype, nullable, default in cols:
            if name == "id":
                d = f"DEFAULT {default}" if default else ""
                defs.append(f"id INTEGER PRIMARY KEY {d}".rstrip())
                continue
            line = f"{name} {dtype}"
            if str(nullable).upper() == "NO":
                line += " NOT NULL"
            if default is not None and str(default).upper() != "NULL":
                line += f" DEFAULT {default}"
            defs.append(line)
        defs.append("CHECK (kind IN ('doc', 'code', 'concept', 'memory'))")
        defs.append("UNIQUE(partition_id, kind, name)")
        collist = ", ".join(names)
        # The standard secondary indexes; `canonical` only where the column
        # exists (pre-0.3.3 catalogs). Recreated by name so a rebuild never
        # changes which indexes a store carries.
        wanted = [
            ("idx_entities_kind", "kind"), ("idx_entities_path", "path"),
            ("idx_entities_partition", "partition_id"),
            ("idx_entities_protected", "protected"), ("idx_entities_noise", "noise"),
        ]
        if "canonical_name" in names:
            wanted.append(("idx_entities_canonical", "partition_id, kind, canonical_name"))
        con.execute("DROP TABLE IF EXISTS entities_new")
        con.execute(f"CREATE TABLE entities_new ({', '.join(defs)})")
        con.execute(f"INSERT INTO entities_new ({collist}) SELECT {collist} FROM entities")
        n = con.execute("SELECT COUNT(*) FROM entities_new").fetchone()[0]
        con.execute("DROP TABLE entities")
        con.execute("ALTER TABLE entities_new RENAME TO entities")
        for idx, expr in wanted:
            con.execute(f"CREATE INDEX IF NOT EXISTS {idx} ON entities({expr})")
        con.commit()
        try:
            con.execute("CHECKPOINT")
        except Exception:
            pass
        return {"rows": int(n), "indexes": len(wanted),
                "constraints": ["PRIMARY KEY", "UNIQUE"],
                "indexes_before": sorted(existing_idx)}

    def repair_entity_links_index(self) -> dict:
        """Drop + recreate `idx_entity_links_lk_concept` to defend against
        DuckDB secondary-index drift after bulk DELETEs (prune_noise --drop,
        purge_entity on high-degree concepts, SIGKILL+WAL replay).

        Returns `{"recreated": True, "row_count": N}` on success. Cheap (~1s
        on a 100k-entity_links table). Idempotent — safe to run repeatedly.

        Background: DuckDB's b-tree secondary indexes can disagree with the
        underlying table after a multi-row DELETE. Symptom is a fatal error
        on the next op that touches the index: 'Failed to delete all rows
        from index. Only deleted X out of N rows'. Once that fires, the
        database is invalidated until restart. This method is the
        documented self-heal and is wired into `Daemon` startup so every
        daemon spawn has a clean index."""
        con = self._connect()
        n = con.execute("SELECT COUNT(*) FROM entity_links").fetchone()[0]
        con.execute("DROP INDEX IF EXISTS idx_entity_links_lk_concept")
        con.execute(
            "CREATE INDEX idx_entity_links_lk_concept "
            "ON entity_links(linkage_id, concept_id)"
        )
        con.commit()
        return {"recreated": True, "row_count": n}

    def _backfill_canonical_name_if_needed(self) -> None:
        """Populate canonical_name for any concept rows where it's NULL.

        Runs once after schema upgrade (the ALTER TABLE adds the column as
        NULL). Idempotent: subsequent calls see no NULL rows and skip.
        Pulls all matching rows into Python to compute canonicalize_name —
        cheap because there's at most ~100k concept entities in a typical
        repo and the computation is regex-only."""
        from refmatrix.identifier import canonicalize_name

        con = self._connect()
        rows = con.execute(
            "SELECT id, name FROM entities "
            "WHERE kind='concept' AND canonical_name IS NULL"
        ).fetchall()
        if not rows:
            return
        payload = [(canonicalize_name(name), eid) for (eid, name) in rows]
        # One set-based UPDATE (bug-178): this runs on every DuckDB writer
        # open, where a per-row executemany held the writer lock for N
        # statements on an upgraded store.
        bulk_write(
            con,
            "UPDATE entities SET canonical_name = v.canonical_name "
            "FROM {view} v WHERE entities.id = v.id",
            ["canonical_name", "id"],
            payload,
            types={"canonical_name": "string", "id": "int64"},
            view="_rmx_bulk_canonical",
        )
        con.commit()

    def iter_entities(self, kind: str | None = None) -> Iterator[Entity]:
        self._connect()
        sql = (
            "SELECT id, kind, name, path, tldr, meta, protected, noise "
            "FROM entities WHERE partition_id=?"
        )
        params: tuple = (self._partition_id,)
        if kind:
            sql += " AND kind=?"
            params = (self._partition_id, kind)
        for row in self._read().execute(sql, params):
            yield self._row_to_entity(row)

    def _name_of(self, eid: int) -> tuple[str, str] | None:
        """Look up (kind, name) for an entity id. Used by the logger to write
        name-keyed events instead of branch-local IDs."""
        self._connect()
        row = self._read().execute(
            "SELECT kind, name FROM entities WHERE id=?", (eid,)
        ).fetchone()
        return (row["kind"], row["name"]) if row else None

    @staticmethod
    def _row_to_entity(row: Any) -> Entity:  # backend.py's `_DuckRow`
        keys = row.keys()
        return Entity(
            id=row["id"],
            kind=row["kind"],
            name=row["name"],
            path=row["path"],
            tldr=row["tldr"],
            meta=json.loads(row["meta"]) if row["meta"] else {},
            protected=bool(row["protected"]) if "protected" in keys else False,
            noise=bool(row["noise"]) if "noise" in keys else False,
        )

    # ---- linkage types -----------------------------------------------------

    def add_linkage_type(
        self, name: str, directed: bool = True, description: str | None = None
    ) -> int:
        name = _canonical_verb(name)
        con = self._connect()
        cur = con.execute(
            "INSERT OR IGNORE INTO linkage_types(name, directed, description) VALUES (?,?,?)",
            (name, 1 if directed else 0, description),
        )
        self._maybe_commit(con)
        # Log the registration so `rmx rebuild --from-log` can replay
        # custom linkage types before any link events that reference
        # them. Without this, a fresh-DB replay fails the moment it
        # hits a link for a non-default verb (e.g. GMD's part-of).
        self._log_event("linkage_type", name=name, directed=1 if directed else 0,
                        description=description or "")
        if cur.lastrowid:
            return cur.lastrowid
        row = con.execute("SELECT id FROM linkage_types WHERE name=?", (name,)).fetchone()
        return row[0]

    def get_linkage_id(self, name: str) -> int:
        name = _canonical_verb(name)
        self._connect()
        row = self._read().execute(
            "SELECT id FROM linkage_types WHERE name=?", (name,)
        ).fetchone()
        if row is None:
            raise KeyError(f"unknown linkage type: {name}. Use add-linkage-type first.")
        return row[0]

    def list_linkages(self) -> list[dict]:
        self._connect()
        rows = self._read().execute(
            "SELECT id, name, directed, description FROM linkage_types ORDER BY name"
        ).fetchall()
        return [dict(r) for r in rows]

    def merge_verb_alias(self, legacy: str, canon: str) -> dict:
        """Fold a legacy linkage verb into its canonical twin across BOTH the
        relational forward index (entity_links, linkage_evidence) and the
        per-partition bitmap fragments, then drop the orphan linkage_type.

        Idempotent: returns `{merged: False}` once `legacy` is gone. The
        relational re-point carries a NOT EXISTS guard so the
        UNIQUE(entity_id, linkage_id, concept_id) never collides — a legacy
        edge duplicating an existing canonical edge is simply dropped. Bitmap
        bits are partition-blind (`_pack` of global ids), so the legacy
        fragment ORs into canon verbatim. Must run on a directly-opened writer
        Store (daemon down), not a DaemonWriter proxy."""
        con = self._connect()
        legacy_row = con.execute(
            "SELECT id, directed FROM linkage_types WHERE name=?", (legacy,)
        ).fetchone()
        if not legacy_row:
            return {"legacy": legacy, "canon": canon, "merged": False,
                    "edges": 0, "evidence": 0, "fragments": 0}
        legacy_id, legacy_dir = legacy_row[0], legacy_row[1]
        # Ensure the canonical linkage_type exists (inherit directedness).
        canon_row = con.execute(
            "SELECT id FROM linkage_types WHERE name=?", (canon,)
        ).fetchone()
        if canon_row:
            canon_id = canon_row[0]
        else:
            canon_id = self.add_linkage_type(canon, directed=bool(legacy_dir))
            con = self._connect()
        # --- relational: entity_links (re-point, dedup on the UNIQUE) ---
        edges = con.execute(
            "SELECT count(*) FROM entity_links WHERE linkage_id=?", (legacy_id,)
        ).fetchone()[0]
        con.execute(
            "INSERT INTO entity_links(entity_id, linkage_id, concept_id, weight) "
            "SELECT e.entity_id, ?, e.concept_id, e.weight FROM entity_links e "
            "WHERE e.linkage_id=? AND NOT EXISTS ("
            "  SELECT 1 FROM entity_links c WHERE c.entity_id=e.entity_id "
            "    AND c.linkage_id=? AND c.concept_id=e.concept_id)",
            (canon_id, legacy_id, canon_id),
        )
        con.execute(
            "DELETE FROM entity_links WHERE linkage_id=?", (legacy_id,)
        )
        # --- relational: linkage_evidence (no UNIQUE; plain re-point) ---
        evid = con.execute(
            "SELECT count(*) FROM linkage_evidence WHERE linkage_id=?",
            (legacy_id,),
        ).fetchone()[0]
        con.execute(
            "UPDATE linkage_evidence SET linkage_id=? WHERE linkage_id=?",
            (canon_id, legacy_id),
        )
        # --- bitmaps: OR each partition's legacy fragment into canon ---
        frags = self._merge_fragment_all_partitions(legacy, canon)
        # --- drop the orphan linkage_type ---
        con.execute("DELETE FROM linkage_types WHERE id=?", (legacy_id,))
        self._maybe_commit(con)
        con.commit()
        return {"legacy": legacy, "canon": canon, "merged": True,
                "edges": edges, "evidence": evid, "fragments": frags}

    def _read_legacy_fragment_raw(self, linkage_raw: str) -> "BitMap64 | None":
        """Load a bitmap fragment by its RAW (non-canonicalized) key in the
        active partition. Needed only by the alias merge: `_load_fragment`
        canonicalizes its key, so it can no longer reach a legacy fragment."""
        con = self._connect()
        row = con._duck.execute(
            "SELECT blob FROM bitmap_fragments "
            "WHERE partition_id=? AND linkage=?",
            [self._partition_id, linkage_raw],
        ).fetchone()
        if not row or row[0] is None:
            return None
        return BitMap64.deserialize(bytes(row[0]))

    def _drop_legacy_fragment_raw(self, linkage_raw: str) -> None:
        """Delete a legacy fragment by RAW key in the active partition + evict
        any cache entry under that key."""
        self._connect()._duck.execute(
            "DELETE FROM bitmap_fragments WHERE partition_id=? AND linkage=?",
            [self._partition_id, linkage_raw],
        )
        self._fragments.pop(linkage_raw, None)

    def _merge_fragment_all_partitions(self, legacy: str, canon: str) -> int:
        """OR every partition's `legacy` bitmap fragment into its `canon`
        fragment, then delete the legacy fragment. Returns the count of
        partitions whose legacy fragment held bits."""
        con = self._connect()
        parts = [r[0] for r in con.execute(
            "SELECT name FROM partitions"
        ).fetchall()]
        n = 0
        for pname in parts:
            with self.with_partition(pname):
                legacy_bits = self._read_legacy_fragment_raw(legacy)
                if legacy_bits is None or len(legacy_bits) == 0:
                    self._drop_legacy_fragment_raw(legacy)
                    continue
                canon_frag = self._load_fragment(canon)
                canon_frag |= legacy_bits
                self._dirty_fragments.add(_canonical_verb(canon))
                self.flush_fragments()
                self._drop_legacy_fragment_raw(legacy)
                n += 1
        return n

    # ---- bitmaps (Pilosa-style fragments) ---------------------------------

    def _load_fragment(self, linkage: str) -> BitMap64:
        """Return the in-memory BitMap64 for a linkage, lazy-loading on first
        access. Mutating the returned object is fine — call flush_fragments()
        (or close()) to persist.

        A fragment persists as a BLOB row in `bitmap_fragments` keyed by
        (partition_id, linkage); it is lazy-loaded by SELECT.
        """
        linkage = _canonical_verb(linkage)
        if self._txn_frag_saved is not None:
            self._txn_keep_fragment(linkage)
        if linkage in self._fragments:
            return self._fragments[linkage]
        self._connect()  # ensures partition_id is resolved
        row = self._read_raw_blob(linkage)
        frag = BitMap64.deserialize(row) if row else BitMap64()
        self._fragments[linkage] = frag
        return frag

    def _read_raw_blob(self, linkage: str) -> bytes | None:
        """Fetch the raw bitmap blob for (active partition,
        linkage), or None if no row exists. Split out so the deserialization
        and BitMap64() fallback live in _load_fragment."""
        con = self._connect()
        row = con._duck.execute(
            "SELECT blob FROM bitmap_fragments "
            "WHERE partition_id = ? AND linkage = ?",
            [self._partition_id, linkage],
        ).fetchone()
        return bytes(row[0]) if row and row[0] is not None else None

    def flush_fragments(self) -> None:
        """Write any dirty linkage fragments to their backing store. Idempotent.

        Also drops the content_rank read caches (BM25 N/avgdl, doclen, the
        namespaced-leaf index). This is the natural batch boundary: the daemon
        calls it after ingest and on close, so a long-lived Store recomputes
        those denominators once per write batch instead of once per read.

        Each dirty fragment's BLOB is UPSERTed into the `bitmap_fragments`
        table; an empty fragment's row is deleted.
        """
        self._invalidate_content_rank_caches()
        bindings = self._dirty_bindings()
        if not bindings:
            return
        # Flush every binding's dirty set under its OWN partition (bug-105):
        # rebind to each in turn, then restore the caller's binding.
        prev = (self._partition_id, self._partition_name)
        try:
            for pid, pname in bindings:
                self._partition_id, self._partition_name = pid, pname
                self._flush_current_binding()
        finally:
            self._partition_id, self._partition_name = prev

    def _flush_current_binding(self) -> None:
        """Persist the dirty fragments of the currently bound partition."""
        if not self._dirty_fragments:
            return
        self._flush_fragments_duckdb()

    def _flush_fragments_duckdb(self) -> None:
        """The persistence path for flush_fragments: UPSERT (or DELETE on
        empty) the BLOB row for each dirty linkage in the active partition."""
        con = self._connect()
        pid = self._partition_id
        for raw in list(self._dirty_fragments):
            # A dirtied entry may be a raw alias (e.g. `related_to`); the cache
            # + blob key are canonical, so fold before lookup/persist.
            linkage = _canonical_verb(raw)
            frag = self._fragments.get(linkage)
            if frag is None:
                self._dirty_fragments.discard(raw)
                continue
            if len(frag) == 0:
                con._duck.execute(
                    "DELETE FROM bitmap_fragments "
                    "WHERE partition_id = ? AND linkage = ?",
                    [pid, linkage],
                )
            else:
                con._duck.execute(
                    "INSERT INTO bitmap_fragments(partition_id, linkage, blob) "
                    "VALUES (?, ?, ?) "
                    "ON CONFLICT(partition_id, linkage) DO UPDATE "
                    "SET blob = excluded.blob",
                    [pid, linkage, frag.serialize()],
                )
            self._dirty_fragments.discard(raw)

    def _read_all_fragment_rows(self) -> "dict[tuple[int, str], BitMap64]":
        """Every persisted fragment as {(partition_id, linkage): BitMap64}."""
        con = self._connect()
        out: dict = {}
        for pid, linkage, blob in con._duck.execute(
            "SELECT partition_id, linkage, blob FROM bitmap_fragments"
        ).fetchall():
            out[(int(pid), linkage)] = BitMap64.deserialize(bytes(blob))
        return out

    def _unread_fragment_dirs(self) -> "list[str]":
        """Every on-disk fragment layout dir under the store, which nothing in this rmx reads:
        `fragments/<partition>/` (`<linkage>.rb64`, the second backend's layout) and the older
        `bitmaps/<linkage>/` (`<concept id>.rb`). Each subdir is named, and the layout root
        itself when it holds loose files. Their bits are not in the catalog; `repair_fragments`
        leaves them in place and names them (`unread_dirs`), so an operator sees data the
        store is not serving.

        Why (bsd-s1 r1 #b-1 and #s-1, ruling L191, 2026-11-19): S1 first kept the two
        `_connect` file moves because the writer open reached them on DuckDB, but their only
        product was another unread layout, and the `bitmaps/` move deleted its `.rb` originals.
        Both moves went; this report is the honest residue, and it now names `bitmaps/` too.
        (Until S1 the repair read `fragments/` on the second backend and named only the dirs of
        partitions the catalog did not know, bug-105 r2 #s2-1.)"""
        out: list[str] = []
        for layout in (self.root / "fragments", self.root / "bitmaps"):
            if not layout.is_dir():
                continue
            children = sorted(layout.iterdir())
            if any(c.is_file() for c in children):
                out.append(str(layout))
            out.extend(str(c) for c in children if c.is_dir())
        return out

    def _write_all_fragment_rows(self, rows: "dict[tuple[int, str], BitMap64]") -> None:
        """Replace EVERY persisted fragment with `rows` (empty bitmaps are not written)."""
        con = self._connect()
        con._duck.execute("DELETE FROM bitmap_fragments")
        for (pid, linkage), bm in sorted(rows.items()):
            if len(bm):
                con._duck.execute(
                    "INSERT INTO bitmap_fragments(partition_id, linkage, blob) "
                    "VALUES (?, ?, ?)", [pid, linkage, bm.serialize()])

    def repair_fragments(self, *, dry_run: bool = True,
                         manifest_dir: "Path | None" = None,
                         id_map: "dict[int, int] | None" = None) -> dict:
        """Rebuild every bitmap fragment so each bit sits in its entity's partition (bug-105).

        The partition-agnostic fragment cache (fixed in this release) left three kinds of
        damage: bits of one partition's entities flushed into another partition's row,
        `entity_links` rows whose bit never reached the right row, and bits for entities that
        no longer exist. A census of a copy of the live read snapshot (2026-10-14) found
        538,094 foreign bits, 120,759 links missing from their fragment and 466,163 dead-entity
        bits — and also 74 own-partition bits and 442 foreign bits that exist ONLY in fragment
        rows, with no `entity_links` row. So a plain rebuild from `entity_links` would lose
        real bits; this repair is a union that loses none:

            new(p, L) = bits of entity_links for partition p and linkage L
                        ∪ every fragment bit of L, from any row, whose entity lives in p

        The only bits removed are those whose entity id is absent from `entities`, or whose
        concept id is absent from both `entities` and `concepts` (a dead concept); they are
        written to a JSONL manifest (`dropped_hex` = serialized BitMap64 per (partition,
        linkage)) before anything changes, so the drop is restorable. `dry_run=True` (the
        default) computes and reports, writes the manifest, changes nothing.

        `id_map` (old entity id -> new id) is applied to BOTH halves of every fragment bit before
        it is classified: `merge_partition` passes its collisions, whose SRC ids are gone from
        every table but the fragments (bug-105 r3 #s3-1), so their bits move instead of being
        dropped as dead.

        Caller holds the writer lock (the daemon op does)."""
        import json as _json

        if not dry_run:
            self.flush_fragments()
        con = self._connect()
        ent_part = dict(con.execute("SELECT id, partition_id FROM entities").fetchall())
        # A concept id is ANY entity id: typed edges and has-part use doc/memory/code entities as
        # the concept, and only kind='concept' entities have a `concepts` row (r2 #b2-2 — the
        # concepts-only test called 4,025 live bits dead on a copy). Alive = in either table.
        concept_ids = {int(r[0]) for r in con.execute("SELECT id FROM concepts").fetchall()}
        concept_ids.update(int(i) for i in ent_part)
        names = {int(i): n for i, n in con.execute(
            "SELECT id, name FROM partitions").fetchall()}
        lk = {int(i): _canonical_verb(n) for i, n in con.execute(
            "SELECT id, name FROM linkage_types").fetchall()}
        mask = (1 << _CONCEPT_SHIFT) - 1

        new: dict = {}
        added_from_links = 0
        links_skipped = 0
        links_dead_concept = 0
        links_dead_entity = 0
        for eid, lid, cid in con.execute(
            "SELECT entity_id, linkage_id, concept_id FROM entity_links"
        ).fetchall():
            pid = ent_part.get(eid)
            if pid is None or lid not in lk:
                links_skipped += 1  # counted, never silent (memory-path rule)
                # The orphan-row share of links_skipped, named on its own (bug-111 r1 #1): these
                # rows await plan 22's audited removal (the `dangling-link` class, task 22.1a R1
                # + 22.2 R9, d9an) and must stay visible until it runs.
                links_dead_entity += pid is None
                continue
            if int(cid) not in concept_ids:
                # bug-111: the same liveness gate the fragment half applies below. Without it an
                # orphan entity_links row (its concept deleted by a path that bypassed
                # purge_entity) came back as a bit on every apply and every dry run re-flagged it
                # as dropped_dead_concept. The row itself is left alone (its removal is plan 22's
                # `dangling-link` class, task 22.1a R1 + 22.2 R9, d9an) and stays visible here.
                links_dead_concept += 1
                continue
            new.setdefault((int(pid), lk[lid]), BitMap64()).add(self._pack(cid, eid))

        old = self._read_all_fragment_rows()
        if dry_run:
            # A dry run must not write (audit #m-1): overlay unflushed cache bits instead of
            # flushing them, so the report still sees what the next flush would persist.
            for (pid, pname), dirty in self._dirty_by_binding.items():
                cache = self._fragment_cache.get((pid, pname), {})
                for raw in dirty:
                    bm = cache.get(_canonical_verb(raw))
                    if bm is not None and pid is not None:
                        old[(int(pid), _canonical_verb(raw))] = BitMap64(bm)
        remapped_bits = 0
        if id_map:
            remapped: dict = {}
            for key, bm in old.items():
                # r5 #s5-2: visible; overlaps kept/moved, pre-dedup
                remapped[key], n = remap_fragment(bm, id_map)
                remapped_bits += n
            old_for_change = old
            old = remapped
        else:
            old_for_change = old
        moved = dropped_dead = dropped_dead_concept = kept = 0
        dropped: dict = {}
        for (pid, linkage), bm in old.items():
            canon = _canonical_verb(linkage)
            for bit in bm:
                tp = ent_part.get(bit & mask)
                if tp is None:
                    dropped.setdefault((pid, linkage), BitMap64()).add(bit)
                    dropped_dead += 1
                    continue
                if (bit >> _CONCEPT_SHIFT) not in concept_ids:
                    # The concept is gone (audit #s-2: all 410 "fragment-only" bits on the
                    # repaired copy had a dead concept). Dropped into the manifest too.
                    dropped.setdefault((pid, linkage), BitMap64()).add(bit)
                    dropped_dead_concept += 1
                    continue
                key = (int(tp), canon)
                if int(tp) != pid or canon != linkage:
                    moved += 1
                else:
                    kept += 1
                new.setdefault(key, BitMap64()).add(bit)
        # Bits that were in NO old row at all: restored purely from entity_links.
        old_all = BitMap64()
        for bm in old.values():
            old_all |= bm
        for bm in new.values():
            added_from_links += len(bm - old_all)

        changed = {k for k in set(old_for_change) | set(new)
                   if old_for_change.get(k, BitMap64()) != new.get(k, BitMap64())}
        manifest = None
        if dropped:
            mdir = Path(manifest_dir) if manifest_dir else self.root / "backups"
            mdir.mkdir(parents=True, exist_ok=True)
            stamp = time.strftime('%Y%m%d-%H%M%S') + f"-{int(time.time() * 1000) % 1000:03d}"
            kind = "dryrun" if dry_run else "applied"
            manifest = mdir / f"fragments-repair-{stamp}-{kind}.jsonl"
            with manifest.open("w", encoding="utf-8") as f:
                for (pid, linkage), bm in sorted(dropped.items()):
                    f.write(_json.dumps({
                        "partition_id": pid, "partition": names.get(pid),
                        "linkage": linkage, "dropped": len(bm),
                        "dropped_hex": bm.serialize().hex()}) + "\n")
        if not dry_run and changed:
            with self.transaction():
                self._write_all_fragment_rows(new)
            self._clear_fragment_caches()
        return {
            "dry_run": dry_run, "rows_before": len(old),
            "rows_after": sum(1 for bm in new.values() if len(bm)),
            "rows_changed": len(changed), "kept": kept, "moved": moved,
            "added_from_links": added_from_links, "dropped_dead": dropped_dead,
            "dropped_dead_concept": dropped_dead_concept, "links_skipped": links_skipped,
            "links_dead_concept": links_dead_concept, "links_dead_entity": links_dead_entity,
            "remapped": remapped_bits,
            "unread_dirs": self._unread_fragment_dirs(),
            "manifest": str(manifest) if manifest else None,
        }

    @staticmethod
    def _pack(concept_id: int, entity_id: int) -> int:
        return (concept_id << _CONCEPT_SHIFT) | entity_id

    def load_bitmap(self, linkage: str, concept_id: int) -> BitMap:
        """Extract the BitMap32 of entity_ids set under (linkage, concept).

        Implementation: range-mask intersection on the linkage fragment,
        then strip the high 32 bits. Pilosa does the same trick: rows are
        slices of one fragment by row-id range, not separate files."""
        frag = self._load_fragment(linkage)
        if len(frag) == 0:
            return BitMap()
        start = concept_id << _CONCEPT_SHIFT
        end = (concept_id + 1) << _CONCEPT_SHIFT
        mask = BitMap64()
        mask.add_range(start, end)
        sub = frag & mask
        out = BitMap()
        for v in sub:
            out.add(v & _ENTITY_MASK)
        return out

    def save_bitmap(self, linkage: str, concept_id: int, bm: BitMap) -> None:
        """Replace the row for (linkage, concept) with bm. Used by callers
        that build a bitmap from scratch; link/unlink/link_many use the
        targeted in-place ops below to avoid the extra clear-then-add."""
        frag = self._load_fragment(linkage)
        start = concept_id << _CONCEPT_SHIFT
        end = (concept_id + 1) << _CONCEPT_SHIFT
        # Clear any existing bits in this row, then set the new ones.
        frag.remove_range(start, end)
        for eid in bm:
            frag.add(start | eid)
        self._dirty_fragments.add(linkage)

    def _maybe_commit(self, con) -> None:
        """Commit only if not inside an outer `transaction()` scope.

        Per-mutation commits inside a `BEGIN TRANSACTION` block silently
        end the transaction (DuckDB's commit() is a real COMMIT, not a
        no-op) and switch the connection back to autocommit -- so callers
        that wrap many writes in s.transaction() get one commit-per-call
        anyway unless individual writes opt out. This helper makes the
        opt-out automatic."""
        if not self._in_transaction:
            con.commit()

    def transaction(self):
        """Context manager that wraps the body in BEGIN/COMMIT. DuckDB
        otherwise autocommits each statement; bundling many writes into
        one transaction skips the per-statement WAL fsync and is the
        single biggest win on bulk sync paths.

        Re-entry safe: nested `with s.transaction():` blocks share the
        outermost transaction. Rolls back on exception.

        The outermost scope also owns what the catalog's ROLLBACK cannot reach (task 33.1 D4,
        bug-248): its events go to the spool `facts.log.txn` (appended to facts.log after
        COMMIT, removed on ROLLBACK), and each cached fragment it touches is copied at first
        access (restored, with its dirty flag, on ROLLBACK; a fragment first loaded inside is
        evicted). Nested scopes share both, as they share the transaction. A facts.log append
        that fails after COMMIT raises `LogBehindError` after the fragment flush."""
        from contextlib import contextmanager

        @contextmanager
        def _scope():
            if self._in_transaction:
                yield
                return
            con = self._connect()
            con.execute("BEGIN TRANSACTION")
            self._in_transaction = True
            self._txn_begin_side_state()
            try:
                yield
            except BaseException:
                try:
                    con.execute("ROLLBACK")
                finally:
                    self._in_transaction = False
                    self._txn_discard_side_state()
                raise
            try:
                con.execute("COMMIT")
            except BaseException:
                self._in_transaction = False
                self._txn_discard_side_state()
                raise
            self._in_transaction = False
            self._txn_frag_saved = None
            behind = self._txn_publish_spool()
            # Persist any dirty bitmap fragments alongside the relational
            # commit. Without this, fragments only flushed in Store.close()
            # and a daemon SIGKILL between ingests left the relational
            # tables ahead of the on-disk bitmaps -- the exact corruption
            # surface that hit viascope earlier.
            if self.has_dirty_fragments():
                try:
                    self.flush_fragments()
                except Exception as exc:
                    # Don't roll the transaction back -- the relational
                    # write already landed. Surface the error so the next
                    # explicit flush retries.
                    import sys
                    print(f"[rmx] fragment flush failed: {exc!r}",
                          file=sys.stderr)
            if behind is not None:
                raise behind
        return _scope()

    def _txn_begin_side_state(self) -> None:
        """Open the outermost scope's spool and fragment copies (task 33.1 D4). A spool left by
        an earlier scope of this Store that could not be published stays for the next writer
        open; this one takes a fresh name when the plain one is in use in this process."""
        spool = self.root / TXN_SPOOL_NAME
        n = 0
        while str(spool) in _ACTIVE_SPOOLS or spool.exists():
            n += 1
            spool = self.root / f"{TXN_SPOOL_NAME}-{os.getpid()}-{n}"
        _ACTIVE_SPOOLS.add(str(spool))
        self._txn_spool = spool
        self._txn_frag_saved = {}

    def _txn_discard_side_state(self) -> None:
        """ROLLBACK's half (task 33.1 D4): the spool removed, every kept fragment copy and
        dirty flag restored, every fragment first loaded inside the scope evicted."""
        spool, self._txn_spool = self._txn_spool, None
        saved, self._txn_frag_saved = self._txn_frag_saved, None
        if spool is not None:
            _ACTIVE_SPOOLS.discard(str(spool))
            spool.unlink(missing_ok=True)
        for (binding, linkage), (copy, was_dirty) in (saved or {}).items():
            cache = self._fragment_cache.setdefault(binding, {})
            dirty = self._dirty_by_binding.setdefault(binding, set())
            if copy is None:
                cache.pop(linkage, None)
            else:
                cache[linkage] = copy
            if was_dirty:
                dirty.add(linkage)
            else:
                dirty.discard(linkage)
        # A read cache filled inside the scope may hold the rolled-back rows (SA-3 census).
        self._invalidate_content_rank_caches()

    def _txn_keep_fragment(self, linkage: str) -> None:
        """At a fragment's first access inside the outermost scope, keep what a ROLLBACK
        restores (task 33.1 D4 point 2): a copy of the cached fragment and its dirty flag, or
        an evict marker when it is not cached yet (it is about to be loaded inside the scope).
        A copy, not a reload: a fragment can carry bits dirty from before the scope."""
        saved = self._txn_frag_saved
        assert saved is not None
        binding = self._fragment_binding()
        key = (binding, linkage)
        if key in saved:
            return
        cache = self._fragment_cache.get(binding, {})
        frag = cache.get(linkage)
        was_dirty = linkage in self._dirty_by_binding.get(binding, ())
        saved[key] = (frag.copy() if frag is not None else None, was_dirty)

    def _txn_publish_spool(self) -> "LogBehindError | None":
        """COMMIT's half (task 33.1 D4 point 1): rename the spool `.committed.<size>`, append
        it to facts.log, remove it. A failed append returns `LogBehindError` (raised by the
        caller after the fragment flush) and leaves the `.committed` spool pending: this Store
        appends it before its next facts.log append (bsd-331 S1), else the next writer open."""
        spool, self._txn_spool = self._txn_spool, None
        if spool is None:
            return None
        _ACTIVE_SPOOLS.discard(str(spool))
        if not spool.exists():
            return None
        log = self.log_path
        # A committed spool this Store left goes first (bsd-331 S1); still pending, this one
        # queues behind it, its recorded size past theirs.
        caught_up = self._catch_up_log() if self._log_behind else True
        size = (log.stat().st_size if log.exists() else 0) + self._pending_bytes()
        committed = spool.with_name(f"{TXN_COMMITTED_PREFIX}{size}")
        spool.rename(committed)
        if not caught_up:
            self._log_behind.append((size, committed))
            return LogBehindError(committed, OSError("an earlier committed spool is still "
                                                     "pending"))
        try:
            data = committed.read_bytes()
            with open(log, "ab") as fh:
                fh.write(data)
        except OSError as exc:
            self._log_behind.append((size, committed))
            _spool_say(f"facts.log append failed after COMMIT ({exc!r}); the log is behind "
                       f"until this Store's next facts.log append, or the next writer open, "
                       f"appends {committed.name}")
            return LogBehindError(committed, exc)
        committed.unlink()
        return None

    def deferred_links(self):
        """Context manager that buffers `link()` / `weighted_link()` calls
        and flushes them via one `bulk_link` at scope exit. Targets the
        markdown semantic extractors, which emit hundreds of small links
        per file — each one is a DuckDB write transaction in the default
        path; the buffered flush is one Arrow batch.

        Within the scope, the bitmap fragment is NOT updated until flush —
        callers that query their own writes mid-scope would miss them.
        Extractors don't, but the constraint is real.

        Re-entry safe: nested `with s.deferred_links():` blocks all
        contribute to the same buffer and only the outermost scope
        flushes.
        """
        from contextlib import contextmanager

        @contextmanager
        def _scope():
            if self._link_buffer is not None:
                # Nested — outer scope owns the flush.
                yield
                return
            self._link_buffer = []
            self._link_protect_buffer = []
            try:
                yield
            finally:
                items = self._link_buffer
                protects = self._link_protect_buffer
                self._link_buffer = None
                self._link_protect_buffer = None
                self._write_buffered_links(items, protects)
        return _scope()

    def flush_deferred_links(self) -> int:
        """Write what an open `deferred_links()` scope has buffered so far, now, and keep the
        scope open; returns the links written (0 outside a scope). For a caller that reads its
        own writes mid-scope: `rmx sync` and the background flushes hold one scope around the
        whole GMD pass, so `judge_bare_anchor_noise` read `entity_links` before the pass's
        wikilink `mentions` and `denotes` were in it, and marked nothing on those routes
        (bug-734, fix-0940c, 2026-12-09). Same write as the scope's exit, same transaction."""
        if self._link_buffer is None:
            return 0
        items, protects = self._link_buffer, self._link_protect_buffer
        self._link_buffer, self._link_protect_buffer = [], []
        self._write_buffered_links(items, protects)
        return len(items)

    def _write_buffered_links(self, items, protects) -> None:
        """THE write of a `deferred_links()` buffer: one `bulk_link`, then the protect pins. The
        scope's exit and `flush_deferred_links` both call it."""
        if items:
            self.bulk_link(items)
        if protects:
            con = self._connect()
            ids = sorted({i for pair in protects for i in pair})
            placeholders = ",".join("?" * len(ids))
            con.execute(
                f"UPDATE entities SET protected = 1 "
                f"WHERE id IN ({placeholders})",
                ids,
            )
            self._maybe_commit(con)

    def replacing_links(self, keys: "Iterable[tuple[str, int, int]]"):
        """Scope a re-derive's rewrite of `keys` (task 33.1 D3, bug-517): the `(linkage,
        concept_id, entity_id)` set its clear site selects. Inside it nothing in `keys` is
        removed, and a link write (`link`, `weighted_link`, `link_many`, `bulk_link` in both
        modes) whose key is in `keys` is judged at the call and not written: the scope records
        the weight the write sequence would leave on a fresh row (`_ReplaceScope.record`). A
        protect write still pins both ends at once. At exit (normal or exception) a recorded
        key whose weight differs from the stored one is updated (the non-indexed `weight`
        only) and logged as one `link` event; the keys never written are removed by one
        `unlink_many`, whose count is the scope's `cleared`. The result equals
        clear-and-rewrite for the doc's own edges; a doc that drops one link logs one `unlink`,
        not one per edge it had (59,552 same-weight re-links in 80 MB of the dev log).

        Judged at the call, never at a `deferred_links` flush: the records applier and
        `rmx sync` hold an outer buffer, so a record's re-writes would still be buffered when
        its scope exits. Opened per doc or per record, never across two; nesting is allowed
        (the innermost scope holding a key takes it)."""
        from contextlib import contextmanager

        @contextmanager
        def _scope():
            sc = _ReplaceScope({(_canonical_verb(ln), int(c), int(e)) for ln, c, e in keys})
            self._replace_scopes.append(sc)
            try:
                yield sc
            except BaseException as exc:
                self._replace_scopes.remove(sc)
                try:
                    self._close_replace_scope(sc)
                except Exception as exit_exc:  # noqa: BLE001 -- carried on the raised error
                    exc.add_note(f"replacing_links exit also failed: {exit_exc!r}")
                raise
            self._replace_scopes.remove(sc)
            self._close_replace_scope(sc)
        return _scope()

    def _scope_for(self, key: "tuple[str, int, int]") -> "_ReplaceScope | None":
        """The innermost open `replacing_links` scope holding `key`, or None."""
        for sc in reversed(self._replace_scopes):
            if key in sc.keys:
                return sc
        return None

    def _close_replace_scope(self, sc: "_ReplaceScope") -> None:
        """A `replacing_links` scope's exit (task 33.1 D3 point 2): write the difference."""
        written = sc.written
        if written:
            con = self._connect()
            lids = {ln: self.get_linkage_id(ln) for ln, _c, _e in written}
            stored = self._stored_weights(
                [(e, lids[ln], c) for ln, c, e in written])
            changes: list = []      # (key, weight, stored or _MISSING)
            for (ln, c, e), w in written.items():
                frag = self._load_fragment(ln)
                bit = self._pack(c, e)
                if bit not in frag:
                    frag.add(bit)
                    self._dirty_fragments.add(ln)
                cur = stored.get((e, lids[ln], c), _MISSING)
                if cur is _MISSING or cur != w:
                    changes.append(((ln, c, e), w, cur))
            upd = [(e, lids[ln], c, w) for (ln, c, e), w, cur in changes if cur is not _MISSING]
            ins = [(e, lids[ln], c, w) for (ln, c, e), w, cur in changes if cur is _MISSING]
            cols = ["entity_id", "linkage_id", "concept_id", "weight"]
            types = {"entity_id": "int64", "linkage_id": "int64", "concept_id": "int64",
                     "weight": "float64"}
            if upd:
                bulk_write(
                    con,
                    "UPDATE entity_links SET weight = v.weight FROM {view} v "
                    "WHERE entity_links.entity_id = v.entity_id "
                    "AND entity_links.linkage_id = v.linkage_id "
                    "AND entity_links.concept_id = v.concept_id",
                    cols, upd, types=types, view="_rmx_replace_weights")
            if ins:
                bulk_write(
                    con,
                    "INSERT INTO entity_links(entity_id, linkage_id, concept_id, weight) "
                    "SELECT entity_id, linkage_id, concept_id, weight FROM {view} "
                    "ON CONFLICT(entity_id, linkage_id, concept_id) DO NOTHING",
                    cols, ins, types=types, view="_rmx_replace_inserts")
            if changes:
                self._maybe_commit(con)
            if changes and _log_enabled() and not self._replay_mode:
                names = self._names_of([k[1] for k, _w, _s in changes]
                                       + [k[2] for k, _w, _s in changes])
                events = []
                for (ln, c, e), w, cur in changes:
                    cn, en = names.get(c), names.get(e)
                    if not (cn and en):
                        continue
                    if w is None and cur is not _MISSING and cur is not None:
                        # A replayed NULL-weight `link` keeps the stored weight: the reset
                        # replays as the clear-and-rewrite it is.
                        events.append({"op": "unlink",
                                       **edge_fields(ln, cn[0], cn[1], en[0], en[1])})
                    events.append(edge_event("link", ln, cn[0], cn[1], en[0], en[1], weight=w))
                self._log_events(events)
        gone = [k for k in sc.keys if k not in written]
        sc.cleared = self.unlink_many(gone) if gone else 0

    def _stored_weights(self, keys: "list[tuple[int, int, int]]") -> "dict[tuple, Any]":
        """`{(entity_id, linkage_id, concept_id): weight}` of the stored `entity_links` rows
        among `keys`, in one keyed read (task 33.1 D3, D3b)."""
        if not keys:
            return {}
        con = self._connect()
        import pyarrow as pa
        uniq = list(dict.fromkeys(keys))
        ktbl = pa.table({
            "entity_id": pa.array([k[0] for k in uniq], type=pa.int64()),
            "linkage_id": pa.array([k[1] for k in uniq], type=pa.int64()),
            "concept_id": pa.array([k[2] for k in uniq], type=pa.int64()),
        })
        con._duck.register("_rmx_weight_keys", ktbl)
        try:
            got = con._duck.execute(
                "SELECT el.entity_id, el.linkage_id, el.concept_id, el.weight "
                "FROM entity_links el JOIN _rmx_weight_keys k "
                "ON el.entity_id = k.entity_id AND el.linkage_id = k.linkage_id "
                "AND el.concept_id = k.concept_id").fetchall()
        finally:
            con._duck.unregister("_rmx_weight_keys")
        return {(int(r[0]), int(r[1]), int(r[2])): r[3] for r in got}

    def _pin_ends(self, concept_id: int, entity_id: int) -> None:
        """Pin both ends of a `protect=True` link: written and logged (`protect`) only for an
        end whose flag rises (task 33.1 D3b); an end already pinned writes nothing."""
        con = self._connect()
        low = [int(r[0]) for r in con.execute(
            "SELECT id FROM entities WHERE id IN (?, ?) AND COALESCE(protected, 0) = 0",
            (concept_id, entity_id)).fetchall()]
        if not low:
            return
        con.execute(
            f"UPDATE entities SET protected = 1 WHERE id IN ({', '.join('?' for _ in low)})",
            low)
        self._maybe_commit(con)
        if _log_enabled() and not self._replay_mode:
            for i in (concept_id, entity_id):
                if i in low:
                    n = self._name_of(i)
                    if n:
                        self._log_event("protect", kind=n[0], name=n[1], value=1)

    def link(
        self,
        linkage: str,
        concept_id: int,
        entity_id: int,
        weight: float | None = None,
        protect: bool = False,
    ) -> bool:
        """Set the (linkage, concept, entity) edge. A re-link that changes nothing writes
        nothing (task 33.1 D3b): an existing key at a NULL or equal weight runs no statement
        and logs no event (one point read of the stored weight when the bit is present and the
        weight is not NULL); `protect=True` pins and logs only an end whose flag rises. Inside
        a `replacing_links` scope a key it holds is recorded there, not written."""
        linkage = _canonical_verb(linkage)
        scope = self._scope_for((linkage, int(concept_id), int(entity_id))) \
            if self._replace_scopes else None
        if self._link_buffer is not None:
            if scope is not None:
                # The buffer flushes through `bulk_link`'s first-wins mode.
                scope.record((linkage, int(concept_id), int(entity_id)), weight, "first")
            else:
                self._link_buffer.append((linkage, concept_id, entity_id, weight))
            if protect:
                pbuf = self._link_protect_buffer
                assert pbuf is not None  # set together with _link_buffer
                pbuf.append((concept_id, entity_id))
            # Optimistic return: extractors don't check this.
            return True
        if scope is not None:
            scope.record((linkage, int(concept_id), int(entity_id)), weight, "last")
            if protect:
                self._pin_ends(concept_id, entity_id)
            return False
        lid = self.get_linkage_id(linkage)
        frag = self._load_fragment(linkage)
        bit = self._pack(concept_id, entity_id)
        already = bit in frag
        con = self._connect()
        write = True
        if already:
            if weight is None:
                write = False
            else:
                row = con.execute(
                    "SELECT weight FROM entity_links "
                    "WHERE entity_id=? AND linkage_id=? AND concept_id=?",
                    (entity_id, lid, concept_id)).fetchone()
                write = row is None or row[0] != weight
        if not already:
            frag.add(bit)
            self._dirty_fragments.add(linkage)
        if write:
            # maintain forward index + (re)set weight
            con.execute(
                "INSERT INTO entity_links(entity_id, linkage_id, concept_id, weight) "
                "VALUES (?,?,?,?) "
                "ON CONFLICT(entity_id, linkage_id, concept_id) DO UPDATE SET weight = "
                "  CASE WHEN excluded.weight IS NULL THEN entity_links.weight "
                "  ELSE excluded.weight END",
                (entity_id, lid, concept_id, weight),
            )
            self._maybe_commit(con)
            if _log_enabled() and not self._replay_mode:
                cn = self._name_of(concept_id)
                en = self._name_of(entity_id)
                if cn and en:
                    self._log_event(
                        "link",
                        **edge_fields(linkage, cn[0], cn[1], en[0], en[1], weight=weight),
                    )
        if protect:
            self._pin_ends(concept_id, entity_id)
        return not already

    def unlink(self, linkage: str, concept_id: int, entity_id: int) -> bool:
        linkage = _canonical_verb(linkage)
        lid = self.get_linkage_id(linkage)
        frag = self._load_fragment(linkage)
        bit = self._pack(concept_id, entity_id)
        present = bit in frag
        # Resolve names BEFORE the delete so the log entry survives even when
        # the entity is later purged. Skipped when logging is off.
        cn = en = None
        if present and _log_enabled() and not self._replay_mode:
            cn = self._name_of(concept_id)
            en = self._name_of(entity_id)
        if present:
            frag.discard(bit)
            self._dirty_fragments.add(linkage)
        con = self._connect()
        con.execute(
            "DELETE FROM entity_links WHERE entity_id=? AND linkage_id=? AND concept_id=?",
            (entity_id, lid, concept_id),
        )
        self._maybe_commit(con)
        if present and cn and en:
            self._log_event(
                "unlink",
                **edge_fields(linkage, cn[0], cn[1], en[0], en[1]),
            )
        return present

    def unlink_many(self, rows: "Iterable[tuple[str, int, int]]") -> int:
        """Clear many `(linkage, concept_id, entity_id)` links at once: the bits
        in the bound partition's fragments, the `entity_links` rows in ONE
        set-based delete, and one `unlink` event per removed link in one log
        write. Returns the relational rows the delete took; exactly those are
        logged as `unlink` (L333 (2)).

        Task 31.1 R6 fold (bug-352, ruling L325 (1), 2026-11-27): the GMD
        re-derive clears the previous version's links on the rows it keeps,
        hundreds per document (one per body term), so per-row `unlink()` --
        a DELETE, a commit and a log open each -- is the wrong shape."""
        items = list(dict.fromkeys(
            (_canonical_verb(ln), int(c), int(e)) for ln, c, e in rows))
        if not items:
            return 0
        lids: dict[str, int] = {}
        for ln, _c, _e in items:
            if ln not in lids:
                lids[ln] = self.get_linkage_id(ln)
        for ln, c, e in items:
            frag = self._load_fragment(ln)
            bit = self._pack(c, e)
            if bit in frag:
                frag.discard(bit)
                self._dirty_fragments.add(ln)
        con = self._connect()
        # What is removed is read from the RELATIONAL rows the delete takes, not
        # from the fragment bits (ruling L333 (2), bsd-311r6 f2-M1): a row whose
        # bit had drifted away is still a link removed, and a bit with no row is
        # none. One read over the items' two id sets, filtered to the exact keys.
        by_lid = {lid: ln for ln, lid in lids.items()}
        want = {(e, lids[ln], c) for ln, c, e in items}
        e_ids = sorted({e for _l, _c, e in items})
        c_ids = sorted({c for _l, c, _e in items})
        present = [
            (by_lid[int(r[1])], int(r[2]), int(r[0]))
            for r in con.execute(
                f"SELECT entity_id, linkage_id, concept_id FROM entity_links "
                f"WHERE entity_id IN ({', '.join('?' for _ in e_ids)}) "
                f"AND concept_id IN ({', '.join('?' for _ in c_ids)})",
                (*e_ids, *c_ids)).fetchall()
            if (int(r[0]), int(r[1]), int(r[2])) in want]
        log_on = _log_enabled() and not self._replay_mode
        names = self._names_of([c for _l, c, _e in present] + [e for _l, _c, e in present]) \
            if log_on else {}
        bulk_write(
            con,
            "DELETE FROM entity_links USING {view} v WHERE entity_links.entity_id = v.entity_id "
            "AND entity_links.linkage_id = v.linkage_id "
            "AND entity_links.concept_id = v.concept_id",
            ["entity_id", "linkage_id", "concept_id"],
            [(e, lids[ln], c) for ln, c, e in items],
            types={"entity_id": "int64", "linkage_id": "int64", "concept_id": "int64"},
            view="_rmx_bulk_unlinks",
        )
        self._maybe_commit(con)
        if log_on:
            events = []
            for ln, c, e in present:
                cn, en = names.get(c), names.get(e)
                if cn and en:
                    events.append({"op": "unlink", **edge_fields(ln, cn[0], cn[1], en[0], en[1])})
            self._log_events(events)
        return len(present)

    def derive_called_by(self) -> int:
        """Materialize `called_by` edges as the inverse of `calls`.

        `called_by` is registered with `inverse_of=calls` but nothing
        traverses that metadata at query time, and the tldr/graphify extractors
        never populate a unit's `called_by` field — so the linkage rendered a
        "CALLED BY" header with zero rows tool-wide ("who calls this function?"
        silently returned nothing). The data to derive it IS present as `calls`.

        Model: links are `entity --[linkage]--> concept`. A call is
        `caller_entity --calls--> callee_bare_concept`; a definition is
        `defn_entity --defines--> bare_concept`. So the callee ENTITY is whoever
        DEFINES the called bare name, and the caller's displayable name is the
        bare concept the caller entity defines. Join through `defines` on both
        sides and emit `callee_entity --called_by--> caller_bare_concept`.

        Idempotent (bulk_link skips bits already present) and source-agnostic
        (operates on the final `entity_links`, so it covers the metadata, tldr
        call-graph, graphify, and python-semantic passes at once). Returns the
        number of newly added called_by edges.
        """
        con = self._connect()
        try:
            calls_lid = self.get_linkage_id("calls")
            defines_lid = self.get_linkage_id("defines")
        except Exception:
            return 0
        rows = con.execute(
            """
            SELECT DISTINCT def_callee.entity_id  AS callee_entity,
                            def_caller.concept_id AS caller_concept
            FROM entity_links calls
            JOIN entity_links def_callee
              ON def_callee.linkage_id = ?
             AND def_callee.concept_id = calls.concept_id
            JOIN entity_links def_caller
              ON def_caller.linkage_id = ?
             AND def_caller.entity_id = calls.entity_id
            WHERE calls.linkage_id = ?
              AND def_callee.entity_id <> calls.entity_id
            """,
            (defines_lid, defines_lid, calls_lid),
        ).fetchall()
        if not rows:
            return 0
        items: list[tuple[str, int, int, float | None]] = [
            ("called_by", int(caller_concept), int(callee_entity), 1.0)
            for (callee_entity, caller_concept) in rows
        ]
        return self.bulk_link(items)

    def bulk_link(
        self,
        items: list[tuple[str, int, int, float | None]],
        *,
        update_weight: bool = False,
    ) -> int:
        """Insert many links at once, amortizing per-row INSERT overhead.

        `items` is a list of `(linkage_name, concept_id, entity_id, weight)`
        tuples. Bitmap fragments are updated in-process (one pass); the
        relational `entity_links` shadow is written in a single SQL
        statement (`bulk_write`: one Arrow batch).
        Returns the number of bitmap bits newly added.

        Default weight policy is FIRST-WINS: on conflict the existing row is
        left alone. That suits the ingest-time path where the common case is
        fresh links; a re-derive's re-links go through a `replacing_links`
        scope, which records their weights instead (task 33.1 D3).

        `update_weight=True` switches to LAST-NON-NULL-WINS, matching `link()`
        exactly (`ON CONFLICT ... DO UPDATE`, NULL weights leaving the stored
        value intact). Callers whose weights are meaningful — the GMD body
        term-frequency sweep, where one concept can reach the same node as a
        title token (2.0) and again as a body term (tf) — need this mode, and
        before it existed they had no choice but per-row `link()`.

        In that mode duplicate keys are collapsed IN PYTHON before the write,
        keeping the last occurrence, because DuckDB refuses to update the same
        row twice within one `INSERT ... ON CONFLICT DO UPDATE`. Last-wins is
        also what a sequence of `link()` calls would have produced, so the
        collapse is what makes the two paths agree rather than a concession.
        """
        if not items:
            return 0
        if self._replace_scopes:
            # Judged at the call (task 33.1 D3): a key an open `replacing_links` scope holds
            # is recorded there under this mode's rule and never written here.
            rule = "last" if update_weight else "first"
            rest = []
            for it in items:
                key = (_canonical_verb(it[0]), int(it[1]), int(it[2]))
                sc = self._scope_for(key)
                if sc is not None:
                    sc.record(key, it[3], rule)
                else:
                    rest.append(it)
            items = rest
            if not items:
                return 0
        if update_weight:
            deduped: dict[tuple[str, int, int], tuple[str, int, int, float | None]] = {}
            for it in items:
                deduped[(it[0], it[1], it[2])] = it
            items = list(deduped.values())
        # Resolve linkage names once. The cache hit on _connect() at the
        # bottom also serves the bitmap fragment loads.
        linkage_ids: dict[str, int] = {}
        for linkage, _c, _e, _w in items:
            if linkage not in linkage_ids:
                linkage_ids[linkage] = self.get_linkage_id(linkage)

        # In-process bitmap updates. Track newly added per linkage for the
        # log + the return value.
        added_total = 0
        newly_added_for_log: list[tuple[str, int, int, float | None]] = []
        present: list[tuple[str, int, int, float | None]] = []
        for linkage, concept_id, entity_id, weight in items:
            frag = self._load_fragment(linkage)
            bit = self._pack(concept_id, entity_id)
            if bit not in frag:
                added_total += 1
                frag.add(bit)
                self._dirty_fragments.add(linkage)
                newly_added_for_log.append(
                    (linkage, concept_id, entity_id, weight)
                )
            elif update_weight and weight is not None:
                present.append((linkage, concept_id, entity_id, weight))

        if update_weight:
            # A present key is written only when its weight changes, and then LOGGED (task
            # 33.1 D3b): the log used to hold only new bits, so a replay disagreed with the
            # catalog on every reweighted edge. A present key at a NULL or equal weight is
            # left out of the statement.
            stored = self._stored_weights(
                [(it[2], linkage_ids[it[0]], it[1]) for it in present])
            reweighted = [it for it in present
                          if stored.get((it[2], linkage_ids[it[0]], it[1]), _MISSING) != it[3]]
            new_keys = {(it[0], it[1], it[2]) for it in newly_added_for_log}
            items = [it for it in items if (it[0], it[1], it[2]) in new_keys] + reweighted
            newly_added_for_log = newly_added_for_log + reweighted
            if not items:
                return added_total

        con = self._connect()
        # One set-based write through `bulk_write` (bug-178): an Arrow batch,
        # no per-row binder. The conflict policy is the mode's: FIRST-WINS
        # (`DO NOTHING`) or LAST-NON-NULL-WINS on the deduped batch.
        conflict = (
            "ON CONFLICT(entity_id, linkage_id, concept_id) DO UPDATE SET "
            "weight = CASE WHEN excluded.weight IS NULL "
            "THEN entity_links.weight ELSE excluded.weight END")
        bulk_write(
            con,
            "INSERT INTO entity_links(entity_id, linkage_id, concept_id, weight) "
            "SELECT entity_id, linkage_id, concept_id, weight FROM {view} "
            + (conflict if update_weight
               else "ON CONFLICT(entity_id, linkage_id, concept_id) DO NOTHING"),
            ["entity_id", "linkage_id", "concept_id", "weight"],
            [(it[2], linkage_ids[it[0]], it[1], it[3]) for it in items],
            types={"entity_id": "int64", "linkage_id": "int64",
                   "concept_id": "int64", "weight": "float64"},
            view="_rmx_bulk_links",
        )
        self._maybe_commit(con)

        if newly_added_for_log and _log_enabled() and not self._replay_mode:
            # One name query and one file write for the whole batch. Doing
            # either per link put the logger's cost above the insert's.
            names = self._names_of(
                [it[1] for it in newly_added_for_log]
                + [it[2] for it in newly_added_for_log]
            )
            events = []
            for linkage, concept_id, entity_id, weight in newly_added_for_log:
                cn = names.get(concept_id)
                en = names.get(entity_id)
                if cn and en:
                    events.append(edge_event(
                        "link", linkage, cn[0], cn[1], en[0], en[1], weight=weight,
                    ))
            self._log_events(events)
        return added_total

    def link_many(self, linkage: str, concept_id: int, entity_ids: Iterable[int]) -> int:
        ids = list(entity_ids)
        if self._replace_scopes:
            # Judged at the call (task 33.1 D3): first-wins, NULL weight, as the INSERT below.
            canon = _canonical_verb(linkage)
            rest = []
            for eid in ids:
                key = (canon, int(concept_id), int(eid))
                sc = self._scope_for(key)
                if sc is not None:
                    sc.record(key, None, "first")
                else:
                    rest.append(eid)
            ids = rest
            if not ids:
                return 0
        lid = self.get_linkage_id(linkage)
        frag = self._load_fragment(linkage)
        before = len(frag)
        # Track which bits are actually new so the log doesn't repeat already-set
        # links (link_many is hot in ingest).
        newly_added: list[int] = []
        for eid in ids:
            bit = self._pack(concept_id, eid)
            if bit not in frag:
                newly_added.append(eid)
            frag.add(bit)
        added = len(frag) - before
        if added:
            self._dirty_fragments.add(linkage)
        con = self._connect()
        # One set-based INSERT (bug-178): link_many is hot in ingest, and a
        # DuckDB executemany here was one statement per id under the writer
        # lock. The batch is deduped in input order first — every row is
        # identical per id and OR IGNORE keeps the first, so the dedup is
        # exactly what the per-row sequence stored.
        bulk_write(
            con,
            "INSERT INTO entity_links(entity_id, linkage_id, concept_id) "
            "SELECT entity_id, linkage_id, concept_id FROM {view} "
            "ON CONFLICT(entity_id, linkage_id, concept_id) DO NOTHING",
            ["entity_id", "linkage_id", "concept_id"],
            [(eid, lid, concept_id) for eid in dict.fromkeys(ids)],
            types={"entity_id": "int64", "linkage_id": "int64", "concept_id": "int64"},
            view="_rmx_link_many",
        )
        self._maybe_commit(con)
        if newly_added and _log_enabled() and not self._replay_mode:
            cn = self._name_of(concept_id)
            if cn:
                for eid in newly_added:
                    en = self._name_of(eid)
                    if en:
                        self._log_event(
                            "link",
                            **edge_fields(linkage, cn[0], cn[1], en[0], en[1], weight=None),
                        )
        return added

    def weighted_link(
        self,
        linkage: str,
        concept_id: int,
        entity_id: int,
        weight: float,
    ) -> bool:
        """Set the (linkage, concept, entity) bit and store a ranking weight."""
        return self.link(linkage, concept_id, entity_id, weight=weight)

    def get_weight(
        self, linkage: str, concept_id: int, entity_id: int
    ) -> float | None:
        lid = self.get_linkage_id(linkage)
        row = self._connect().execute(
            "SELECT weight FROM entity_links "
            "WHERE entity_id=? AND linkage_id=? AND concept_id=?",
            (entity_id, lid, concept_id),
        ).fetchone()
        return row[0] if row and row[0] is not None else None

    def top_weighted(
        self, linkage: str, concept_id: int, k: int = 10
    ) -> list[tuple[int, float]]:
        lid = self.get_linkage_id(linkage)
        # JOIN entities so cross-partition entries don't surface here. In
        # normal usage all entity_links rows for a given concept_id sit in the
        # concept's home partition (because link() resolves both sides through
        # get_entity, which is partition-scoped); the JOIN is defensive against
        # programmatic cross-partition writes.
        return [
            (r[0], r[1])
            for r in self._connect().execute(
                "SELECT el.entity_id, el.weight FROM entity_links el "
                "JOIN entities e ON e.id = el.entity_id "
                "WHERE el.linkage_id=? AND el.concept_id=? "
                "  AND el.weight IS NOT NULL AND e.partition_id=? "
                "ORDER BY el.weight DESC, el.entity_id ASC LIMIT ?",
                (lid, concept_id, self._partition_id, k),
            )
        ]

    def _mentions_bm25_stats(self, mentions_lid: int) -> tuple[int, float]:
        """(N, avgdl) for BM25 over the `mentions` forward index in the active
        partition: N = #entities carrying any mention edge, avgdl = mean
        summed-tf per such entity. Cached per (instance, partition) — N/avgdl
        are slow-moving denominators, so a small staleness between ingests is
        harmless; a long-lived daemon Store computes this once."""
        cache = getattr(self, "_bm25_stats_cache", None)
        if cache is not None and cache[0] == self._partition_id:
            return cache[1], cache[2]
        row = self._connect().execute(
            "SELECT COUNT(DISTINCT el.entity_id), COALESCE(SUM(el.weight), 0) "
            "FROM entity_links el JOIN entities e ON e.id = el.entity_id "
            "WHERE el.linkage_id=? AND e.partition_id=?",
            (mentions_lid, self._partition_id),
        ).fetchone()
        n = int(row[0] or 0)
        avgdl = (float(row[1] or 0.0) / n) if n else 0.0
        self._bm25_stats_cache = (self._partition_id, n, avgdl)
        return n, avgdl

    def _namespaced_leaf_index(self) -> "dict[str, list[int]]":
        """`leaf -> [concept_id]` for every namespaced concept (`keyword/foo`,
        `import/foo`, `adr/0012`) in the active partition.

        Replaces a per-term `LIKE '%/<term>'`. That pattern leads with a
        wildcard, so it can never use an index — it is a full scan of
        `entities`, and content_rank ran ONE PER QUERY TERM. Profiled on a
        1307-document store: 110.9 ms of a 260 ms query, 43% of the total, for
        16 terms resolving to 15 concept ids.

        One scan, cached per (instance, partition). Invalidated with the BM25
        stats in `flush_fragments`, so a long-lived daemon Store pays it once
        per write batch rather than 16 times per read."""
        cache = getattr(self, "_leafidx_cache", None)
        if cache is not None and cache[0] == self._partition_id:
            return cache[1]
        idx: dict[str, list[int]] = {}
        for row in self._connect().execute(
            "SELECT id, name FROM entities WHERE kind='concept' "
            "AND partition_id=? AND name LIKE '%/%'",
            (self._partition_id,),
        ):
            leaf = str(row[1]).rsplit("/", 1)[-1].lower()
            if leaf:
                idx.setdefault(leaf, []).append(int(row[0]))
        self._leafidx_cache = (self._partition_id, idx)
        return idx

    def _mentions_doclen(self, mentions_lid: int) -> "dict[int, float]":
        """`entity_id -> summed tf` over the `mentions` index, the BM25 length
        norm, for the whole active partition.

        content_rank used to recompute this per query with a
        `SUM(weight) GROUP BY entity_id` over the candidate set — which on a
        natural-language query is most of the corpus (measured: 1256 of 1307
        documents, 96%, at 109.4 ms, another 42% of the query). Document length
        is a per-document constant between ingests; recomputing it per read was
        pure waste.

        Cached per (instance, partition) on the same terms as
        `_mentions_bm25_stats`: slow-moving, invalidated at write boundaries,
        and a MISSING entry is already safe — callers fall back to `avgdl` for
        an entity ingested since the cache was built."""
        cache = getattr(self, "_doclen_cache", None)
        if cache is not None and cache[0] == self._partition_id:
            return cache[1]
        dl = {
            int(r[0]): float(r[1] or 0.0)
            for r in self._connect().execute(
                "SELECT el.entity_id, SUM(el.weight) FROM entity_links el "
                "JOIN entities e ON e.id = el.entity_id "
                "WHERE el.linkage_id=? AND e.partition_id=? "
                "GROUP BY el.entity_id",
                (mentions_lid, self._partition_id),
            )
        }
        self._doclen_cache = (self._partition_id, dl)
        return dl

    # bug-300 (2026-11-23): the block -> memory tie. A GMD block node is
    # `kind=concept`, `name = "<doc-id>#<anchor>"`; its memory is the `memory`
    # entity NAMED by that prefix in the same partition. R0
    # (workflow/review-output/b300-r0.md #join-choice) measured it total on the
    # live and LongMemEval stores and equal to `meta.doc`; it is indexed through
    # the `(partition_id, kind, name)` key. Never `part-of` (a GMD `rel: part-of`
    # line writes the same linkage, so 4 live blocks are part-of a FOREIGN
    # memory) and never `b.name LIKE m.name || '#%'` (`_` is a LIKE wildcard and
    # memory ids are full of it). A block whose prefix names no memory (an
    # orphan, or a doc's block) joins nothing and so credits nothing.
    _MEMORY_BLOCK_JOIN = (
        "JOIN entities m ON m.partition_id = b.partition_id "
        "AND m.kind = 'memory' AND m.name = split_part(b.name, '#', 1) "
    )

    def _memory_block_postings(
        self, mentions_lid: int, concept_ids: "list[int]",
    ) -> "list[tuple[int, int, float, int]]":
        """`[(memory_id, concept_id, summed weight, NULL-weight count)]`: the
        `mentions` postings of every memory's block nodes for `concept_ids`,
        aggregated per memory in ONE grouped SQL pass (bug-300 R4: no per-memory
        loop and no Python fold over the block rows -- one LongMemEval hub term
        sits on 199,563 blocks). The NULL count lets the caller resolve NULL
        weights by the same `RMX_NULL_TF` rule as a memory's own postings."""
        if not concept_ids:
            return []
        ph = ",".join("?" * len(concept_ids))
        return self._connect().execute(
            f"SELECT m.id, el.concept_id, SUM(el.weight), "
            f"COUNT(*) - COUNT(el.weight) "
            f"FROM entity_links el "
            f"JOIN entities b ON b.id = el.entity_id "
            f"{self._MEMORY_BLOCK_JOIN}"
            f"WHERE el.linkage_id = ? AND b.partition_id = ? "
            f"AND b.kind = 'concept' AND b.name LIKE '%#%' "
            f"AND el.concept_id IN ({ph}) "
            f"GROUP BY m.id, el.concept_id",
            (mentions_lid, self._partition_id, *concept_ids),
        ).fetchall()

    def _memory_block_doclen(self, mentions_lid: int) -> "dict[int, float]":
        """`memory_id -> summed tf of all its block nodes' mentions`, the block
        half of a memory's BM25 length on bug-300's credited path (L199: one
        document per memory, length = own postings + every block's).

        Built from `_mentions_doclen` (already the per-entity summed tf) and one
        scan of `entities` for the block -> memory tie -- never a second pass
        over the block postings themselves (12.8M rows on LongMemEval). Cached
        per (instance, partition) on the same terms as `_mentions_doclen`, and
        dropped with it by `_invalidate_content_rank_caches`: the same one-flush
        staleness contract as the other BM25 caches (a block written since the
        last write boundary, up to one ~30 s flush, is missing from a memory's
        length until the next one; accepted as bsd-b300 r1 m-1, L209)."""
        cache = getattr(self, "_memblocklen_cache", None)
        if cache is not None and cache[0] == self._partition_id:
            return cache[1]
        doc_len = self._mentions_doclen(mentions_lid)
        out: dict[int, float] = {}
        for bid, mid in self._connect().execute(
            f"SELECT b.id, m.id FROM entities b "
            f"{self._MEMORY_BLOCK_JOIN}"
            f"WHERE b.partition_id = ? AND b.kind = 'concept' AND b.name LIKE '%#%'",
            (self._partition_id,),
        ):
            mid = int(mid)
            out[mid] = out.get(mid, 0.0) + doc_len.get(int(bid), 0.0)
        self._memblocklen_cache = (self._partition_id, out)
        return out

    def concept_df(self, mentions_lid: int) -> "dict[int, int]":
        """`concept_id -> document frequency` over `mentions` in the active
        partition.

        The base rate a co-occurrence has to beat. Association scoring needs to
        know that a concept sharing 40 documents with the prompt is unremarkable
        if it appears in 800, and striking if it appears in 45 — raw overlap
        alone just re-elects the hubs. Same cache contract as
        `_mentions_bm25_stats`: a per-document constant between ingests, so
        recomputing it per read is waste, and slight staleness is harmless
        because it only shifts a ranking, never hides a candidate."""
        cache = getattr(self, "_conceptdf_cache", None)
        if cache is not None and cache[0] == self._partition_id:
            return cache[1]
        df = {
            int(r[0]): int(r[1] or 0)
            for r in self._connect().execute(
                "SELECT el.concept_id, COUNT(*) FROM entity_links el "
                "JOIN entities e ON e.id = el.entity_id "
                "WHERE el.linkage_id=? AND e.partition_id=? "
                "GROUP BY el.concept_id",
                (mentions_lid, self._partition_id),
            )
        }
        self._conceptdf_cache = (self._partition_id, df)
        return df

    def code_fraction(self) -> float:
        """Share of the active partition's non-concept entities that are code.

        A corpus descriptor, not a setting. `scan._salience` weighs graph
        centrality against term specificity, and the right balance is opposite
        in the two regimes: in code a central symbol IS the domain, in prose a
        central term is a function word. This is the signal that tells them
        apart, and it is unambiguous in practice — the refmatrix store measures
        0.95, the MemAware prose store 0.00.

        Concepts are excluded from the denominator: they are index artifacts of
        whatever the documents are, not documents themselves.
        """
        cache = getattr(self, "_codefrac_cache", None)
        if cache is not None and cache[0] == self._partition_id:
            return cache[1]
        rows = self._connect().execute(
            "SELECT kind, COUNT(*) FROM entities "
            "WHERE partition_id=? AND kind <> 'concept' GROUP BY kind",
            (self._partition_id,),
        ).fetchall()
        counts = {str(r[0]): int(r[1] or 0) for r in rows}
        total = sum(counts.values())
        frac = (counts.get("code", 0) / total) if total else 1.0
        self._codefrac_cache = (self._partition_id, frac)
        return frac

    def mentions_tf_tail(self, mentions_lid: int) -> "dict[float, float]":
        """`tf -> P(TF >= tf)` over the partition's `mentions` weights.

        The empirical tail of the term-frequency distribution, which on both
        measured corpora is a power law with R^2 ~= 0.98 but with a corpus-
        dependent exponent: alpha 2.68 on prose, 3.53 on code. That difference
        is the point. `tf=3` sits in the top 26% of prose edges and the top
        3.5% of code edges, so the same raw count carries very different
        information and no single global tf weighting can be right for both.

        Tabulated rather than fitted: the log-log fit is good but its tail
        drifts from the prediction (code, P(>=3)/P(>=2): predicted 0.36,
        measured 0.21), and the exact CDF is both cheaper and more faithful
        than an exponent. Cached on the same terms as the other read-side BM25
        statistics."""
        cache = getattr(self, "_tftail_cache", None)
        if cache is not None and cache[0] == self._partition_id:
            return cache[1]
        rows = self._connect().execute(
            "SELECT el.weight, COUNT(*) FROM entity_links el "
            "JOIN entities e ON e.id = el.entity_id "
            "WHERE el.linkage_id=? AND e.partition_id=? AND el.weight IS NOT NULL "
            "GROUP BY el.weight ORDER BY el.weight DESC",
            (mentions_lid, self._partition_id),
        ).fetchall()
        total = sum(int(r[1]) for r in rows) or 1
        tail: dict[float, float] = {}
        running = 0
        for w, n in rows:                      # descending, so this accumulates
            running += int(n)                  # the >= tail as it goes
            tail[float(w)] = running / total
        self._tftail_cache = (self._partition_id, tail)
        return tail

    def _invalidate_content_rank_caches(self) -> None:
        """Drop the read-side BM25 caches. Called at write boundaries."""
        # PPR walk adjacency (pagerank.cached_adjacency) shares the
        # write-batch freshness contract with the BM25 caches.
        self._adjacency_cache: "tuple | None" = None
        for attr in ("_bm25_stats_cache", "_doclen_cache", "_leafidx_cache",
                     "_conceptdf_cache", "_codefrac_cache", "_tftail_cache",
                     "_memblocklen_cache"):
            if hasattr(self, attr):
                delattr(self, attr)

    def _document_priors(
        self, eids: "list[int]", weights: "dict[str, float]", mentions_lid: int,
    ) -> "dict[int, float]":
        """`entity_id -> score multiplier` from document-level structure.

        Each enabled component contributes `1 + w * signal`, where `signal` is
        normalised to roughly [0, 1] so the weight alone controls magnitude.
        Components multiply, so enabling two is not the same as one at twice
        the weight — that is intended, they are independent assertions.
        """
        import json as _json
        if not eids:
            return {}
        out: dict[int, float] = {e: 1.0 for e in eids}
        ph = ",".join("?" * len(eids))
        con = self._connect()

        w_depth = weights.get("depth", 0.0)
        w_prot = weights.get("protected", 0.0)
        if w_depth > 0 or w_prot > 0:
            for r in con.execute(
                f"SELECT id, meta, protected FROM entities WHERE id IN ({ph})",
                eids,
            ).fetchall():
                eid = int(r[0])
                if w_prot > 0 and r[2]:
                    out[eid] *= (1.0 + w_prot)
                if w_depth > 0:
                    lvl = None
                    try:
                        m = r[1]
                        m = _json.loads(m) if isinstance(m, str) else (m or {})
                        lvl = m.get("level")
                    except Exception:
                        lvl = None
                    if isinstance(lvl, (int, float)) and lvl > 0:
                        # Shallow == general == more likely the thing being
                        # asked about. 1/level is 1.0 at H1, 0.25 at H4.
                        out[eid] *= (1.0 + w_depth * (1.0 / float(lvl)))

        w_rel = weights.get("rel", 0.0)
        if w_rel > 0:
            try:
                rows = con.execute(
                    f"SELECT el.entity_id, COUNT(*) FROM entity_links el "
                    f"WHERE el.entity_id IN ({ph}) AND el.linkage_id <> ? "
                    f"GROUP BY el.entity_id",
                    (*eids, mentions_lid),
                ).fetchall()
                counts = {int(r[0]): int(r[1]) for r in rows}
                mx = max(counts.values()) if counts else 0
                if mx > 0:
                    for eid, c in counts.items():
                        out[eid] *= (1.0 + w_rel * (c / mx))
            except Exception:
                pass

        return out

    def _null_tf(self):
        """Kept for symmetry with the other read-side knobs; see `_null_tf_fn`."""
        return _null_tf_fn()

    def _tf_transform(self):
        """Return `(fn, label)` mapping a raw `mentions` weight to the tf BM25
        should score, per `RMX_TF_NORM`.

        `raw` (default) is the shipped behaviour: the stored weight IS the tf.

        `surprisal` scores `1 + -log2 P(TF >= tf)` — the information content of
        seeing a term that often in THIS corpus. Unit-free and self-calibrating,
        which also makes it robust to the fact that the weight column mixes
        genuine counts with the 2.0/3.0 importance constants `ingest_gmd`
        writes for title tokens and aliases: the transform is monotone in the
        stored value whatever that value meant. The `1 +` matters — raw
        surprisal is 0 at tf=1 by construction, and tf=1 is 55% of the prose
        edges, so without it the majority of the index scores nothing.

        `log` is `1 + log2(tf)`, the classic lnc weight. It exists as a CONTROL:
        it shares surprisal's compression but none of its corpus calibration,
        so comparing the two separates "log-shaped tf helps" from "the corpus's
        own distribution helps". Without that arm a win is unattributable."""
        import math as _m
        mode = (os.environ.get("RMX_TF_NORM") or "raw").strip().lower()
        if mode == "log":
            return (lambda tf, tail: 1.0 + _m.log2(tf) if tf > 0 else 0.0), "log"
        if mode == "surprisal":
            def _s(tf, tail):
                if tf <= 0:
                    return 0.0
                p = tail.get(tf)
                if not p or p <= 0.0:
                    return 1.0
                return 1.0 + -_m.log2(p)
            return _s, "surprisal"
        return (lambda tf, tail: tf), "raw"

    def content_rank(
        self,
        terms: "list[str]",
        *,
        kinds: "list[str] | None" = None,
        limit: int = 50,
        k1: float = 1.5,
        b: float = 0.75,
        coverage_alpha: float = 3.0,
    ) -> "list[tuple[int, float]]":
        """BM25 (+ coverage^alpha) over the `mentions` forward index for a bag
        of query terms — the live counterpart of the eval retriever's winning
        variant, computed straight off `entity_links` (concept = term, weight =
        tf). Returns `[(entity_id, score)]` best-first (score > 0), scoped to
        the active partition.

        Lets `rmx context "<natural language>"` rank the entities whose bodies
        actually contain the query terms (via their docstring/body `mentions`
        edges), instead of only resolving an exact concept-name anchor."""
        import math
        terms = [t for t in (terms or []) if t and t.strip()]
        if not terms:
            return []
        con = self._connect()
        try:
            mlid = self.get_linkage_id("mentions")
        except Exception:
            return []
        # Each query term → its matching mention-concept ids: variant/canonical
        # expansion (so `FovWedge` and `fov_wedge` collapse) PLUS namespaced
        # auto-concepts (`keyword/<t>`, `import/<t>`, …) so a code file's
        # docstring keywords + import edges are reachable by the bare term.
        term_cids: list[list[int]] = []
        leaf_idx = self._namespaced_leaf_index()
        resolved = self.resolve_concept_ids_many(terms)
        for t in terms:
            cids = list(resolved.get(t) or [])
            seen_t = set(cids)
            for cid in leaf_idx.get(t.lower(), ()):
                if cid not in seen_t:
                    seen_t.add(cid)
                    cids.append(cid)
            term_cids.append(cids)
        cid_to_term: dict[int, int] = {}
        for ti, cids in enumerate(term_cids):
            for c in cids:
                cid_to_term.setdefault(c, ti)
        flat = list(cid_to_term)
        if not flat:
            return []
        kind_clause = f" AND e.kind IN ({','.join('?' * len(kinds))})" if kinds else ""
        scores: dict[int, float] = {}
        cover: dict[int, set] = {}
        # Populated by the mentions-BM25 block; referenced by the structural
        # boosts and the coref postings, both of which can run when that block
        # was skipped (empty/sparse mentions index), so init unconditionally.
        _idf_by_cid: dict[int, float] = {}
        ph_df = ",".join("?" * len(flat))
        postings_by_cid: dict[int, set] = {}
        # BM25 (+ coverage) over the `mentions` index. Skipped wholesale when the
        # index is empty or these terms have no mention postings — an exact
        # symbol with no body mentions still falls through to def-surfacing below.
        N, avgdl = self._mentions_bm25_stats(mlid)
        if N > 0 and avgdl > 0:
            # Document frequency per query term (global within the partition).
            # ONE pass over the query terms' postings, folded into per-term
            # entity SETS in Python. Was one COUNT(DISTINCT) query PER TERM —
            # 16 round trips for a natural-language ref, 19 ms of a 260 ms
            # query. Union-by-set (not a sum of per-concept counts) keeps df
            # exact when one term resolves to several concept ids that share
            # documents.
            for cid, eid in con.execute(
                f"SELECT el.concept_id, el.entity_id FROM entity_links el "
                f"JOIN entities e ON e.id = el.entity_id "
                f"WHERE el.linkage_id=? AND e.partition_id=? "
                f"AND el.concept_id IN ({ph_df})",
                (mlid, self._partition_id, *flat),
            ):
                postings_by_cid.setdefault(int(cid), set()).add(int(eid))
            n_term: dict[int, int] = {}
            for ti, cids in enumerate(term_cids):
                docs: set = set()
                for c in cids:
                    docs |= postings_by_cid.get(c, set())
                n_term[ti] = len(docs)
            # Postings for the query-term concepts (partition + optional kind scope).
            ph = ",".join("?" * len(flat))
            rows = con.execute(
                f"SELECT el.entity_id, el.concept_id, el.weight FROM entity_links el "
                f"JOIN entities e ON e.id = el.entity_id "
                f"WHERE el.linkage_id=? AND e.partition_id=? "
                f"AND el.concept_id IN ({ph}){kind_clause}",
                (mlid, self._partition_id, *flat, *(kinds or [])),
            ).fetchall()
            _raw_tf = _null_tf_fn()
            # bug-300 (2026-11-23, L193 option (a), scope ruling L199): a GMD
            # memory's BODY words hang off its block nodes (`<memory-id>#<anchor>`,
            # kind=concept); the memory entity's own `mentions` are its title and
            # tag words. So a caller that asks for memories but filters blocks out
            # (`memory recall --fuse`'s symbolic leg, `kinds=["memory"]`) scored
            # titles only -- [] on 40 of 40 LongMemEval questions (T0.6). Credit
            # the blocks' postings to their memory exactly when `memory` is asked
            # for and `concept` is NOT: a caller that also asks for `concept`
            # (context) or for every kind (`kinds=None`, net) already gets the
            # blocks as hits of their own, and a second credit would count each
            # body word twice. Block ids are never returned by this path.
            credit_blocks = (bool(kinds) and "memory" in kinds
                             and "concept" not in kinds)
            _scored: list = rows
            _block_len: "dict[int, float] | None" = None
            if credit_blocks:
                _block_rows = self._memory_block_postings(mlid, flat)
                # One BM25 document per memory: tf = its own count plus its
                # blocks' counts for the same concept. The LENGTH rule (own +
                # all blocks) holds for every memory scored on this path, even
                # when no block matched a query term (L209, bsd-b300 r1 b-1,
                # 2026-11-24): gated on `_block_rows`, a memory matching only on
                # its own postings was normed by its title length alone and
                # outranked a shorter memory it should trail.
                _merged: dict[tuple[int, int], float] = {}
                for eid, cid, w in rows:
                    _k = (int(eid), int(cid))
                    _merged[_k] = _merged.get(_k, 0.0) + _raw_tf(w)
                _null_w = _raw_tf(None)
                for mid, cid, wsum, n_null in _block_rows:
                    _k = (int(mid), int(cid))
                    _merged[_k] = (_merged.get(_k, 0.0) + float(wsum or 0.0)
                                   + int(n_null or 0) * _null_w)
                _scored = [(e, c, t) for (e, c), t in _merged.items()]
                if _scored:
                    _block_len = self._memory_block_doclen(mlid)
            if _scored:
                doc_len = self._mentions_doclen(mlid)
                _tf_fn, _ = self._tf_transform()
                _tf_tail = self.mentions_tf_tail(mlid)
                for eid, cid, w in _scored:
                    ti = cid_to_term.get(cid)
                    if ti is None:
                        continue
                    nt = n_term.get(ti, 0)
                    if nt <= 0:
                        continue
                    idf = math.log((N - nt + 0.5) / (nt + 0.5) + 1.0)
                    _idf_by_cid[cid] = idf
                    # `w` is already a raw tf on the credited path (own + block
                    # counts, NULLs resolved per RMX_NULL_TF); a stored weight
                    # otherwise.
                    tf = _tf_fn(w if _block_len is not None else _raw_tf(w), _tf_tail)
                    # `dl` stays the RAW summed weight on purpose: document
                    # length is a property of the document, not of how we
                    # choose to score a term inside it. On the credited path a
                    # memory's length is its own postings plus all its blocks'
                    # (L199: inside the memory credit only; N, avgdl and df stay
                    # the partition's, unchanged).
                    if _block_len is not None and (eid in doc_len or eid in _block_len):
                        dl = doc_len.get(eid, 0.0) + _block_len.get(eid, 0.0)
                    else:
                        dl = doc_len.get(eid, avgdl)
                    denom = tf + k1 * (1.0 - b + b * dl / avgdl)
                    if denom <= 0:
                        continue
                    scores[eid] = scores.get(eid, 0.0) + idf * (tf * (k1 + 1.0)) / denom
                    cover.setdefault(eid, set()).add(ti)
                n_units = sum(1 for cids in term_cids if cids) or 1
                if coverage_alpha > 0 and n_units > 1:
                    for eid in list(scores):
                        scores[eid] *= (len(cover[eid]) / n_units) ** coverage_alpha
        # --- coref postings: the reach-growing half ------------------------
        # A `coref` link means the document REFERS to the concept though the
        # term never appears in its body (a pronoun resolved to an antecedent,
        # possibly from ANOTHER document via `link_cross_doc_coref`). The term
        # boosts below only reorder entities the mentions walk already found,
        # so this is a separate CANDIDATE source, gated on RMX_BOOST_COREF and
        # standing on its own OUTSIDE the mentions-BM25 block -- a doc reached
        # only by coref (zero organic mentions of the term) must still surface,
        # which is the whole point of growing the candidate set. idf uses the
        # partition doc count when the mentions index is too sparse for stats.
        _w_coref = _env_f("RMX_BOOST_COREF")
        if _w_coref > 0:
            try:
                _clid = self.get_linkage_id("coref")
                if N > 0:
                    _Nc = N
                else:
                    _Nc = max(con.execute(
                        "SELECT count(*) FROM entities WHERE partition_id=? "
                        "AND kind IN ('memory','doc')",
                        (self._partition_id,)).fetchone()[0], 1)
                _seen_terms: dict[int, int] = {}
                for _cid, _eid in con.execute(
                    f"SELECT el.concept_id, el.entity_id FROM entity_links el "
                    f"JOIN entities e ON e.id = el.entity_id "
                    f"WHERE el.linkage_id=? AND e.partition_id=? "
                    f"AND el.concept_id IN ({','.join('?' * len(flat))})"
                    f"{kind_clause}",
                    (_clid, self._partition_id, *flat, *(kinds or [])),
                ).fetchall():
                    _seen_terms.setdefault(int(_cid), 0)
                    _seen_terms[int(_cid)] += 1
                for _cid, _eid, _w in con.execute(
                    f"SELECT el.concept_id, el.entity_id, el.weight "
                    f"FROM entity_links el "
                    f"JOIN entities e ON e.id = el.entity_id "
                    f"WHERE el.linkage_id=? AND e.partition_id=? "
                    f"AND el.concept_id IN ({','.join('?' * len(flat))})"
                    f"{kind_clause}",
                    (_clid, self._partition_id, *flat, *(kinds or [])),
                ).fetchall():
                    _ti = cid_to_term.get(int(_cid))
                    if _ti is None:
                        continue
                    _nt = _seen_terms.get(int(_cid), 1)
                    _idf = math.log((_Nc - _nt + 0.5) / (_nt + 0.5) + 1.0)
                    scores[int(_eid)] = scores.get(int(_eid), 0.0) + (
                        _w_coref * _idf * min(float(_w or 1.0), 3.0))
                    cover.setdefault(int(_eid), set()).add(_ti)
            except Exception:
                pass  # linkage absent on stores that predate coref

        # --- structural signal: boosts and priors --------------------------
        # Everything a HUMAN asserted about a document currently contributes
        # nothing to its score, while everything an extractor counted drives
        # the whole ranking. Tags, heading depth, `protected`, and the typed
        # `rel:` edges are all curated and all ignored; body term frequency is
        # fully automatic and decides everything. For a system whose charter is
        # curated memory that is backwards, so both halves below exist to give
        # the asserted signal a way in.
        #
        # Term-level boosts add `boost * idf` for a term that ALSO reaches the
        # entity through a structural linkage (`titles`, `lead`). Deliberately
        # additive and OUTSIDE the BM25 saturation: the reason title tokens
        # were mis-modelled in the first place is that their boost was written
        # as a fabricated tf, where `tf/(tf+k1*...)` swallows it and
        # `SUM(weight)` turns it into document length that penalises every
        # other term in the same document.
        # Reinforcement is a property of a CONCEPT -- how often it has proved
        # useful -- not of a document, so it scales the matching TERM's
        # contribution rather than the document's total. `reinforcement_scores`
        # takes concept ids and returns 0.0 for anything it does not know, so
        # handing it document ids would have been a silent no-op arm rather
        # than an error. `RMX_REINFORCE_ALPHA` defaults to 0.0 and
        # `apply_to_concept_scores` has no callers, so this whole behavioural
        # channel currently contributes nothing on any surface.
        _w_rein = _env_f("RMX_BOOST_REINFORCE")
        if scores and _idf_by_cid and _w_rein > 0:
            try:
                from refmatrix.reinforcement import reinforcement_scores
                _rs = reinforcement_scores(self, list(_idf_by_cid)) or {}
                _mx = max(_rs.values()) if _rs else 0.0
                if _mx > 0:
                    for _cid, _sig in _rs.items():
                        if _sig <= 0 or _cid not in _idf_by_cid:
                            continue
                        _add = _w_rein * (_sig / _mx) * _idf_by_cid[_cid]
                        for _eid in postings_by_cid.get(_cid, ()):
                            if _eid in scores:
                                scores[_eid] += _add
            except Exception:
                pass

        if scores and _idf_by_cid:
            for _lk, _bw in _term_boost_linkages().items():
                if _bw <= 0:
                    continue
                try:
                    _blid = self.get_linkage_id(_lk)
                except Exception:
                    continue
                try:
                    for _cid, _eid in con.execute(
                        f"SELECT el.concept_id, el.entity_id FROM entity_links el "
                        f"WHERE el.linkage_id=? AND el.concept_id IN ({ph_df})",
                        (_blid, *flat),
                    ):
                        _eid = int(_eid)
                        if _eid in scores:
                            scores[_eid] += _bw * _idf_by_cid.get(int(_cid), 0.0)
                except Exception:
                    continue

        # Document-level priors MULTIPLY the finished score. These are
        # properties of the document, not of any term in it, so they cannot be
        # expressed as a per-term boost without double-counting documents that
        # matched several terms.
        if scores:
            _pri = _doc_prior_weights()
            if any(v > 0 for v in _pri.values()):
                try:
                    _mult = self._document_priors(list(scores), _pri, mlid)
                    for _eid, _m in _mult.items():
                        if _m and _m != 1.0:
                            scores[_eid] *= _m
                except Exception:
                    pass

        # --- typed-edge candidate expansion ------------------------------
        # Runs BEFORE the final truncation so added candidates can actually
        # land in the returned window.
        _hops, _mode, _nseed = _expand_cfg()
        if scores and _hops > 0:
            try:
                _sa = None
                try:
                    _sa = self.get_linkage_id("same_as")
                except Exception:
                    pass
                # `denotes` is NOT a hop (bug-216 R9, 2026-11-13): a path-less
                # concept and the doc it denotes are one node to the walk, so
                # the edge is crossed at zero cost by `_close` below -- never
                # counted against RMX_EXPAND_HOPS, never decayed. As a counted
                # hop, a doc whose only in-edge is a misbound `[[doc-id]]`
                # (bsd-215m1: 1,909+ live rows) sat one hop further than its
                # citer meant, and fell out of every hops=1 walk.
                _den = self._denotes_lid()
                _lex_order = [e for e, _ in sorted(
                    scores.items(), key=lambda kv: (-kv[1], kv[0]))]
                _frontier = _lex_order[:_nseed]
                _seen = set(scores)
                _walk_order: list[int] = []
                # zero-cost member -> the walked id it stands in for
                _origin: dict[int, int] = {}

                def _close(ids: list[int]) -> list[int]:
                    if _den is None or not ids:
                        return []
                    eq = self.denotes_equivalents(ids)
                    added: list[int] = []
                    for x in ids:
                        for q in sorted(eq.get(x, ())):
                            if q in _seen:
                                continue
                            _seen.add(q)
                            added.append(q)
                            _walk_order.append(q)
                            _origin[q] = _origin.get(x, x)
                            if _mode == "decay":
                                scores[q] = scores.get(_origin[q], 0.0)
                    return added

                _frontier = _frontier + _close(_frontier)
                _w = 1.0
                for _ in range(_hops):
                    _w *= 0.3
                    if not _frontier:
                        break
                    _fp = ",".join("?" * len(_frontier))
                    _skip = [mlid] + ([_sa] if _sa is not None else []) \
                        + ([_den] if _den is not None else [])
                    _sp = ",".join("?" * len(_skip))
                    # Bidirectional: a typed edge is stored (target, source),
                    # so a document is reachable from either slot.
                    _rows = con.execute(
                        f"SELECT el.concept_id, el.entity_id FROM entity_links el "
                        f"WHERE el.linkage_id NOT IN ({_sp}) "
                        f"AND (el.entity_id IN ({_fp}) OR el.concept_id IN ({_fp}))",
                        (*_skip, *_frontier, *_frontier),
                    ).fetchall()
                    _next = []
                    for _a, _b in _rows:
                        for _cand, _src in ((int(_a), int(_b)), (int(_b), int(_a))):
                            _src = _origin.get(_src, _src)
                            if _cand in _seen or _src not in scores:
                                continue
                            _seen.add(_cand)
                            _next.append(_cand)
                            _walk_order.append(_cand)
                            if _mode == "decay":
                                scores[_cand] = scores.get(_src, 0.0) * _w
                    _frontier = _next + _close(_next)
                if _mode != "decay" and _walk_order:
                    # Scale-free: fuse the lexical ranking with the walk order
                    # as two RANKED LISTS. No constant has to claim what a hop
                    # is worth relative to an idf.
                    from refmatrix.query import fuse_rrf
                    scores = dict(fuse_rrf([_lex_order, _walk_order]))
            except Exception:
                pass

        # M1 — surface DEFINITION files. A symbol's own name is a `defines`
        # concept on its file, not a `mentions` term, so the file that DEFINES
        # the query symbol is otherwise ABSENT from this index entirely (the
        # deeper root of the exact-symbol `w=0` miss). Add the def entities for
        # the query-term concepts with a small floor score so they're RETURNED:
        # `_floor_exact_defs` (context) lifts an exact-symbol def above fuzzy
        # body mentions, while for NL phrases they sit below real hits and get
        # trimmed by `limit`. Skipped silently if `defines` doesn't exist yet.
        try:
            dlid = self.get_linkage_id("defines")
        except Exception:
            dlid = None
        if dlid is not None and flat:
            ph_def = ",".join("?" * len(flat))
            def_rows = con.execute(
                f"SELECT DISTINCT el.entity_id FROM entity_links el "
                f"JOIN entities e ON e.id = el.entity_id "
                f"WHERE el.linkage_id=? AND e.partition_id=? "
                f"AND el.concept_id IN ({ph_def}){kind_clause}",
                (dlid, self._partition_id, *flat, *(kinds or [])),
            ).fetchall()
            for (eid,) in def_rows:
                if eid not in scores:
                    scores[eid] = 1e-3
        if not scores:
            return []
        # entity_id breaks ties. Without it the order of equal-scoring hits
        # came from dict insertion order, which came from the SQL row order,
        # which the planner is free to change — two runs over an unchanged
        # store could disagree. Caught by an A/B after batching the concept
        # resolve: 19 of 90 benchmark rankings differed, every one of them a
        # swap between two hits of identical score.
        return sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))[:limit]

    def add_evidence(
        self,
        linkage: str,
        concept_id: int,
        entity_id: int,
        *,
        file: str | None = None,
        line: int | None = None,
        span_end: int | None = None,
        detail: str | None = None,
    ) -> None:
        """Record where a linkage came from. Pure annotation — does not affect bitmaps."""
        linkage = _canonical_verb(linkage)
        lid = self.get_linkage_id(linkage)
        con = self._connect()
        con.execute(
            "INSERT INTO linkage_evidence(entity_id, linkage_id, concept_id, "
            "file, line, span_end, detail) VALUES (?,?,?,?,?,?,?)",
            (entity_id, lid, concept_id, file, line, span_end, detail),
        )
        self._maybe_commit(con)
        if _log_enabled() and not self._replay_mode:
            cn = self._name_of(concept_id)
            en = self._name_of(entity_id)
            if cn and en:
                self._log_event(
                    "evidence",
                    **edge_fields(linkage, cn[0], cn[1], en[0], en[1],
                                  file=file, line=line, span_end=span_end, detail=detail),
                )

    def clear_rel_evidence(self, file: str) -> int:
        """Delete the GMD `rel:` evidence rows (`detail` = `rel: <verb> -> ...`)
        recorded for `file`, active partition's entities only, and return how
        many went. The GMD ingest calls it before it re-derives a changed doc's
        `rel:` lines (bug-216 R10, 2026-11-13): `add_evidence` appends, so a
        re-ingest -- or a pending line resolved earlier and then re-resolved by
        the edit -- wrote a second row for the same line, and every count over
        evidence (the R5/R8 recount) double-counted it."""
        con = self._connect()
        n = con.execute(
            "SELECT count(*) FROM linkage_evidence le JOIN entities e "
            "ON e.id = le.concept_id WHERE le.file = ? AND le.detail LIKE 'rel: %' "
            "AND e.partition_id = ?", (file, self._partition_id)).fetchone()[0]
        if n:
            con.execute(
                "DELETE FROM linkage_evidence WHERE file = ? AND detail LIKE 'rel: %' "
                "AND concept_id IN (SELECT id FROM entities WHERE partition_id = ?)",
                (file, self._partition_id))
            self._maybe_commit(con)
        # Logged whether or not rows went (bug-216 R13): a replay applies it in
        # log order against the `evidence` events, so a log that carries more
        # than this catalog did still converges on one row per `rel:` line.
        self._log_event("rel_evidence_clear", partition=self._partition_name, file=file)
        return int(n)

    def take_rel_evidence_at(self, entity_id: int) -> "list[dict]":
        """Delete every `rel:` evidence row with `entity_id` at EITHER end, and
        return them, each with its edge's weight read before the delete.

        Task 31.1 R6 (#r6-removed-inbound, ch-bsd r2 S1 / r3 M1, 2026-11-27):
        the GMD re-derive removes a row the edited text no longer names, and
        `purge_entity` deletes no evidence (bug-219's class), so the citers'
        lines would keep an evidence row pointing at a dead id. The caller
        turns each inbound row into a pending row (`add_pending_ref`) so the
        line binds again when the target returns.

        Each row is `{concept_id, entity_id, linkage, file, line, span_end,
        detail, weight}` (`concept_id` is the citing side). Every delete is
        logged as `rel_evidence_delete`, name-keyed like `evidence`, so a
        replay drops the row in log order instead of re-adding it."""
        con = self._connect()
        rows = [
            {"concept_id": int(r[0]), "entity_id": int(r[1]), "linkage_id": int(r[2]),
             "linkage": r[3], "file": r[4], "line": r[5], "span_end": r[6],
             "detail": r[7]}
            for r in con.execute(
                "SELECT ev.concept_id, ev.entity_id, ev.linkage_id, lt.name, ev.file, "
                "ev.line, ev.span_end, ev.detail FROM linkage_evidence ev "
                "JOIN linkage_types lt ON lt.id = ev.linkage_id "
                "WHERE (ev.entity_id = ? OR ev.concept_id = ?) AND ev.detail LIKE 'rel: %' "
                "ORDER BY ev.concept_id, ev.entity_id, ev.line, ev.detail",
                (entity_id, entity_id)).fetchall()]
        if not rows:
            return []
        for r in rows:
            w = con.execute(
                "SELECT weight FROM entity_links WHERE linkage_id = ? AND concept_id = ? "
                "AND entity_id = ?", (r["linkage_id"], r["concept_id"], r["entity_id"]),
            ).fetchone()
            r["weight"] = w[0] if w is not None else None
        con.execute(
            "DELETE FROM linkage_evidence WHERE (entity_id = ? OR concept_id = ?) "
            "AND detail LIKE 'rel: %'", (entity_id, entity_id))
        self._maybe_commit(con)
        if _log_enabled() and not self._replay_mode:
            for r in rows:
                cn = self._name_of(r["concept_id"])
                en = self._name_of(r["entity_id"])
                if cn and en:
                    self._log_event(
                        "rel_evidence_delete", partition=self._partition_name,
                        **edge_fields(r["linkage"], cn[0], cn[1], en[0], en[1],
                                      file=r["file"], line=r["line"],
                                      span_end=r["span_end"], detail=r["detail"]))
        return rows

    def take_file_evidence(self, file: str, entity_ids: "Iterable[int]", *,
                           keep_concepts: "Iterable[int]" = ()) -> "list[dict]":
        """Delete the NON-`rel:` evidence rows recorded from `file` whose entity
        side is one of `entity_ids`, and return them (same shape as
        `take_rel_evidence_at`). Each delete is logged as `evidence_delete`,
        which a replay applies in log order like `rel_evidence_delete`.

        Task 31.1 R6 fold 2 (bsd-311r6 c-B2, ruling L330 (2), 2026-11-29): the
        markdown semantic record keys its links' evidence by the file's
        relpath, so this is the record's own previous output on the rows it
        rewrites. Under R6 those rows can be kept across an edit (bug-353's
        lenient doc row), and the record only adds, so its old `related-to`
        and `defines` links and their evidence would outlive the text.

        Never taken (ruling L333 (1), bsd-311r6 f2-S1): a row whose concept side
        is in `keep_concepts` (the caller's keep rule keeps that link, so its
        evidence stays with it), and a learned row (`detail` starting `learned
        from grep`): its link is not the record's."""
        ids = sorted({int(i) for i in entity_ids})
        if not ids:
            return []
        marks = ", ".join("?" for _ in ids)
        keep = sorted({int(i) for i in keep_concepts})
        keep_sql = (f" AND concept_id NOT IN ({', '.join('?' for _ in keep)})" if keep else "")
        learned_sql = " AND COALESCE(detail, '') NOT LIKE 'learned from grep%'"
        con = self._connect()
        rows = [
            {"concept_id": int(r[0]), "entity_id": int(r[1]), "linkage_id": int(r[2]),
             "linkage": r[3], "file": r[4], "line": r[5], "span_end": r[6],
             "detail": r[7]}
            for r in con.execute(
                "SELECT ev.concept_id, ev.entity_id, ev.linkage_id, lt.name, ev.file, "
                "ev.line, ev.span_end, ev.detail FROM linkage_evidence ev "
                "JOIN linkage_types lt ON lt.id = ev.linkage_id "
                f"WHERE ev.file = ? AND ev.entity_id IN ({marks}) "
                "AND COALESCE(ev.detail, '') NOT LIKE 'rel: %'"
                + keep_sql.replace("concept_id", "ev.concept_id")
                + learned_sql.replace("detail", "ev.detail")
                + " ORDER BY ev.entity_id, ev.concept_id, ev.line",
                (file, *ids, *keep)).fetchall()]
        if not rows:
            return []
        con.execute(
            f"DELETE FROM linkage_evidence WHERE file = ? AND entity_id IN ({marks}) "
            "AND COALESCE(detail, '') NOT LIKE 'rel: %'" + keep_sql + learned_sql,
            (file, *ids, *keep))
        self._maybe_commit(con)
        if _log_enabled() and not self._replay_mode:
            names = self._names_of([r["concept_id"] for r in rows]
                                   + [r["entity_id"] for r in rows])
            events = []
            for r in rows:
                cn, en = names.get(r["concept_id"]), names.get(r["entity_id"])
                if cn and en:
                    events.append({"op": "evidence_delete", "partition": self._partition_name,
                                   **edge_fields(r["linkage"], cn[0], cn[1], en[0], en[1],
                                                 file=r["file"], line=r["line"],
                                                 span_end=r["span_end"],
                                                 detail=r["detail"])})
            self._log_events(events)
        return rows

    # ---- pending `rel:` references (bug-216 R10) ----------------------------

    def add_pending_ref(self, source_id: int, linkage: str, target_name: str, *,
                        ref: str, file: str, line: int, weight: "float | None" = None,
                        detail: "str | None" = None) -> bool:
        """Record one unresolved `rel:` line of `source_id` (active partition).
        Returns False when the same (source, verb, target, file, line) row is
        already recorded -- the table stays duplicate-free without a key."""
        linkage = _canonical_verb(linkage)
        con = self._connect()
        if con.execute(
                "SELECT 1 FROM pending_refs WHERE partition_id=? AND source_id=? "
                "AND linkage=? AND target_name=? AND file=? AND line=?",
                (self._partition_id, source_id, linkage, target_name, file, line),
        ).fetchone() is not None:
            return False
        con.execute(
            "INSERT INTO pending_refs(partition_id, source_id, linkage, target_name, ref, "
            "file, line, weight, detail, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (self._partition_id, source_id, linkage, target_name, ref, file, line,
             weight, detail, time.time()))
        self._maybe_commit(con)
        self._log_pending("pending_ref", source_id, linkage, target_name, file, line,
                          ref=ref, weight=weight, detail=detail)
        return True

    def _log_pending(self, op: str, source_id: int, linkage: str, target_name: str,
                     file: str, line: int, **extra) -> None:
        """One pending-ref facts.log event (bug-216 R13), its source named by
        (kind, name) -- never by id -- and partition-qualified, like every
        replayable event. A source with no name (already gone) logs nothing:
        replay could not place the row either."""
        if self._replay_mode or not _log_enabled():
            return
        sn = self._name_of(source_id)
        if not sn:
            return
        self._log_event(op, partition=self._partition_name, s_kind=sn[0], s=sn[1],
                        linkage=linkage, target_name=target_name, file=file, line=line,
                        **extra)

    def clear_pending_refs_for_file(self, file: str) -> int:
        """Drop the active partition's pending rows recorded from `file`: the
        GMD ingest is about to re-derive that file's `rel:` lines, so its old
        rows describe a version of the file that is gone."""
        con = self._connect()
        n = con.execute("SELECT count(*) FROM pending_refs WHERE partition_id=? AND file=?",
                        (self._partition_id, file)).fetchone()[0]
        if n:
            con.execute("DELETE FROM pending_refs WHERE partition_id=? AND file=?",
                        (self._partition_id, file))
            self._maybe_commit(con)
        # Logged whether or not rows went, as `rel_evidence_clear` is (R13).
        self._log_event("pending_refs_clear", partition=self._partition_name, file=file)
        return int(n)

    def pending_refs_for(self, names: "Iterable[str]") -> "list[dict]":
        """The active partition's pending rows whose `target_name` is in
        `names`. The table is the unresolved residue, so it is read whole and
        filtered here rather than with an N-way IN list."""
        want = set(names)
        if not want:
            return []
        rows = self._connect().execute(
            "SELECT source_id, linkage, target_name, ref, file, line, weight, detail "
            "FROM pending_refs WHERE partition_id=?", (self._partition_id,)).fetchall()
        return [{"source_id": int(r[0]), "linkage": r[1], "target_name": r[2],
                 "ref": r[3], "file": r[4], "line": int(r[5]), "weight": r[6],
                 "detail": r[7]} for r in rows if r[2] in want]

    def delete_pending_ref(self, row: dict) -> None:
        """Delete one pending row (as returned by `pending_refs_for`)."""
        # Named BEFORE the delete: a row dropped because its source is gone
        # logs nothing (`_log_pending`), and replay drops it with the source's
        # tombstone instead.
        self._log_pending("pending_ref_delete", row["source_id"], row["linkage"],
                          row["target_name"], row["file"], row["line"])
        con = self._connect()
        con.execute(
            "DELETE FROM pending_refs WHERE partition_id=? AND source_id=? AND linkage=? "
            "AND target_name=? AND file=? AND line=?",
            (self._partition_id, row["source_id"], row["linkage"], row["target_name"],
             row["file"], row["line"]))
        self._maybe_commit(con)

    def entity_exists(self, entity_id: int) -> bool:
        return self._connect().execute(
            "SELECT 1 FROM entities WHERE id=?", (entity_id,)).fetchone() is not None

    # ---- `denotes`: path-less concept -> the doc / memory it names (bug-216 R7) --

    def _denotes_lid(self) -> "int | None":
        try:
            return self.get_linkage_id(DENOTES)
        except KeyError:
            return None

    def denotes_equivalents(self, ids: "Iterable[int]") -> "dict[int, set[int]]":
        """For each id in `ids`, the ids one `denotes` edge away in EITHER
        direction (a concept -> the docs/memories it denotes; a doc/memory ->
        the concepts denoting it). The walkers treat these as the same node
        (bug-216 R9): a zero-cost hop, never counted, never decayed. Empty when
        the store has no `denotes` linkage yet."""
        ids = [int(i) for i in ids]
        lid = self._denotes_lid() if ids else None
        out: dict[int, set[int]] = {}
        if lid is None:
            return out
        con = self._connect()
        want = set(ids)
        CHUNK = 450
        if len(ids) > CHUNK:
            # A wide frontier (a depth-2 `neighbors` walk off a hub): the
            # `denotes` set is small -- one row per misbound concept -- so one
            # read of it beats hundreds of IN-list queries.
            pairs = con.execute(
                "SELECT concept_id, entity_id FROM entity_links WHERE linkage_id=?",
                (lid,)).fetchall()
        else:
            ph = ",".join("?" * len(ids))
            pairs = con.execute(
                f"SELECT concept_id, entity_id FROM entity_links WHERE linkage_id=? "
                f"AND (concept_id IN ({ph}) OR entity_id IN ({ph}))",
                (lid, *ids, *ids)).fetchall()
        for c, e in pairs:
            c, e = int(c), int(e)
            if c in want:
                out.setdefault(c, set()).add(e)
            if e in want:
                out.setdefault(e, set()).add(c)
        return out

    def link_denotes(self, names: "Iterable[str] | None" = None) -> dict:
        """Link every PATH-LESS concept named after an ingested doc or memory id
        (and the concept's spelling variants) to that doc/memory with a
        `denotes` edge, active partition. `names` None = every doc/memory id in
        the partition (the one-time derive op, `OPS["denotes_link"]`); else only
        those ids (GMD ingest, for the ids it just wrote or the concepts it just
        minted). Idempotent. Returns `{added, concepts, targets, multi_target}`
        -- `multi_target` counts concepts that name BOTH a doc and a memory
        (each is linked to both; spec #r7-denotes (c)).

        WHY (bug-216 rev 3, 2026-11-13). A bare `[[doc-id]]` used to bind a
        same-named path-less concept (minted by a plain wikilink mention, by
        title terms, by extraction), so 1,909+ live `rel:` rows reach only
        other citers of that concept, never the doc. R6 stops new ones; this
        edge repairs the existing ones and covers every producer that will
        ever mint such a concept, without rewriting any edge. NOT `same_as`:
        the typed-edge walk excludes `same_as` by design (variant aliasing, not
        a relation), and the walkers must cross this hop.

        Variants: the concept's `same_as` group AND the names `_concept_variants`
        spells (`b-doc` / `b_doc` / `b doc`). The names are read too because a
        sync batch buffers its `same_as` links until it commits, so a concept
        minted in the same batch has no visible group yet."""
        con = self._connect()
        pid = self._partition_id
        if names is None:
            trows = con.execute(
                "SELECT id, name FROM entities WHERE partition_id=? AND kind IN ('doc','memory')",
                (pid,)).fetchall()
        else:
            nl = sorted({str(n) for n in names if n})
            trows = []
            CH = 450
            for i in range(0, len(nl), CH):
                part = nl[i:i + CH]
                trows += con.execute(
                    f"SELECT id, name FROM entities WHERE partition_id=? "
                    f"AND kind IN ('doc','memory') AND name IN ({','.join('?' * len(part))})",
                    (pid, *part)).fetchall()
        targets: dict[str, set[int]] = {}
        for tid, tname in trows:
            targets.setdefault(str(tname), set()).add(int(tid))
        if not targets:
            return {"added": 0, "concepts": 0, "targets": 0, "multi_target": 0}
        # spelling -> the target names it stands for
        spell: dict[str, set[str]] = {}
        for tname in targets:
            canonical, variants = _concept_variants(tname)
            for v in {tname, canonical, *variants}:
                spell.setdefault(v, set()).add(tname)
        concept_for: dict[int, set[str]] = {}
        sl = sorted(spell)
        CH = 450
        for i in range(0, len(sl), CH):
            part = sl[i:i + CH]
            for cid, cname in con.execute(
                    f"SELECT id, name FROM entities WHERE partition_id=? AND kind='concept' "
                    f"AND path IS NULL AND name IN ({','.join('?' * len(part))})",
                    (pid, *part)).fetchall():
                concept_for.setdefault(int(cid), set()).update(spell[str(cname)])
        # the concepts' same_as groups (two hops: variant -> canonical -> variants)
        try:
            sa = self.get_linkage_id("same_as")
        except KeyError:
            sa = None
        frontier = list(concept_for)
        for _hop in range(2):
            if sa is None or not frontier:
                break
            nxt: list[int] = []
            for i in range(0, len(frontier), CH):
                part = frontier[i:i + CH]
                ph = ",".join("?" * len(part))
                for c, e in con.execute(
                        f"SELECT el.concept_id, el.entity_id FROM entity_links el "
                        f"JOIN entities x ON x.id = el.concept_id "
                        f"JOIN entities y ON y.id = el.entity_id "
                        f"WHERE el.linkage_id=? AND (el.concept_id IN ({ph}) "
                        f"OR el.entity_id IN ({ph})) "
                        f"AND x.kind='concept' AND x.path IS NULL AND x.partition_id=? "
                        f"AND y.kind='concept' AND y.path IS NULL AND y.partition_id=?",
                        (sa, *part, *part, pid, pid)).fetchall():
                    c, e = int(c), int(e)
                    for a, b in ((c, e), (e, c)):
                        if a in concept_for and b not in concept_for:
                            concept_for[b] = set(concept_for[a])
                            nxt.append(b)
                        elif a in concept_for:
                            concept_for[b] |= concept_for[a]
            frontier = nxt
        want: set[tuple[int, int]] = set()
        multi = 0
        for cid, tnames in concept_for.items():
            tids = {t for n in tnames for t in targets.get(n, ())}
            if len(tids) > 1:
                multi += 1
            for t in tids:
                if t != cid:
                    want.add((cid, t))
        if not want:
            return {"added": 0, "concepts": 0, "targets": len(targets), "multi_target": 0}
        lid = self._denotes_lid()
        have: set[tuple[int, int]] = set()
        if lid is None:
            self.add_linkage_type(
                DENOTES, directed=True,
                description="path-less concept denotes the doc/memory its name is the id of "
                            "(bug-216 R7)")
        else:
            cl = sorted({c for c, _t in want})
            for i in range(0, len(cl), CH):
                part = cl[i:i + CH]
                have |= {(int(c), int(e)) for c, e in con.execute(
                    f"SELECT concept_id, entity_id FROM entity_links WHERE linkage_id=? "
                    f"AND concept_id IN ({','.join('?' * len(part))})",
                    (lid, *part)).fetchall()}
        add = sorted(want - have)
        for cid, tid in add:
            self.link(DENOTES, cid, tid)
        return {"added": len(add), "concepts": len({c for c, _t in want}),
                "targets": len(targets), "multi_target": multi}

    def get_evidence(
        self, entity_id: int, linkage: str | None = None, concept_id: int | None = None
    ) -> list[dict]:
        sql = (
            "SELECT linkage_types.name AS linkage, e.concept_id, "
            "       c.name AS concept_name, e.file, e.line, e.span_end, e.detail "
            "FROM linkage_evidence e "
            "JOIN linkage_types ON linkage_types.id = e.linkage_id "
            "LEFT JOIN entities c ON c.id = e.concept_id "
            "WHERE e.entity_id = ?"
        )
        params: list = [entity_id]
        if linkage is not None:
            sql += " AND linkage_types.name = ?"
            params.append(linkage)
        if concept_id is not None:
            sql += " AND e.concept_id = ?"
            params.append(concept_id)
        return [dict(r) for r in self._connect().execute(sql, params)]

    def explain_entity(self, entity_id: int) -> list[dict]:
        """Return every (linkage, concept) the entity is a member of, plus evidence."""
        rows = [
            dict(r)
            for r in self._connect().execute(
                """
                SELECT linkage_types.name AS linkage,
                       el.concept_id        AS concept_id,
                       c.name               AS concept_name,
                       el.weight            AS weight
                FROM entity_links el
                JOIN linkage_types ON linkage_types.id = el.linkage_id
                LEFT JOIN entities c ON c.id = el.concept_id
                WHERE el.entity_id = ?
                ORDER BY linkage_types.name, c.name
                """,
                (entity_id,),
            )
        ]
        for r in rows:
            r["evidence"] = self.get_evidence(
                entity_id, linkage=r["linkage"], concept_id=r["concept_id"]
            )
        return rows

    def find_describe_targets(self, ref: str, *, limit: int = 20) -> list[dict]:
        """Resolve a user ref to candidate entities for `describe`.

        Order (first non-empty wins): numeric id → exact path → exact name
        across kinds → path suffix → name substring. The id lookup is
        cross-partition (ids are globally unique, same as
        `get_entity_by_id`); every other lookup is scoped to the active
        partition. Returns `[{id, kind, name, path, partition_id}, ...]`.
        More than one row means the ref is ambiguous — the caller decides
        whether to pick or to ask."""
        self._connect()
        cols = "id, kind, name, path, partition_id"

        def _rows(sql: str, params: tuple) -> list[dict]:
            return [
                {"id": r[0], "kind": r[1], "name": r[2], "path": r[3],
                 "partition_id": r[4]}
                for r in self._read().execute(sql, params).fetchall()
            ]

        ref = ref.strip()
        if ref.isdigit():
            got = _rows(f"SELECT {cols} FROM entities WHERE id=?", (int(ref),))
            if got:
                return got
        pid = self._partition_id
        # Exact path — accept the ref as given and as an absolute path
        # resolved against cwd, so `rmx describe src/foo.py` works from the
        # project root the same way `--path` selectors elsewhere do.
        candidates = [ref]
        try:
            resolved = str(Path(ref).resolve())
            if resolved != ref:
                candidates.append(resolved)
        except OSError:
            pass
        for cand in candidates:
            got = _rows(
                f"SELECT {cols} FROM entities WHERE partition_id=? AND path=? "
                f"ORDER BY id LIMIT ?", (pid, cand, limit))
            if got:
                return got
        got = _rows(
            f"SELECT {cols} FROM entities WHERE partition_id=? AND name=? "
            f"ORDER BY CASE kind WHEN 'concept' THEN 0 WHEN 'code' THEN 1 "
            f"WHEN 'doc' THEN 2 ELSE 3 END, id LIMIT ?", (pid, ref, limit))
        if got:
            return got
        # Suffix match on path: `describe server.py` from anywhere.
        got = _rows(
            f"SELECT {cols} FROM entities WHERE partition_id=? AND path LIKE ? "
            f"ORDER BY LENGTH(path), id LIMIT ?", (pid, f"%{ref}", limit))
        if got:
            return got
        return _rows(
            f"SELECT {cols} FROM entities WHERE partition_id=? AND name LIKE ? "
            f"ORDER BY LENGTH(name), id LIMIT ?", (pid, f"%{ref}%", limit))

    def describe_entity(
        self, entity_id: int, *, evidence_limit: int = 20,
        edge_limit: int = 200, sibling_limit: int = 200,
        include_vectors: bool = True,
    ) -> dict | None:
        """Every catalog fact stored about ONE entity, in one read.

        Joins the entity row with its outbound `(linkage, concept)`
        memberships + evidence spans, its inbound edges (rows that link TO
        it when it is a concept), same-path sibling rows (a doc and its
        anchors / a file and its symbols), the `tracked_files` sync record,
        the PageRank prior, the memory sidecar, and Lance vector presence.
        Read-only: safe on the replica slot.

        `edge_limit` / `sibling_limit` truncate the row lists (totals are
        always reported unclipped); `evidence_limit` caps evidence spans per
        outbound edge. `include_vectors=False` skips the Lance probe, which
        is the only part that touches something other than the catalog."""
        self._connect()
        row = self._read().execute(
            "SELECT id, partition_id, kind, path, name, tldr, meta, "
            "       created_at, updated_at, protected, noise, canonical_name, "
            "       vectors_updated_at "
            "FROM entities WHERE id=?", (entity_id,)
        ).fetchone()
        if row is None:
            return None
        ent = dict(row)
        ent["meta"] = _loads_or_raw(ent.get("meta"))
        prow = self._read().execute(
            "SELECT name, root_path, kind FROM partitions WHERE id=?",
            (ent["partition_id"],),
        ).fetchone()
        ent["partition"] = prow[0] if prow else None
        ent["partition_root"] = prow[1] if prow else None

        out: dict = {"entity": ent}

        # ---- outbound memberships: this entity -> concepts ----------------
        edges = [
            {"linkage": r[0], "concept_id": r[1], "concept": r[2],
             "weight": r[3]}
            for r in self._read().execute(
                "SELECT lt.name, el.concept_id, c.name, el.weight "
                "FROM entity_links el "
                "JOIN linkage_types lt ON lt.id = el.linkage_id "
                "LEFT JOIN entities c ON c.id = el.concept_id "
                "WHERE el.entity_id = ? "
                "ORDER BY el.weight DESC NULLS LAST, lt.name, c.name "
                "LIMIT ?", (entity_id, edge_limit),
            ).fetchall()
        ]
        _orow = self._read().execute(
            "SELECT COUNT(*) FROM entity_links WHERE entity_id=?", (entity_id,)
        ).fetchone()
        assert _orow is not None  # COUNT(*) always returns one row
        total_out = _orow[0]
        for e in edges:
            ev = self.get_evidence(
                entity_id, linkage=e["linkage"], concept_id=e["concept_id"])
            e["evidence_count"] = len(ev)
            e["evidence"] = ev[:evidence_limit]

        # ---- inbound: rows that link TO this entity (it as concept) -------
        inbound = [
            {"linkage": r[0], "entity_id": r[1], "name": r[2], "kind": r[3],
             "path": r[4], "weight": r[5]}
            for r in self._read().execute(
                "SELECT lt.name, el.entity_id, e.name, e.kind, e.path, el.weight "
                "FROM entity_links el "
                "JOIN linkage_types lt ON lt.id = el.linkage_id "
                "LEFT JOIN entities e ON e.id = el.entity_id "
                "WHERE el.concept_id = ? "
                "ORDER BY el.weight DESC NULLS LAST, lt.name, e.name "
                "LIMIT ?", (entity_id, edge_limit),
            ).fetchall()
        ]
        _irow = self._read().execute(
            "SELECT COUNT(*) FROM entity_links WHERE concept_id=?", (entity_id,)
        ).fetchone()
        assert _irow is not None  # COUNT(*) always returns one row
        total_in = _irow[0]
        out["links_out"] = {"total": int(total_out), "shown": edges}
        out["links_in"] = {"total": int(total_in), "shown": inbound}

        # ---- same-path siblings: the doc's anchors, the file's symbols ----
        siblings: list[dict] = []
        total_sib = 0
        if ent.get("path"):
            _srow = self._read().execute(
                "SELECT COUNT(*) FROM entities "
                "WHERE partition_id=? AND path=? AND id<>?",
                (ent["partition_id"], ent["path"], entity_id),
            ).fetchone()
            assert _srow is not None  # COUNT(*) always returns one row
            total_sib = _srow[0]
            siblings = [
                {"id": r[0], "kind": r[1], "name": r[2]}
                for r in self._read().execute(
                    "SELECT id, kind, name FROM entities "
                    "WHERE partition_id=? AND path=? AND id<>? "
                    "ORDER BY name LIMIT ?",
                    (ent["partition_id"], ent["path"], entity_id,
                     sibling_limit),
                ).fetchall()
            ]
        out["siblings"] = {"total": int(total_sib), "shown": siblings}

        # ---- tracked file (sync bookkeeping) ------------------------------
        tracked = None
        if ent.get("path"):
            trow = self._read().execute(
                "SELECT path, mtime, last_synced FROM tracked_files "
                "WHERE partition_id=? AND path=?",
                (ent["partition_id"], ent["path"]),
            ).fetchone()
            if trow:
                tracked = {"path": trow[0], "mtime": float(trow[1]),
                           "last_synced": float(trow[2])}
                try:
                    disk = os.stat(trow[0]).st_mtime
                    tracked["disk_mtime"] = disk
                    tracked["stale"] = disk > float(trow[2])
                except OSError:
                    tracked["disk_mtime"] = None
                    tracked["stale"] = None  # file is gone / unreadable
        out["tracked_file"] = tracked

        # ---- pagerank prior ----------------------------------------------
        pr = None
        try:
            prrow = self._read().execute(
                "SELECT score, computed_at FROM pagerank "
                "WHERE partition_id=? AND entity_id=?",
                (ent["partition_id"], entity_id),
            ).fetchone()
            if prrow:
                pr = {"score": float(prrow[0]),
                      "computed_at": float(prrow[1])}
        except Exception:
            pr = None  # table absent on a legacy catalog
        out["pagerank"] = pr

        # ---- memory sidecar ----------------------------------------------
        mem = None
        if ent["kind"] == "memory":
            mrow = self._read().execute(
                "SELECT content, mtype, tags, metadata, created_at, updated_at "
                "FROM memory_content WHERE entity_id=?", (entity_id,)
            ).fetchone()
            if mrow:
                mem = {
                    "content": mrow[0],
                    "mtype": mrow[1],
                    "tags": _loads_or_raw(mrow[2]) or [],
                    "metadata": _loads_or_raw(mrow[3]) or {},
                    "created_at": mrow[4],
                    "updated_at": mrow[5],
                }
        out["memory"] = mem

        # ---- dense vector presence ---------------------------------------
        vec = {"embedded_at": ent.get("vectors_updated_at")}
        if include_vectors:
            try:
                ids, mat = self.read_vectors(kind=ent["kind"], ids=[entity_id])
                vec["present"] = bool(len(ids))
                vec["dim"] = int(mat.shape[1]) if len(ids) else None
                vec["dataset"] = f"{self._partition_name}/{ent['kind']}.lance"
            except ImportError:
                vec["present"] = None
                vec["error"] = "dense extra not installed"
            except Exception as e:  # missing dataset, unreadable, etc.
                vec["present"] = None
                vec["error"] = str(e)
        out["vectors"] = vec
        return out

    def add_namespaced_concept(
        self, namespace: str, name: str, description: str | None = None
    ) -> int:
        """Convention: namespaced concepts are stored as 'ns/name'.

        The DSL parser already accepts '/' inside concept refs, so a query
        like `mentions:keyword/parser` parses as expected. Bare user concepts
        (`parser`) don't collide with namespaced ones (`keyword/parser`).
        """
        return self.add_concept(f"{namespace}/{name}", description=description)

    def list_concepts_in_namespace(self, namespace: str) -> list[Entity]:
        prefix = f"{namespace}/"
        return [
            self._row_to_entity(r)
            for r in self._connect().execute(
                "SELECT * FROM entities "
                "WHERE partition_id=? AND kind='concept' AND name LIKE ? || '%'",
                (self._partition_id, prefix),
            )
        ]

    # ---- canon (cross-partition concept matching) -------------------------

    def link_canon(
        self,
        local_concept_id: int,
        canon_partition: str,
        canon_concept_name: str,
    ) -> int:
        """Wire the active partition's concept to a canonical concept living
        in `canon_partition`. Auto-creates the canon concept if missing.
        Returns the canon concept_id.

        The same_as edge lands in entity_links (partition-blind), so siblings
        are reachable from any partition's Store via siblings_via_canon().
        The bitmap-fragment side accumulates the bit in the active partition's
        same_as fragment — fine, since traversal uses entity_links and the
        per-partition fragment isn't read for canon hops."""
        local = self.get_entity_by_id(local_concept_id)
        if local is None or local.kind != "concept":
            raise ValueError(
                f"local_concept_id={local_concept_id} is not a concept"
            )
        # Open the canon partition just long enough to ensure the canon
        # concept row exists. This auto-registers the partition too if it's
        # the first reference to that name; we then bump its kind to 'canon'
        # since link_canon is the explicit signal that this is a canon hub.
        canon_store = Store(self.root, partition=canon_partition)
        try:
            canon_id = canon_store.add_concept(canon_concept_name)
            canon_store._connect().execute(
                "UPDATE partitions SET kind='canon' WHERE name=? AND kind='repo'",
                (canon_partition,),
            )
            canon_store._connect().commit()
        finally:
            canon_store.close()
        # Record the same_as edge from the active Store. The link API treats
        # concept_id as the row anchor and entity_id as the member — for a
        # concept-to-concept edge we use the canon as the anchor and the
        # local as the member, so loading bitmap(same_as, canon_id) yields
        # all per-partition concepts that point at this canon.
        self.link("same_as", canon_id, local_concept_id)
        return canon_id

    def siblings_via_canon(self, concept_id: int) -> list[dict]:
        """Concepts in any partition that share at least one canon hub with
        the given concept_id. Returns [{id, name, partition_id, partition_name,
        canon_id, canon_name, canon_partition}, ...]. Excludes the input
        concept itself."""
        con = self._connect()
        canon_rows = con.execute(
            "SELECT el.concept_id, c.name, c.partition_id, p.name AS partition_name "
            "FROM entity_links el "
            "JOIN linkage_types lt ON lt.id = el.linkage_id "
            "JOIN entities c ON c.id = el.concept_id "
            "JOIN partitions p ON p.id = c.partition_id "
            "WHERE el.entity_id = ? AND lt.name = 'same_as'",
            (concept_id,),
        ).fetchall()
        if not canon_rows:
            return []
        out: list[dict] = []
        seen: set[int] = set()
        for canon in canon_rows:
            siblings = con.execute(
                "SELECT e.id, e.name, e.partition_id, p.name AS partition_name "
                "FROM entity_links el "
                "JOIN linkage_types lt ON lt.id = el.linkage_id "
                "JOIN entities e ON e.id = el.entity_id "
                "JOIN partitions p ON p.id = e.partition_id "
                "WHERE el.concept_id = ? AND lt.name = 'same_as' "
                "  AND e.id != ?",
                (canon["concept_id"], concept_id),
            ).fetchall()
            for s in siblings:
                if s["id"] in seen:
                    continue
                seen.add(s["id"])
                out.append({
                    "id": s["id"],
                    "name": s["name"],
                    "partition_id": s["partition_id"],
                    "partition_name": s["partition_name"],
                    "canon_id": canon["concept_id"],
                    "canon_name": canon["name"],
                    "canon_partition": canon["partition_name"],
                })
        return out

    # ---- purge / track files -----------------------------------------------

    def purge_entity(self, entity_id: int, *, _skip_lance: bool = False) -> int:
        """Remove an entity from every bitmap it's a member of, drop the row,
        and drop its dense vector from the matching Lance dataset.

        `_skip_lance=True` lets a caller that has already issued a batched
        Lance delete (e.g. `bulk_forget_memories`) suppress the redundant
        per-id Lance open. Internal flag — not part of the public contract.
        """
        con = self._connect()
        # Resolve names BEFORE deletion so log events can reference them.
        log_on = _log_enabled() and not self._replay_mode
        self_name = self._name_of(entity_id) if log_on else None
        # Look up kind upfront so the Lance side can be dropped before the
        # row goes away. `_name_of` returns (kind, name) — reuse it when
        # the logger already needs the result; otherwise do a minimal
        # single-column read. The kind is None for ids that don't exist;
        # the Lance drop short-circuits in that case.
        if self_name is not None:
            kind = self_name[0]
        else:
            row = self._read().execute(
                "SELECT kind FROM entities WHERE id=?", (entity_id,),
            ).fetchone()
            kind = row["kind"] if row else None
        if kind is not None and not _skip_lance:
            self._drop_lance_for_purge(entity_id, kind)
        es_pairs: list[tuple[str, str, str]] = []  # (linkage, c_kind, c_name)
        cs_pairs: list[tuple[str, str, str]] = []  # (linkage, e_kind, e_name)
        if log_on and self_name:
            es_pairs = [
                (r["linkage"], r["c_kind"], r["c_name"])
                for r in con.execute(
                    """
                    SELECT lt.name AS linkage, c.kind AS c_kind, c.name AS c_name
                    FROM entity_links el
                    JOIN linkage_types lt ON lt.id = el.linkage_id
                    JOIN entities c ON c.id = el.concept_id
                    WHERE el.entity_id = ?
                    """,
                    (entity_id,),
                )
            ]
            cs_pairs = [
                (r["linkage"], r["e_kind"], r["e_name"])
                for r in con.execute(
                    """
                    SELECT lt.name AS linkage, e.kind AS e_kind, e.name AS e_name
                    FROM entity_links el
                    JOIN linkage_types lt ON lt.id = el.linkage_id
                    JOIN entities e ON e.id = el.entity_id
                    WHERE el.concept_id = ?
                    """,
                    (entity_id,),
                )
            ]
        rows = con.execute(
            """
            SELECT entity_links.linkage_id, entity_links.concept_id, linkage_types.name
            FROM entity_links
            JOIN linkage_types ON linkage_types.id = entity_links.linkage_id
            WHERE entity_links.entity_id = ?
            """,
            (entity_id,),
        ).fetchall()
        # Drop the entity from every (linkage, concept) row it appears in, and — if it is also a
        # concept — clear its whole prefix row, in EVERY partition (bug-111 r1 #3).
        bits_by_ln: dict[str, list[int]] = {}
        for r in rows:
            bits_by_ln.setdefault(r["name"], []).append(self._pack(r["concept_id"], entity_id))
        n = self._clear_purged_bits(bits_by_ln, [entity_id])
        con.execute("DELETE FROM entity_links WHERE entity_id=?", (entity_id,))
        # Forward index rows where this id is the concept side also go.
        con.execute("DELETE FROM entity_links WHERE concept_id=?", (entity_id,))
        con.execute("DELETE FROM entities WHERE id=?", (entity_id,))
        con.execute("DELETE FROM concepts WHERE id=?", (entity_id,))
        # A purged citer's unresolved `rel:` lines go with it (bug-216 R10): a
        # later ingest of their target must not write an edge from a dead id.
        con.execute("DELETE FROM pending_refs WHERE source_id=?", (entity_id,))
        # Memory sidecar (no-op for non-memory rows; DuckDB's memory_content
        # has no FK clause at all — so the explicit DELETE is what guarantees
        # the sidecar row goes away).
        con.execute("DELETE FROM memory_content WHERE entity_id=?", (entity_id,))
        con.execute(
            "DELETE FROM tracked_files WHERE partition_id=? AND path = "
            "(SELECT path FROM entities WHERE id=?)",
            (self._partition_id, entity_id),
        )
        con.commit()
        if log_on and self_name:
            kind, name = self_name
            for linkage, c_kind, c_name in es_pairs:
                self._log_event(
                    "unlink",
                    **edge_fields(linkage, c_kind, c_name, kind, name),
                )
            for linkage, e_kind, e_name in cs_pairs:
                self._log_event(
                    "unlink",
                    **edge_fields(linkage, kind, name, e_kind, e_name),
                )
            self._log_event("tombstone", kind=kind, name=name)
        return n

    def fold_concept_dups(self, *, dry_run: bool = False) -> dict:
        """Fold every kind=concept entity whose (partition, name) collides
        with a kind=memory entity in the SAME partition into that memory:
        migrate the concept's graph edges onto the memory, then purge the
        concept.

        Repairs pre-0.7.6 duplicate-node debt — the GMD `__root__` node minted
        a concept twinning the doc-level memory, splitting a subject's edges
        across two nodes. New ingests no longer create the dup (ingest_gmd
        fix); this cleans the ones already on disk. Active partition only.

        Edges already present on the memory are left untouched (the memory's
        post-reingest weights are authoritative); only edges the memory lacks
        are migrated. Self-loops (concept↔its own memory) are dropped.

        Returns {folded, edges_migrated, dry_run}."""
        con = self._connect()
        pairs = con.execute(
            """
            SELECT c.id AS cid, m.id AS mid
            FROM entities c
            JOIN entities m
              ON c.name = m.name AND c.partition_id = m.partition_id
            WHERE c.kind = 'concept' AND m.kind = 'memory'
              AND c.partition_id = ?
            """,
            (self._partition_id,),
        ).fetchall()

        folded = 0
        folded_ids: list[int] = []
        edges_migrated = 0
        for row in pairs:
            cid, mid = int(row["cid"]), int(row["mid"])
            if cid == mid:
                continue
            # The concept as the SOURCE side (concept_id=cid).
            out_edges = con.execute(
                "SELECT lt.name AS ln, el.entity_id AS eid, el.weight AS w "
                "FROM entity_links el JOIN linkage_types lt "
                "ON lt.id = el.linkage_id WHERE el.concept_id = ?",
                (cid,),
            ).fetchall()
            # The concept as the OBJECT side (entity_id=cid).
            in_edges = con.execute(
                "SELECT lt.name AS ln, el.concept_id AS cpid, el.weight AS w "
                "FROM entity_links el JOIN linkage_types lt "
                "ON lt.id = el.linkage_id WHERE el.entity_id = ?",
                (cid,),
            ).fetchall()
            if dry_run:
                folded += 1
                edges_migrated += len(out_edges) + len(in_edges)
                continue
            # Edges the memory already carries — don't clobber its weights.
            m_out = {
                (r["ln"], int(r["eid"])) for r in con.execute(
                    "SELECT lt.name AS ln, el.entity_id AS eid "
                    "FROM entity_links el JOIN linkage_types lt "
                    "ON lt.id = el.linkage_id WHERE el.concept_id = ?",
                    (mid,),
                )
            }
            m_in = {
                (r["ln"], int(r["cpid"])) for r in con.execute(
                    "SELECT lt.name AS ln, el.concept_id AS cpid "
                    "FROM entity_links el JOIN linkage_types lt "
                    "ON lt.id = el.linkage_id WHERE el.entity_id = ?",
                    (mid,),
                )
            }
            for e in out_edges:
                tgt = int(e["eid"])
                if tgt == mid or (e["ln"], tgt) in m_out:
                    continue
                self.link(e["ln"], mid, tgt, weight=e["w"])
                edges_migrated += 1
            for e in in_edges:
                src = int(e["cpid"])
                if src == mid or (e["ln"], src) in m_in:
                    continue
                self.link(e["ln"], src, mid, weight=e["w"])
                edges_migrated += 1
            self.purge_entity(cid, _skip_lance=True)
            folded_ids.append(cid)
            folded += 1

        # One Lance delete for the fold, not one per concept (bug-085).
        failed0 = getattr(self, "vector_delete_failures", 0)
        self._drop_lance_for_purge_batch({"concept": folded_ids})
        if not dry_run and folded:
            self.flush_fragments()
        return {"folded": folded, "edges_migrated": edges_migrated,
                "dry_run": dry_run,
                "vector_delete_failed":
                    getattr(self, "vector_delete_failures", 0) - failed0}

    def purge_orphan_gmd_blocks(self, *, dry_run: bool = True) -> dict:
        """Purge the GMD block nodes whose memory or doc is gone, in the ACTIVE
        partition (bug-302, 2026-11-24): the debt every forget left before
        bug-302 made forgets take their blocks (3 on the live dev store, which
        bug-300's by-name block join would credit to any memory re-added under
        that name). `rmx memory dedup --orphan-blocks`; DRY RUN BY DEFAULT --
        the dry run lists them and purges nothing.

        Its own step, not folded into `fold_concept_dups`: on the live dev
        store that fold would also merge 403 body-term concepts into their
        same-named memories (a read-only copy, 2026-11-24), a graph change this
        repair must not carry. A candidate whose meta does not parse cannot be
        judged; it is named in `orphan_blocks_unreadable` and kept.

        Returns {orphan_blocks, orphan_block_names, orphan_blocks_unreadable,
        dry_run, vector_delete_failed}."""
        orphans, unreadable = self._orphan_gmd_block_rows()
        failed0 = getattr(self, "vector_delete_failures", 0)
        if not dry_run and orphans:
            self._bulk_purge_ids(orphans)
            self.flush_fragments()
        return {"orphan_blocks": len(orphans),
                "orphan_block_names": [n for _i, _k, n in orphans],
                "orphan_blocks_unreadable": unreadable, "dry_run": dry_run,
                "vector_delete_failed":
                    getattr(self, "vector_delete_failures", 0) - failed0}

    def _orphan_gmd_block_rows(self) -> "tuple[list[tuple[int, str, str]], list[str]]":
        """`(rows, unreadable)`: the GMD block nodes in the ACTIVE partition whose
        `meta.doc` names no `kind=memory` and no `kind=doc` row there, as
        `(id, 'concept', name)`; and the names of `#`-named concepts whose meta
        does not parse, which cannot be judged (bug-302). Only rows ingest_gmd
        stamped `gmd_node` are candidates, so a concept that merely has `#` in
        its name (a learned `query/…#…`) is never one."""
        con = self._connect()
        pid = self._partition_id
        owners = {str(r[0]) for r in con.execute(
            "SELECT name FROM entities WHERE partition_id=? AND kind IN ('memory','doc')",
            (pid,)).fetchall()}
        rows: list[tuple[int, str, str]] = []
        unreadable: list[str] = []
        for eid, name, meta in con.execute(
                "SELECT id, name, meta FROM entities WHERE partition_id=? "
                "AND kind='concept' AND instr(name, '#') > 0 AND meta IS NOT NULL "
                "ORDER BY name", (pid,)).fetchall():
            try:
                m = json.loads(meta)
            except (TypeError, ValueError):
                unreadable.append(str(name))
                continue
            if not isinstance(m, dict) or not m.get("gmd_node"):
                continue
            doc = m.get("doc")
            if isinstance(doc, str) and doc and doc not in owners:
                rows.append((int(eid), "concept", str(name)))
        return rows, unreadable

    def purge_legacy_relpath_doc(self, rel: str, abs_path: str) -> int:
        """Remove ONLY the `doc` row named by a GMD file's project relpath, before
        the file is re-derived; returns the rows removed (0 or 1).

        Task 31.1 R6 (bug-264, rulings L144 / L295 (2), 2026-11-27). The markdown
        semantic pass re-creates that relpath-named row on every sync, so the
        guard in `sync._sync_one` and `ingest._ingest_markdown_gmd` fired on
        EVERY edit of every synced GMD doc and called `purge_path`, which took
        the doc-id row and every anchor with their inbound `rel:` edges; the
        citing docs were unchanged, so nothing wrote those edges back until a
        forced reingest. Here the doc-id row, the anchors and every link at
        either end of them are untouched (the GMD pass updates them in place);
        the relpath row goes so the semantic pass writes its links fresh.

        One `purge_entity` (its `unlink` / `tombstone` events); no
        `tracked_files` row is deleted and no `untrack` is logged: the path is
        the doc-id row's path too, and the semantic pass stamps it. Selected as
        the old guard's `purge_path(abs_path)` selected it: the relpath row of
        THIS file (its `path` is `abs_path`, literal or resolved), so a row of
        that name another file owns is not touched. No such row: a no-op.

        The one site both GMD dispatches call (L303 (5): I1.d's AC-2 re-keys
        this purge, and the second task to merge rebases onto one helper)."""
        e = self.get_entity("doc", rel)
        if e is None:
            return 0
        if "gmd_version" in (e.meta or {}):
            # The GMD pass owns this row: a lenient (plain-markdown) doc's id IS
            # its relpath, so this row is its doc-id row and the GMD pass
            # updates it in place like any GMD doc (bug-353, ruling L325 (2)).
            # Purged here, its inbound `rel:` edges went with it on every
            # `rmx ingest`, and the resume-skipped citers never re-bound.
            return 0
        if e.path and e.path != abs_path and \
                os.path.realpath(e.path) != os.path.realpath(abs_path):
            return 0
        self.purge_entity(e.id)
        return 1

    def purge_path(self, abs_path: str) -> int:
        """Remove every entity (file + per-function) anchored at abs_path.
        Returns the number of *entities* removed. Scoped to the active
        partition so two partitions tracking the same path stay isolated.

        EXCEPT the anchor concepts the memory bridge owns (task 26.2, ch-bsd r1
        #b-1, 2026-11-10): a memory file's `x#anchor` rows are kept, counted on
        `memory_anchors_kept`, and every caller that reports a purge reports
        that count. A memdir inside a git project under `.claude/` reaches this
        through the post-commit `rmx sync --since`, `sync -f` and `sync -i`
        (`should_ignore` is True for any dot-segment); purging the anchors there
        was permanent, because the bridge's gate then sees the file unchanged
        and never re-creates them. Ownership is read, not stamped: see
        `_memory_owned_anchor_ids`. The memory's own row has no `path` and is
        never selected here; forgetting a memory goes through `forget_memory`
        / `forget_by_selector`, which this guard does not touch."""
        con = self._connect()
        found = [
            (r[0], r[1], r[2]) for r in con.execute(
                "SELECT id, kind, name FROM entities WHERE partition_id=? AND path=?",
                (self._partition_id, abs_path),
            )
        ]
        kept = self._memory_owned_anchor_ids(abs_path, found)
        if kept:
            self.memory_anchors_kept = getattr(self, "memory_anchors_kept", 0) + len(kept)
        rows = [(eid, kind) for eid, kind, _name in found if eid not in kept]
        ids = [eid for eid, _kind in rows]
        # ONE Lance delete per kind, not per entity (bug-085). Each Lance
        # delete is a full commit; on a `code.lance` carrying 60,944 versions
        # it cost ~1-2 s, so a watch re-sync of store.py (221 symbols) held
        # `_store_lock` for 6+ minutes and every client queued behind it.
        ids_by_kind: dict[str, list[int]] = {}
        for eid, kind in rows:
            ids_by_kind.setdefault(kind, []).append(int(eid))
        self._drop_lance_for_purge_batch(ids_by_kind)
        for eid in ids:
            self.purge_entity(eid, _skip_lance=True)
        # An `untrack` only for a tracked row that was there (bsd-331 S2's sync leg: an
        # unchanged `rmx sync -f` of the tree logged one per ignored or unsupported file it
        # purged, 82 events with nothing removed): no row and no entity, no write, no event.
        had = con.execute(
            "SELECT 1 FROM tracked_files WHERE partition_id=? AND path=?",
            (self._partition_id, abs_path),
        ).fetchone() is not None
        if had:
            con.execute(
                "DELETE FROM tracked_files WHERE partition_id=? AND path=?",
                (self._partition_id, abs_path),
            )
            con.commit()
            self._log_event("untrack", path=abs_path)
        return len(ids)

    def _memory_owned_anchor_ids(
        self, abs_path: str, found: "list[tuple[int, str, str]]", *,
        caller: "str | None" = None,
    ) -> "set[int]":
        """The ids in `found` (`(id, kind, name)` rows at `abs_path`) that are
        anchors the memory bridge owns: a `kind=concept` row named
        `<doc_id>#<anchor>` where a `kind=memory` row named `<doc_id>` in the
        ACTIVE partition records `memory_content.metadata.source_path` = this
        path, compared literally AND resolved (task 26.2 r1 #b-1, 2026-11-10).

        WHY `source_path` and not a stamp on the anchors: `source_path` is the
        record the bridge already keeps and its gate already reads (26.2), so
        the anchors of every memory already in a live store are protected
        without a re-bridge -- a stamp would leave every existing anchor
        unprotected, and the gate never re-bridges an unchanged file to add it.
        It also ends with the memory: once a memory row is forgotten through
        its audited path (`forget_memory`, `forget_by_selector`), its anchors
        are no longer owned and the next purge of that path removes them, where
        a stamp would protect orphans forever. A memory whose `source_path`
        names another file does not own these rows (a project doc with the same
        GMD id is purged as before).

        Resolved as well as literal: callers purge the resolved path (`sync`
        resolves `ap`, `-i` resolves its argument), while a hash-only (marker-
        off) row stores the path the bridge was handed, which may be a symlink
        form. A memory row whose metadata does not parse RAISES
        `MemoryOwnershipError`: ownership
        cannot be decided, and neither deleting nor keeping silently is
        acceptable on a memory path (CLAUDE.md #no-silent-failures).

        `caller` names the step that asked, for that error's text (default
        `purge_path(<path>)`). The GMD removal step (task 31.1 R6, ruling L322)
        passes its own name, so a refusal never names a purge that never ran."""
        by_doc: dict[str, list[int]] = {}
        for eid, kind, name in found:
            if kind == "concept" and "#" in (name or ""):
                by_doc.setdefault(name.partition("#")[0], []).append(int(eid))
        if not by_doc:
            return set()
        target = os.path.realpath(abs_path)
        who = caller or f"purge_path({abs_path!r})"
        con = self._connect()
        owned: set[int] = set()
        for doc_id, eids in by_doc.items():
            for name, meta_json in con.execute(
                    "SELECT e.name, mc.metadata FROM entities e "
                    "JOIN memory_content mc ON mc.entity_id = e.id "
                    "WHERE e.partition_id = ? AND e.kind = 'memory' AND e.name = ?",
                    (self._partition_id, doc_id)).fetchall():
                try:
                    meta = json.loads(meta_json) if meta_json else {}
                except (TypeError, ValueError) as exc:
                    raise MemoryOwnershipError(
                        f"{who}: memory {name!r} has unreadable "
                        f"metadata JSON ({exc}); cannot tell whether it owns the "
                        f"anchors at this path") from exc
                if not isinstance(meta, dict):
                    raise MemoryOwnershipError(
                        f"{who}: memory {name!r} metadata is a "
                        f"{type(meta).__name__}, not an object; cannot tell whether it "
                        f"owns the anchors at this path")
                sp = meta.get("source_path")
                if sp and (sp == abs_path or os.path.realpath(sp) == target):
                    owned.update(eids)
                    break
        return owned

    # -- protected / noise flag CRUD + forget -------------------------------
    #
    # The replay log already carries `protect` / `noise` / `tombstone` events
    # (see `_apply_event`); these are the on-demand emitters + a selector layer
    # so the CLI can read, set, clear, and delete by name / glob / namespace.

    def find_entity_ids(
        self, *, names=None, like=None, namespace=None, kind=None,
        protected=None, noise=None,
    ) -> "list[tuple[int, str, str, int, int]]":
        """Resolve entities in the ACTIVE partition by any combination of
        selectors. Returns `(id, name, kind, protected, noise)` rows sorted by
        name. `names` is exact-match; `like` is a SQL LIKE glob; `namespace`
        is shorthand for the `NS/%` prefix; `kind` / `protected` / `noise`
        refine. No selector → every entity in the partition."""
        where = ["partition_id = ?"]
        params: list = [self.partition_id]
        if names:
            where.append("name IN (" + ",".join("?" * len(names)) + ")")
            params += list(names)
        if like:
            where.append("name LIKE ?")
            params.append(like)
        if namespace:
            where.append("name LIKE ?")
            params.append(f"{namespace}/%")
        if kind:
            where.append("kind = ?")
            params.append(kind)
        if protected is not None:
            where.append("protected = ?")
            params.append(1 if protected else 0)
        if noise is not None:
            where.append("noise = ?")
            params.append(1 if noise else 0)
        rows = self._connect().execute(
            f"SELECT id, name, kind, protected, noise FROM entities "
            f"WHERE {' AND '.join(where)} ORDER BY name", params,
        ).fetchall()
        return [(r[0], r[1], r[2], r[3], r[4]) for r in rows]

    def set_entity_flag(self, ids, flag: str, value: bool) -> int:
        """Set `protected` or `noise` to `value` on each id, emitting one
        replayable event per row so the flag survives a rebuild-from-log.
        Returns the number of rows changed."""
        if flag not in ("protected", "noise"):
            raise ValueError(f"unknown flag: {flag}")
        ids = list(ids)
        if not ids:
            return 0
        con = self._connect()
        now = time.time()
        v = 1 if value else 0
        ev = "protect" if flag == "protected" else "noise"
        n = 0
        for eid in ids:
            row = con.execute(
                "SELECT kind, name FROM entities WHERE id=?", (eid,)).fetchone()
            if not row:
                continue
            con.execute(
                f"UPDATE entities SET {flag}=?, updated_at=? WHERE id=?",
                (v, now, eid))
            self._log_event(ev, kind=row["kind"], name=row["name"], value=v)
            n += 1
        self._maybe_commit(con)
        return n

    def set_flag_by_selector(self, flag: str, value: bool, **selectors) -> dict:
        """Resolve `selectors` (see `find_entity_ids`) then set `flag`. Returns
        `{count, names}` so the caller can report exactly what changed."""
        rows = self.find_entity_ids(**selectors)
        names = [r[1] for r in rows]
        count = self.set_entity_flag([r[0] for r in rows], flag, value)
        return {"count": count, "names": names}

    def forget_by_selector(self, *, dry_run: bool = False, **selectors) -> dict:
        """Resolve `selectors` then bulk-purge them (drops the row, every bitmap
        membership, linkage evidence, memory sidecar, and the Lance vector;
        emits a `tombstone` per id so the delete replays). `dry_run` previews
        the matched names without deleting. Returns `{forgotten, names,
        dry_run}`.

        Uses the batched `_bulk_purge_ids` path so a large selection (e.g.
        `forget --kind code` over a partition's thousands of rows) completes in
        one pass instead of a per-entity loop that times out the daemon RPC.
        The graph result is identical to looping `purge_entity`."""
        rows = self.find_entity_ids(**selectors)
        names = [r[1] for r in rows]
        if dry_run:
            return {"forgotten": 0, "names": names, "dry_run": True}
        failed0 = getattr(self, "vector_delete_failures", 0)
        # A selected memory's GMD block nodes go with it (bug-302), minus any
        # block the selector already matched (it is counted in `forgotten`).
        selected = {int(r[0]) for r in rows}
        blocks = [b for b in self._memory_block_rows(
            int(r[0]) for r in rows if r[2] == "memory") if b[0] not in selected]
        self._bulk_purge_ids([(int(r[0]), r[2], r[1]) for r in rows])
        blocks_purged = self._purge_memory_blocks(blocks)
        return {"forgotten": len(rows), "names": names, "dry_run": False,
                "blocks_purged": blocks_purged,
                "vector_delete_failed":
                    getattr(self, "vector_delete_failures", 0) - failed0}

    def _clear_purged_bits(self, bits_by_ln: "dict[str, list[int]]", ids: "list[int]") -> int:
        """Discard purged entities' bits, and clear the concept-prefix row of every purged id, in
        EVERY partition's fragments. Returns bits discarded + prefix rows cleared.

        bug-111 r1 #3 (2026-10-14): both purge paths loaded only the CURRENT binding's fragments,
        but `entity_links` is global. An entity linked as part-of a doc in another partition kept
        its bit there after the doc was purged — a dead-concept bit, bug-111's own symptom — and an
        entity purged under a foreign binding kept its bit in its own partition. Each partition is
        visited through `with_partition`, so its bits land in its own per-binding cache and dirty
        set (bug-105) and the next flush writes them under the right partition. Caller holds the
        writer lock.

        The binding is swapped directly, as `flush_fragments` does, from ONE read of `partitions`
        (bug-111 r2 #1): `with_partition` ran an `INSERT OR IGNORE` + commit + a by-name lookup
        per partition per purge (+25-28% on 200 purges, 3.75 ms each) and lacks
        `_ensure_partition`'s damaged-zonemap fallback, so a bad zonemap would have made every
        purge raise."""
        canon_bits: dict[str, list[int]] = {}
        for ln, bits in bits_by_ln.items():
            canon_bits.setdefault(_canonical_verb(ln), []).extend(bits)
        ranges = [(kid << _CONCEPT_SHIFT, (kid + 1) << _CONCEPT_SHIFT) for kid in ids]
        linkages = [lk["name"] for lk in self.list_linkages()]
        bindings = [(int(r[0]), r[1]) for r in self._connect().execute(
            "SELECT id, name FROM partitions ORDER BY id").fetchall()]
        n = 0
        prev = (self._partition_id, self._partition_name)
        try:
            for pid, pname in bindings:
                self._partition_id, self._partition_name = pid, pname
                for ln in linkages:
                    frag = self._load_fragment(ln)
                    changed = False
                    for bit in canon_bits.get(_canonical_verb(ln), ()):
                        if bit in frag:
                            frag.discard(bit)
                            changed = True
                            n += 1
                    for start, end in ranges:
                        if frag.range_cardinality(start, end) > 0:
                            frag.remove_range(start, end)
                            changed = True
                            n += 1
                    if changed:
                        self._dirty_fragments.add(ln)
        finally:
            self._partition_id, self._partition_name = prev
        return n

    def _bulk_purge_ids(self, info: "list[tuple[int, str, str]]") -> int:
        """Batched purge of `(id, kind, name)` triples — the scalable sibling of
        `purge_entity`. One-pass bitmap-fragment cleanup + chunked SQL deletes +
        per-id tombstones. Produces the same graph state as looping
        `purge_entity`, but issues O(#linkages) fragment scans and O(rows/chunk)
        DELETEs instead of O(#entities) of each. Caller owns lock/partition."""
        if not info:
            return 0
        con = self._connect()
        ids = [int(i) for i, _k, _n in info]
        chunk = 900

        def _chunks(seq):
            for i in range(0, len(seq), chunk):
                yield seq[i:i + chunk]

        # 1. Lance: one drop per kind (not per id).
        ids_by_kind: dict[str, list[int]] = {}
        for eid, kind, _name in info:
            ids_by_kind.setdefault(kind, []).append(int(eid))
        # Failures are printed + counted inside (ch-bsd r7 #s-2); the outer
        # `except: pass` this replaced hid them a second time.
        self._drop_lance_for_purge_batch(ids_by_kind)

        # 2. Bitmap cleanup. Entity-side: gather the (linkage, packed-bit) set
        #    for edges where a killed id is the ENTITY, then discard. Concept-
        #    side: for ids that are a concept prefix, remove the whole row range.
        bits_by_ln: dict[str, list[int]] = {}
        for ck in _chunks(ids):
            ph = ",".join("?" * len(ck))
            for r in con.execute(
                f"SELECT lt.name AS ln, el.concept_id AS cid, el.entity_id AS eid "
                f"FROM entity_links el JOIN linkage_types lt "
                f"ON lt.id = el.linkage_id WHERE el.entity_id IN ({ph})", ck,
            ).fetchall():
                bits_by_ln.setdefault(r["ln"], []).append(
                    self._pack(int(r["cid"]), int(r["eid"])))
        self._clear_purged_bits(bits_by_ln, ids)

        # 3. Chunked SQL deletes. tracked_files first (needs entities.path).
        for ck in _chunks(ids):
            ph = ",".join("?" * len(ck))
            con.execute(
                f"DELETE FROM tracked_files WHERE partition_id=? AND path IN "
                f"(SELECT path FROM entities WHERE id IN ({ph}) "
                f" AND path IS NOT NULL)", [self._partition_id, *ck])
            con.execute(f"DELETE FROM entity_links WHERE entity_id IN ({ph})", ck)
            con.execute(f"DELETE FROM entity_links WHERE concept_id IN ({ph})", ck)
            con.execute(f"DELETE FROM memory_content WHERE entity_id IN ({ph})", ck)
            con.execute(f"DELETE FROM concepts WHERE id IN ({ph})", ck)
            con.execute(f"DELETE FROM entities WHERE id IN ({ph})", ck)
        con.commit()

        # 4. Per-id tombstones so rebuild_index_from_log doesn't resurrect them.
        if _log_enabled() and not self._replay_mode:
            for _eid, kind, name in info:
                self._log_event("tombstone", kind=kind, name=name)
        return len(ids)

    def mark_tracked(self, abs_path: str, mtime: float) -> None:
        """Track `abs_path` at `mtime`: written and logged (`track`) when the path is new or
        its stored mtime differs; an equal mtime writes nothing (task 33.1 D2): `last_synced`
        stays, and `stats --stale` reads `mtime > last_synced`, which an unchanged mtime never
        meets."""
        now = time.time()
        con = self._connect()
        cur = con.execute(
            "SELECT mtime FROM tracked_files WHERE partition_id = ? AND path = ?",
            (self._partition_id, abs_path)).fetchone()
        if cur is not None and cur[0] == mtime:
            return
        con.execute(
            "INSERT INTO tracked_files(partition_id, path, mtime, last_synced) "
            "VALUES (?,?,?,?) "
            "ON CONFLICT(partition_id, path) DO UPDATE SET "
            "  mtime=excluded.mtime, last_synced=excluded.last_synced",
            (self._partition_id, abs_path, mtime, now),
        )
        con.commit()
        self._log_event("track", path=abs_path, mtime=mtime)

    def bulk_mark_tracked(self, rows: "list[tuple[str, float]]") -> None:
        """Mark many `(abs_path, mtime)` pairs tracked in one batched write.

        Bulk equivalent of `mark_tracked`: a single Arrow `INSERT...SELECT`
        plus one `_maybe_commit`,
        instead of a per-row INSERT + `con.commit()` each. Used by gated
        ingest passes that mark thousands of files at once (e.g. the
        `pysem:` markers for the `--semantic` Python pass) — per-row
        `mark_tracked` would force thousands of commits. Skips `_log_event`:
        these are internal gate markers, not user-facing mutations."""
        if not rows:
            return
        now = time.time()
        con = self._connect()
        conflict = ("ON CONFLICT(partition_id, path) DO UPDATE SET "
                    "  mtime=excluded.mtime, last_synced=excluded.last_synced")
        bulk_write(
            con,
            "INSERT INTO tracked_files(partition_id, path, mtime, last_synced) "
            "SELECT partition_id, path, mtime, last_synced FROM {view} " + conflict,
            ["partition_id", "path", "mtime", "last_synced"],
            [(self._partition_id, r[0], float(r[1]), now) for r in rows],
            types={"partition_id": "int64", "path": "string", "mtime": "float64",
                   "last_synced": "float64"},
            view="_rmx_bulk_tracked",
        )
        self._maybe_commit(con)

    def get_tracked_mtime(self, abs_path: str) -> float | None:
        """Return the tracked mtime for `abs_path` in the active partition,
        or None if the file isn't tracked. Used by sync to skip files whose
        on-disk mtime matches the indexed copy."""
        row = self._connect().execute(
            "SELECT mtime FROM tracked_files "
            "WHERE partition_id=? AND path=?",
            (self._partition_id, abs_path),
        ).fetchone()
        return float(row[0]) if row else None

    def list_tracked(self) -> list[tuple[str, float]]:
        return [
            (r[0], r[1])
            for r in self._connect().execute(
                "SELECT path, mtime FROM tracked_files WHERE partition_id=?",
                (self._partition_id,),
            )
        ]

    def stamp_derive(self, pass_name: str, *, version: "str | None" = None,
                     at: "float | None" = None,
                     code_hash: "str | None" = None,
                     duration_s: "float | None" = None) -> str:
        """Record that `pass_name` derived this partition's graph, with the
        version of the code that did it (bug-039).

        Called at the END of a pass, so a crashed ingest leaves the previous
        stamp standing rather than claiming a derive that did not finish.
        Upserts on `(partition_id, pass_name)`: the question is always "which
        code derived what is in the store NOW", never a history.
        """
        from refmatrix import __version__ as _running

        v = version or _running
        ts = time.time() if at is None else float(at)
        # The PASS's hash, not the union (task 15.1): a stamp carrying the
        # union would be compared against a per-pass hash and never match.
        ch = code_hash if code_hash is not None else derive_code_hash(pass_name)
        con = self._connect()
        con.execute(
            "INSERT INTO derive_stamps"
            "(partition_id, pass_name, version, derived_at, code_hash) "
            "VALUES (?,?,?,?,?) "
            "ON CONFLICT(partition_id, pass_name) DO UPDATE SET "
            "  version=excluded.version, derived_at=excluded.derived_at, "
            "  code_hash=excluded.code_hash",
            (self._partition_id, pass_name, v, ts, ch),
        )
        # Same transaction as the stamp (task 15.2): a stamp claiming a derive
        # the history did not record would make the pair disagree, and the pair
        # is only useful if it cannot. A failure here is SAID and the derive
        # stands — losing the derive would be worse than losing its record.
        try:
            self._write_derive_history(pass_name, v, ts, ch,
                                       duration_s=duration_s)
        except Exception as exc:      # noqa: BLE001 — said, never mute
            import sys as _sys
            print(f"warning: derive history for `{pass_name}` not recorded: "
                  f"{type(exc).__name__}: {exc}", file=_sys.stderr)
        con.commit()
        return v

    def unstamp_derive(self, pass_name: str) -> bool:
        """Remove `pass_name`'s stamp from the bound partition; True if one was
        there.

        For a stamp that is WRONG, never for one that is merely old: bug-098
        wrote a project ingest's `ingest`/`semantic` stamps into a sessions
        partition, and `stamp_derive` can only upsert, so the false claim
        "derived by ingest" outlived the repair. `derive_history` is left
        alone: it records what ran, including the misattributed run."""
        con = self._connect()
        removed = con.execute(
            "DELETE FROM derive_stamps WHERE partition_id = ? AND pass_name = ? "
            "RETURNING pass_name",
            (self._partition_id, pass_name),
        ).fetchall()
        con.commit()
        return bool(removed)

    # Rows kept per (partition, pass). The NUMBER is a table bound, not a time
    # window: it is small enough that this table never becomes the thing you
    # have to prune. It is NOT "a release arc" — that claim was in this comment
    # through two audits (ch-bsd r1 #s-3, r2 unchanged) and it is wrong by a
    # wide margin. Measured on this store: 12 gmd derives in 2.66 h, so 50 rows
    # is roughly ELEVEN HOURS of active development, not a release. Anyone
    # sizing this for a history question should measure their own derive rate
    # rather than trust a horizon.
    DERIVE_HISTORY_MAX = 50

    def _has_table(self, name: str) -> bool:
        """Does this catalog carry `name`?

        Checked rather than caught: narrowing on an exception message is how a
        real failure gets read as "absent". A store opened from an older schema
        is a normal state on a machine mid-deploy, where the CLI and the daemon
        can be different versions by design.
        """
        try:
            row = self._connect().execute(
                "SELECT count(*) FROM information_schema.tables "
                "WHERE table_name=?", (name,)).fetchone()
            return bool(row and row[0])
        except Exception:
            return False

    def derive_counts(self) -> dict:
        """The partition's structural shape — what a derive left behind.

        A FIXED key set, so two rows are comparable without knowing which
        version wrote them, and cheap: these run at the end of a pass that has
        already walked the whole corpus.

        `entity_links` and `linkage_evidence` carry no `partition_id`, so they
        are scoped by joining `entities` — the same way every partition-scoped
        query in this module does it. Counting them unscoped would report the
        whole store's totals for one partition and make every diff wrong in the
        same direction, which is the kind of error that looks like a result.
        """
        con = self._connect()
        pid = self._partition_id

        def one(sql: str) -> int:
            row = con.execute(sql, (pid,)).fetchone()
            return int(row[0]) if row and row[0] is not None else 0

        by_kind = {
            r[0]: int(r[1])
            for r in con.execute(
                "SELECT kind, count(*) FROM entities WHERE partition_id=? "
                "GROUP BY kind", (pid,)).fetchall()
        }
        return {
            "entities": sum(by_kind.values()),
            "by_kind": by_kind,
            "concepts": by_kind.get("concept", 0),
            "links": one("SELECT count(*) FROM entity_links el "
                         "JOIN entities e ON e.id=el.entity_id "
                         "WHERE e.partition_id=?"),
            "evidence": one("SELECT count(*) FROM linkage_evidence ev "
                            "JOIN entities e ON e.id=ev.entity_id "
                            "WHERE e.partition_id=?"),
            "memory_content": one("SELECT count(*) FROM memory_content mc "
                                  "JOIN entities e ON e.id=mc.entity_id "
                                  "WHERE e.partition_id=?"),
            "tracked_files": one("SELECT count(*) FROM tracked_files "
                                 "WHERE partition_id=?"),
            "bitmap_fragments": one("SELECT count(*) FROM bitmap_fragments "
                                    "WHERE partition_id=?"),
            "pagerank": one("SELECT count(*) FROM pagerank WHERE partition_id=?"),
        }

    def derive_history(self, pass_name: "str | None" = None,
                       limit: int = 20) -> "list[dict]":
        """Recorded derives, NEWEST FIRST. `counts` comes back parsed.

        Empty means NO HISTORY, never "a derive that produced nothing": a
        pre-15.2 store has stamps and no rows, and a zero baseline would make
        the next derive look like it created the entire graph.
        """
        con = self._connect()
        if not self._has_table("derive_history"):
            # A store whose schema predates task 15.2 has NO HISTORY, which is
            # a real answer and not an error. Raising here crashed
            # `rmx derive log` against the live store on the first real run:
            # the deployed daemon predates the table, so the dev CLI read a
            # catalog that legitimately lacks it.
            return []
        sql = ("SELECT id, pass_name, version, code_hash, derived_at, "
               "       duration_s, pruned, counts "
               "FROM derive_history WHERE partition_id=?")
        params: list = [self._partition_id]
        if pass_name:
            sql += " AND pass_name=?"
            params.append(pass_name)
        sql += " ORDER BY derived_at DESC, id DESC LIMIT ?"
        params.append(int(limit))
        out = []
        for r in con.execute(sql, tuple(params)).fetchall():
            try:
                counts = json.loads(r[7]) if r[7] else {}
            except (TypeError, ValueError):
                # A row whose counts cannot be parsed is reported AS unreadable
                # rather than as empty: {} would diff as "everything vanished".
                counts = {"error": "unparseable counts"}
            out.append({"id": r[0], "pass_name": r[1], "version": r[2],
                        "code_hash": r[3], "derived_at": float(r[4]),
                        "duration_s": r[5], "pruned": int(r[6] or 0),
                        "counts": counts})
        return out

    def _write_derive_history(self, pass_name: str, version: str, at: float,
                              code_hash: "str | None",
                              duration_s: "float | None" = None) -> dict:
        """Append one history row and prune the pass back to the cap."""
        con = self._connect()
        try:
            counts = self.derive_counts()
        except Exception as exc:      # noqa: BLE001 — recorded, never silent
            # A partial object would read as real numbers. Say it failed.
            counts = {"error": f"{type(exc).__name__}: {exc}"}
        nxt = con.execute(
            "SELECT COALESCE(MAX(id), 0) + 1 FROM derive_history").fetchone()[0]
        keep = int(self.DERIVE_HISTORY_MAX)
        doomed = [
            r[0] for r in con.execute(
                "SELECT id FROM derive_history "
                "WHERE partition_id=? AND pass_name=? "
                "ORDER BY derived_at DESC, id DESC LIMIT 1000 OFFSET ?",
                (self._partition_id, pass_name, keep - 1),
            ).fetchall()
        ]
        for did in doomed:
            con.execute("DELETE FROM derive_history WHERE id=?", (did,))
        con.execute(
            "INSERT INTO derive_history"
            "(id, partition_id, pass_name, version, code_hash, derived_at, "
            " duration_s, pruned, counts) VALUES (?,?,?,?,?,?,?,?,?)",
            (int(nxt), self._partition_id, pass_name, version, code_hash,
             at, duration_s, len(doomed), json.dumps(counts, sort_keys=True)),
        )
        return {"id": int(nxt), "pruned": len(doomed), "counts": counts}

    def derive_status(self) -> dict:
        """Is this partition's derived graph the product of the running code?

        Returns `{passes, oldest_version, running_version, stale, reason}`.

        The condition this exists for (bug-039, 2026-09-16) is a store whose
        every health surface reads green while its graph was built by code that
        is ten days and several ingest changes behind: `daemon_up` true,
        `dev_tree` false, version parity clean, `install-hooks --check` clean,
        and `stale_files: 35` — which reads as routine log churn and was
        dismissed as exactly that three times in one session.

        Two rules that look arbitrary and are not:

        * **An unstamped partition WITH tracked files is stale, not unknown.**
          That is precisely the state the incident hid in. Reporting it as
          "no information" would preserve the blind spot the table exists to
          remove.
        * **The comparison is exact inequality, never ordering.** A stamp
          NEWER than the running binary is a rolled-back deploy serving a graph
          the running code did not build, which is just as much a mismatch.
        """
        from refmatrix import __version__ as _running

        con = self._connect()
        rows = [
            {"pass_name": r[0], "version": r[1], "at": float(r[2]),
             "code_hash": r[3]}
            for r in con.execute(
                "SELECT pass_name, version, derived_at, code_hash "
                "FROM derive_stamps WHERE partition_id=? ORDER BY pass_name",
                (self._partition_id,),
            ).fetchall()
        ]
        # Task 26.6 R-C: a verdict-excluded pass (the memory compile) never
        # enters `passes` or any verdict field below; it is reported under its
        # own key, so its line can be printed without moving the partition's.
        side = [r for r in rows if r["pass_name"] in _DERIVE_VERDICT_EXCLUDED]
        rows = [r for r in rows if r["pass_name"] not in _DERIVE_VERDICT_EXCLUDED]
        code_hash = derive_code_hash()
        # COVERAGE (task 15.4). `passes` answers "what stamped"; on its own it
        # cannot say what did not, so one row out of five read as a verdict on
        # the graph. The expected set is per partition KIND and declared in
        # `_DERIVE_EXPECTED_PASSES`, never spelled out in a renderer.
        kind = partition_kind(self._partition_name, root=self.root)
        expected = derive_expected_passes(self._partition_name, root=self.root)
        out = {"passes": rows, "running_version": _running,
               "oldest_version": None, "stale": False, "reason": None,
               "partition_kind": kind, "expected_passes": list(expected),
               # Expected and unstamped. NOT folded into `stale` or
               # `behind_code`: on the release that ships stamping for these
               # passes, every store in the fleet is missing four of five, and
               # a gate that fired on that would alert all eight rows once and
               # be switched off (ch-bsd plan-12 #b-3). Missing is its own
               # state, reported and not hot.
               "missing_passes": [],
               # `stale` answers the human's question (which VERSION built
               # this). `behind_code` answers the alert's: did the deriving
               # code actually move since? They differ on every release that
               # does not touch ingest, which is most of them.
               "code_hash": code_hash, "behind_code": False,
               # A stamp written under an older identity scheme: not behind,
               # not verified either. Separate from `never_stamped`, which is
               # "no stamp at all".
               "code_unknown": False,
               # Two different states, and an alert gate has to tell them
               # apart: on the release that introduces stamping EVERY store in
               # the fleet is unstamped, and a gate that fired on that would
               # alert every row once and be turned off (ch-bsd plan-12 #b-3).
               "never_stamped": False}
        out["memory_compile"] = self._memory_compile_status(side)
        if not rows:
            tracked = con.execute(
                "SELECT count(*) FROM tracked_files WHERE partition_id=?",
                (self._partition_id,),
            ).fetchone()[0]
            if tracked:
                out["stale"] = True
                out["never_stamped"] = True
                # Every expected pass is missing, by name. A partition with
                # NOTHING in it (no stamp, no tracked file) lists none: there
                # is nothing to derive, and five "missing" lines on every
                # fresh store is how a coverage report gets ignored.
                out["missing_passes"] = list(expected)
                # Not `behind_code`: nothing is known about when it was
                # derived, and guessing would make every pre-0.72 store alert.
                out["reason"] = (
                    f"{int(tracked)} tracked file(s) and the graph was never "
                    f"stamped — derived before {_running} recorded it; "
                    f"re-derive to know")
            return out
        stamped_names = {r["pass_name"] for r in rows}
        out["missing_passes"] = [p for p in expected if p not in stamped_names]
        mismatched = [r for r in rows if r["version"] != _running]
        # NOT a lexicographic min: this project has shipped 0.9.0 and 0.71.0,
        # and `min("0.9.0", "0.71.0")` is "0.71.0" — which printed
        # `derive: 0.71.0 (running 0.71.0) — stale`, a line contradicting
        # itself (ch-bsd plan-12 #s-1). Sort on the parsed tuple, falling back
        # to the string for a non-numeric component.
        out["oldest_version"] = min(
            (r["version"] for r in rows), key=version_key)
        # PER PASS (task 15.1): each row is compared against the hash of ITS
        # OWN modules, so a verdict names a pass and an edit to a module the
        # pass does not derive through implicates nothing. The aggregate stays
        # `any()` so the hub alert's meaning is unchanged.
        #
        # A stamp with NO hash predates this column: it was written before the
        # store recorded what derived it, which is exactly the blind spot, so
        # it counts as behind rather than as "no information".
        behind = []
        unknown_scheme = []
        tag = _DERIVE_HASH_SCHEME + ":"
        for r in rows:
            mods = derive_pass_modules(r["pass_name"])
            expected = derive_code_hash(r["pass_name"])
            stamped = r.get("code_hash")
            r["modules"] = list(mods)
            r["expected_code_hash"] = expected
            # A stamp from an older identity scheme (or none at all) cannot be
            # compared: it covers a different module set. Unknown is its own
            # state — reporting it as behind would alert every pre-15.1 store
            # once and get the alert switched off (ch-bsd plan-12 #b-3), and
            # reporting it as clean would claim freshness nobody measured.
            # Three states, not two, and the middle one is new:
            #   tagged      -> comparable; behind iff it differs
            #   untagged    -> an older identity SCHEME (a union over three
            #                  modules). Not comparable to a per-pass hash, so
            #                  UNKNOWN; alerting on it would fire once for
            #                  every pre-15.1 store in the fleet and get the
            #                  alert switched off (ch-bsd plan-12 #b-3).
            #   NULL/absent -> no identity at all. BEHIND, and that contract
            #                  predates this task: it is the blind spot bug-039
            #                  exists for, and `test_a_stamp_with_no_hash_at_
            #                  all_counts_as_behind` has pinned it since.
            if (stamped or "").startswith(tag):
                r["code_scheme"] = "p1"
            elif stamped:
                r["code_scheme"] = "legacy-union"
            else:
                r["code_scheme"] = None
            r["code_unknown"] = r["code_scheme"] == "legacy-union"
            r["behind_code"] = bool(
                expected and not r["code_unknown"] and stamped != expected)
            if r["behind_code"]:
                behind.append(r)
            elif r["code_unknown"]:
                unknown_scheme.append(r)
        out["behind_code"] = bool(behind)
        out["code_unknown"] = bool(unknown_scheme)
        if mismatched:
            names = ", ".join(f"{r['pass_name']}@{r['version']}" for r in mismatched)
            out["stale"] = True
            out["reason"] = (f"derived by {names}, running {_running}")
        if behind:
            names = ", ".join(sorted(r["pass_name"] for r in behind))
            note = (f"{names} derived before the current ingest code")
            out["reason"] = f"{out['reason']}; {note}" if out["reason"] else note
            out["stale"] = True
        if unknown_scheme:
            names = ", ".join(sorted(r["pass_name"] for r in unknown_scheme))
            note = (f"{names} stamped under an older identity scheme — "
                    f"whether the deriving code moved is UNKNOWN; re-derive "
                    f"to know")
            out["reason"] = f"{out['reason']}; {note}" if out["reason"] else note
        return out

    def _memory_compile_status(self, side_rows: list) -> dict:
        """The memory compile's own freshness, outside the partition verdict.

        Task 26.6 R-C (S6), 2026-11-09. `behind_code` means "consolidate.py
        changed since this compile ran" — its per-pass hash, never the release
        version, which moves on every bump. `needs_compile` also fires when the
        partition holds compiled subjects and NO stamp: the 2026-07-31 subjects
        were compiled before any stamp existed, and a silent "no stamp, no
        line" is how their junk labels went unnoticed for three months.

        PER SCOPE (26.6 r1 remedy #rm-stamp-per-scope, ch-bsd r1 #s-1,
        2026-11-10): `scopes` holds one record per compile scope, keyed by
        `compiled_scope`, each judged against ITS OWN pass
        (`MEMORY_COMPILE_SCOPE_PASSES`) and counting only its own subjects. A
        single shared record let a pattern apply clear the memory scope's
        warning. The top-level fields are the `memory` scope's record, kept so
        the callers that read them before scopes existed still read the scope
        they meant; a renderer that must see every scope reads `scopes`."""
        from refmatrix.consolidate import subject_scope

        con = self._connect()
        compiled: dict = {sc: 0 for sc in MEMORY_COMPILE_SCOPE_PASSES}
        # Scopes this code does not know, counted by name (bug-197).
        unknown: dict = {}
        for r in con.execute(
            "SELECT mc.metadata FROM entities e "
            "JOIN memory_content mc ON mc.entity_id = e.id "
            "WHERE e.partition_id=? AND e.kind='memory' AND mc.mtype='subject'",
            (self._partition_id,),
        ).fetchall():
            meta = json.loads(r[0]) if r[0] else {}
            sc = subject_scope(meta) if isinstance(meta, dict) else None
            if sc is None:
                continue
            if sc not in compiled:
                # A scope this code does not know cannot be judged against a
                # pass; reporting it as "fine" would be the silent state this
                # record exists to remove. But fail-closed belongs on THAT
                # scope's record, not on this function: it runs inside
                # `derive_status`, and a raise here took the whole partition
                # verdict with it — ping health set `derive_error`, `rmx
                # daemon status` printed `derive: unknown`, and `rmx derive
                # status` failed (bug-197, ch-bsd 26.6 r2 #m-1-r2,
                # 2026-11-10). Reachable after a rollback from a release that
                # writes a new scope, or by a hand-edited row.
                unknown[sc] = unknown.get(sc, 0) + 1
                continue
            compiled[sc] += 1
        stamps = {r["pass_name"]: r for r in side_rows}
        scopes: dict = {}
        for sc, pass_name in MEMORY_COMPILE_SCOPE_PASSES.items():
            expected = derive_code_hash(pass_name)
            stamp = stamps.get(pass_name)
            stamped_hash = (stamp or {}).get("code_hash")
            behind = bool(stamp is not None and stamped_hash != expected)
            scopes[sc] = {
                "pass": pass_name,
                "stamped": stamp is not None,
                "version": (stamp or {}).get("version"),
                "at": (stamp or {}).get("at"),
                "code_hash": stamped_hash,
                "expected_code_hash": expected,
                "modules": list(derive_pass_modules(pass_name)),
                "compiled_subjects": compiled[sc],
                "behind_code": behind,
                "needs_compile": behind or (stamp is None and compiled[sc] > 0),
            }
        for sc, n in sorted(unknown.items()):
            # Never judged, so never current: `needs_compile` is True and the
            # renderer prints `scope <name>: unknown to this rmx`. The known
            # scopes' records and the top-level (memory-scope) fields above
            # are untouched by it.
            scopes[sc] = {"unknown": True, "needs_compile": True,
                          "compiled_subjects": n}
        return {**scopes["memory"], "scopes": scopes}

    def clear_tracked_stamps(self, *, like: str | None = None) -> dict:
        """Delete tracked_files rows in the active partition WITHOUT purging
        the entities anchored at those paths — the non-destructive half of
        `untrack_by_path`.

        Every ingest pass gates on these stamps, so after a change to what a
        pass EXTRACTS (not to the files themselves) a re-ingest is a no-op:
        the stamp records that a file was read, never which extractor read it.
        Clearing forces the next ingest to re-derive every file while entity
        ids, curation flags, and linkages survive.

        Also removes the synthetic bulk-gate keys (`pysem:`, `pssem:`,
        `sqlsem:`, and the metadata/graphify no-op gates), which are the
        stamps that gate the semantic passes specifically.

        `like` is a SQL LIKE glob over the stored path, so one tree can be
        cleared inside a shared store; omit it to clear the whole partition.
        Run `vacuum` FIRST if paths may have disappeared from disk: vacuum
        derives its missing-file worklist from these same rows, so clearing
        them first would orphan the entities of deleted files."""
        con = self._connect()
        if like:
            n = con.execute(
                "SELECT count(*) FROM tracked_files "
                "WHERE partition_id=? AND path LIKE ?",
                (self._partition_id, like),
            ).fetchone()[0]
            con.execute(
                "DELETE FROM tracked_files WHERE partition_id=? AND path LIKE ?",
                (self._partition_id, like),
            )
        else:
            n = con.execute(
                "SELECT count(*) FROM tracked_files WHERE partition_id=?",
                (self._partition_id,),
            ).fetchone()[0]
            con.execute(
                "DELETE FROM tracked_files WHERE partition_id=?",
                (self._partition_id,),
            )
        gmd, gmd_skipped = self._clear_gmd_content_hashes(con)
        self._maybe_commit(con)
        return {"stamps_cleared": int(n), "gmd_hashes_cleared": gmd,
                "gmd_hashes_skipped": gmd_skipped,
                "partition": self._partition_name}

    def clear_memory_gmd_hashes(self, names: "list[str]") -> dict:
        """Clear the GMD content hash of the NAMED memory rows of the active partition, so the
        next bridge re-ingests exactly those files (task 26.5 AC-4 step 7, AC-5, Q315 = a).

        WHY a scoped clear: a row bug-213 stored with the wrong type keeps it, since its file's
        hash is unchanged and the bridge skips it; a file a flat rollback moved back keeps its
        folder `source_path` for the same reason (the hash-only gate of an unmarked dir). The
        partition-wide clear (`rmx reingest --force`) would re-derive every file. Returns
        `{"cleared", "skipped", "missing"}`: `missing` names the names with no memory row."""
        con = self._connect()
        want = sorted({str(n) for n in names or ()})
        ids: list[int] = []
        found: set = set()
        if want:
            marks = ",".join("?" for _ in want)
            for eid, name in con.execute(
                    f"SELECT id, name FROM entities WHERE partition_id=? AND kind='memory' "
                    f"AND name IN ({marks})", (self._partition_id, *want)).fetchall():
                ids.append(int(eid))
                found.add(str(name))
        cleared, skipped = (self._clear_gmd_content_hashes(con, ids=ids) if ids else (0, 0))
        self._maybe_commit(con)
        return {"cleared": cleared, "skipped": skipped,
                "missing": [n for n in want if n not in found],
                "partition": self._partition_name}

    def _clear_gmd_content_hashes(self, con, *, ids: "list[int] | None" = None
                                  ) -> tuple[int, int]:
        """Strip `gmd_content_hash` / `gmd_pass2_done` from doc+memory meta in
        the active partition.

        The GMD passes do NOT gate on tracked_files — they gate on a content
        hash stamped into the entity's own meta, so clearing the mtime stamps
        alone leaves every already-ingested markdown file skipped at
        `pass1-skip` / `pass2-skip` and the body terms never get re-derived.
        Two independent stamps, the same defect: both key on the identity of
        the INPUT while it is the transform that changed.

        Returns `(cleared, skipped)`. `skipped` counts stamped rows whose meta
        does not parse as a JSON object (bug-178 r2 #b1, 2026-11-09): those
        rows keep their hash, so the next ingest skips them again — an
        uncounted `continue` on a memory path hid that. The LIKE prefilter
        selects only rows whose text names the stamp, so an unstamped row is
        never counted.

        `ids` (task 26.5, Q315): the named-rows form, memory rows with those ids only; the
        same `(cleared, skipped)` return. None is the partition-wide clear."""
        if ids is None:
            rows = con.execute(
                "SELECT id, meta FROM entities "
                "WHERE partition_id=? AND kind IN ('doc','memory') "
                "AND meta IS NOT NULL AND meta LIKE '%gmd_content_hash%'",
                (self._partition_id,),
            ).fetchall()
        else:
            want = sorted({int(i) for i in ids})
            if not want:
                return 0, 0
            marks = ",".join("?" for _ in want)
            rows = con.execute(
                f"SELECT id, meta FROM entities "
                f"WHERE partition_id=? AND kind='memory' AND id IN ({marks}) "
                f"AND meta IS NOT NULL AND meta LIKE '%gmd_content_hash%'",
                (self._partition_id, *want),
            ).fetchall()
        payload: list[tuple[str, int]] = []
        skipped = 0
        for eid, raw in rows:
            try:
                meta = json.loads(raw) if raw else None
            except (TypeError, ValueError):
                skipped += 1
                continue
            if not isinstance(meta, dict):
                skipped += 1
                continue
            meta.pop("gmd_content_hash", None)
            meta.pop("gmd_pass2_done", None)
            payload.append((json.dumps(meta), int(eid)))
        # One set-based UPDATE (bug-178): clear_tracked_stamps runs this over
        # every GMD doc+memory row; per-row DuckDB executemany held the writer
        # for N statements. The old 900-row chunks only sized executemany
        # batches (no parameter limit applies to it) — no chunking is needed.
        bulk_write(
            con,
            "UPDATE entities SET meta = v.meta FROM {view} v WHERE entities.id = v.id",
            ["meta", "id"],
            payload,
            types={"meta": "string", "id": "int64"},
            view="_rmx_bulk_gmd_meta",
        )
        return len(payload), skipped

    # ---- coref sidecar + pair index ---------------------------------------

    def save_coref(self, entity_id: int, resolutions) -> int:
        """Persist an entity's pronoun resolutions (coref.Resolution list),
        replacing any prior set. Offsets index the exact content string the
        resolver saw -- for memories, `memory_content.content` -- so the
        embed-time `coref.apply` never drifts."""
        con = self._connect()
        con.execute(
            "DELETE FROM coref_resolutions WHERE partition_id=? AND entity_id=?",
            (self._partition_id, entity_id))
        rows = [(self._partition_id, entity_id, r.offset, r.pronoun,
                 r.antecedent, r.confidence) for r in resolutions]
        # One set-based INSERT (bug-178). A duplicate `pos` still raises (PK);
        # on DuckDB the statement is atomic, so it leaves none of the new set
        # behind where per-row executemany left the rows before the duplicate
        # (user decision 2026-11-09: all-or-nothing accepted).
        cols = ["partition_id", "entity_id", "pos", "pronoun", "antecedent", "confidence"]
        bulk_write(
            con,
            f"INSERT INTO coref_resolutions ({', '.join(cols)}) "
            f"SELECT {', '.join(cols)} FROM {{view}}",
            cols,
            rows,
            types={"partition_id": "int64", "entity_id": "int64", "pos": "int64",
                   "pronoun": "string", "antecedent": "string", "confidence": "float64"},
            view="_rmx_bulk_coref",
        )
        self._maybe_commit(con)
        return len(rows)

    def load_coref(self, entity_id: int):
        """The entity's stored resolutions, offset-ordered."""
        from refmatrix.coref import Resolution
        return [
            Resolution(offset=int(r[0]), pronoun=r[1], antecedent=r[2],
                       confidence=float(r[3]))
            for r in self._connect().execute(
                "SELECT pos, pronoun, antecedent, confidence "
                "FROM coref_resolutions WHERE partition_id=? AND entity_id=? "
                "ORDER BY pos", (self._partition_id, entity_id))
        ]

    def compile_pairs(self, *, min_df: int = 3) -> dict:
        """Build the central df-filtered pair inventory with doc postings.

        Mines skip-pairs (`ingest.text_phrases` -- the SAME identity the
        phrase layer measured) over every memory body and every on-disk doc
        in the active partition, keeps pairs whose document frequency reaches
        `min_df`, and stores each survivor with a roaring bitmap of the
        entity ids that contain it. This is the tabulation that established
        df>=3 as the hapax floor, persisted: cross-doc coref reads it to find
        which documents share a rare pair, and any future phrase experiment
        starts from the filtered inventory instead of the 82%-hapax raw one.

        Replaces the partition's previous compilation wholesale -- postings
        go stale as the corpus moves, so a partial refresh would lie."""
        import time as _time
        from collections import Counter as _Counter
        from pathlib import Path as _Path
        from refmatrix.ingest import text_phrases
        con = self._connect()
        docs_of: "dict[str, BitMap]" = {}
        scanned = 0
        for eid, content in con.execute(
            "SELECT mc.entity_id, mc.content FROM memory_content mc "
            "JOIN entities e ON e.id = mc.entity_id "
            "WHERE e.partition_id=? AND mc.content IS NOT NULL",
            (self._partition_id,),
        ).fetchall():
            scanned += 1
            for key in text_phrases(content or "", stop=frozenset()):
                docs_of.setdefault(key, BitMap()).add(int(eid))
        for eid, path in con.execute(
            "SELECT id, path FROM entities WHERE partition_id=? "
            "AND kind='doc' AND path IS NOT NULL", (self._partition_id,),
        ).fetchall():
            fp = _Path(str(path))
            try:
                body = fp.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            scanned += 1
            for key in text_phrases(body, stop=frozenset()):
                docs_of.setdefault(key, BitMap()).add(int(eid))
        survivors = {k: b for k, b in docs_of.items() if len(b) >= min_df}
        now = _time.time()
        con.execute("DELETE FROM pair_index WHERE partition_id=?",
                    (self._partition_id,))
        rows = [(self._partition_id, k, len(b), b.serialize(), now)
                for k, b in survivors.items()]
        # One set-based INSERT (bug-178): the partition's whole inventory in
        # one statement instead of one DuckDB statement per pair under the
        # writer lock. The old 500-row chunks only sized executemany batches.
        cols = ["partition_id", "pair_key", "df", "docs", "compiled_at"]
        bulk_write(
            con,
            f"INSERT INTO pair_index ({', '.join(cols)}) "
            f"SELECT {', '.join(cols)} FROM {{view}}",
            cols,
            rows,
            types={"partition_id": "int64", "pair_key": "string", "df": "int64",
                   "docs": "binary", "compiled_at": "float64"},
            view="_rmx_bulk_pairs",
        )
        self._maybe_commit(con)
        hapax = sum(1 for b in docs_of.values() if len(b) == 1)
        return {"scanned_docs": scanned, "pairs_total": len(docs_of),
                "hapax": hapax, "kept": len(survivors), "min_df": min_df}

    def link_cross_doc_coref(self, *, min_shared: int = 2,
                             max_sentences: int = 3) -> dict:
        """Resolve doc-INITIAL unresolved pronouns across documents -- the
        only coref variant that can grow a candidate set, since it injects
        vocabulary the referring document does not contain.

        For each memory with doc-initial unresolved pronouns: candidate
        antecedent documents are the `pair_index` neighbors (documents
        sharing at least `min_shared` df-filtered pairs, scored sum(1/df) so
        rare shared pairs dominate); the best neighbor's dominant person
        referent (`coref.doc_antecedent`) becomes the antecedent. Emits the
        resolutions into the sidecar (merged, embed-time substitution picks
        them up on the next embed), `coref` linkage bits (the postings
        `content_rank` reads under RMX_BOOST_COREF), and a `refers-to` edge
        doc -> neighbor. Requires `compile_pairs` to have run; returns the
        counts either way. Re-running replaces each doc's cross-doc
        resolutions rather than accreting (offsets identify them)."""
        import time as _time
        from refmatrix import coref as _coref
        from refmatrix.ingest import text_phrases
        con = self._connect()
        pair_rows = con.execute(
            "SELECT pair_key, df, docs FROM pair_index WHERE partition_id=?",
            (self._partition_id,)).fetchall()
        if not pair_rows:
            return {"docs_scanned": 0, "linked": 0, "resolutions": 0,
                    "note": "pair_index empty — run `rmx pairs compile` first"}
        inv = {r[0]: (int(r[1]), BitMap.deserialize(r[2])) for r in pair_rows}
        mems = con.execute(
            "SELECT mc.entity_id, mc.content FROM memory_content mc "
            "JOIN entities e ON e.id = mc.entity_id "
            "WHERE e.partition_id=? AND mc.content IS NOT NULL",
            (self._partition_id,)).fetchall()
        content_of = {int(eid): c or "" for eid, c in mems}
        self.add_linkage_type("coref", description="pronoun-deref antecedent")
        self.add_linkage_type(
            "refers-to", description="cross-doc coref continuity")
        scanned = linked = new_res = 0
        for eid, content in content_of.items():
            scanned += 1
            pending = _coref.initial_unresolved(content,
                                                sentences=max_sentences)
            if not pending:
                continue
            neigh: dict[int, float] = {}
            shared: dict[int, int] = {}
            for key in text_phrases(content, stop=frozenset()):
                hit = inv.get(key)
                if hit is None:
                    continue
                df, docs = hit
                for other in docs:
                    other = int(other)
                    if other == eid:
                        continue
                    neigh[other] = neigh.get(other, 0.0) + 1.0 / df
                    shared[other] = shared.get(other, 0) + 1
            cands = [(sc, o) for o, sc in neigh.items()
                     if shared[o] >= min_shared and o in content_of]
            if not cands:
                continue
            _score, best = max(cands)
            existing = self.load_coref(best)
            ante = _coref.doc_antecedent(existing, content_of[best])
            if not ante:
                continue
            # Merge: replace prior CROSS-doc rows at these offsets, keep the
            # in-doc ones. Confidence is deliberately low -- these are
            # continuity guesses, and min_confidence filters exist downstream.
            mine = [r for r in self.load_coref(eid)
                    if r.offset not in {off for off, _p in pending}]
            adds = [_coref.Resolution(offset=off, pronoun=pron,
                                      antecedent=ante, confidence=0.2)
                    for off, pron in pending]
            self.save_coref(eid, mine + adds)
            cid = self.add_concept(ante.lower(),
                                   f"coref antecedent '{ante}'")
            self.link("coref", cid, eid, weight=float(len(adds)))
            self.link("refers-to", eid, best)
            # Ratchet updated_at so `embed` re-queues this row: the coref
            # substitution changes what `embedder._extract_memory` produces,
            # but `pending_embeddings` gates on updated_at, so without this
            # the dense side silently keeps the pre-resolution vector (the
            # re-embed-on-edit gate, 0.25.11, on a different write path).
            con.execute("UPDATE entities SET updated_at=? WHERE id=?",
                        (_time.time(), eid))
            linked += 1
            new_res += len(adds)
        return {"docs_scanned": scanned, "linked": linked,
                "resolutions": new_res, "min_shared": min_shared}

    def pair_docs(self, pair_key: str) -> "list[int]":
        """Entity ids of the documents containing `pair_key` (df-filtered
        inventory only -- a miss means below threshold or never compiled)."""
        row = self._connect().execute(
            "SELECT docs FROM pair_index WHERE partition_id=? AND pair_key=?",
            (self._partition_id, pair_key)).fetchone()
        return sorted(BitMap.deserialize(row[0])) if row else []

    def stale_files(self) -> list[dict]:
        """Return tracked files where on-disk mtime is newer than last_synced.
        These are files the index doesn't yet reflect."""
        out: list[dict] = []
        from os import stat as _stat
        for path, mtime, last_synced in self._connect().execute(
            "SELECT path, mtime, last_synced FROM tracked_files WHERE partition_id=?",
            (self._partition_id,),
        ):
            # tracked_files also stores synthetic mtime-gate keys for the bulk
            # passes (`pysem:/abs`, `pssem:/abs`, …) — not real files, so they'd
            # always read as "missing". Real entries are absolute paths.
            if not path.startswith("/"):
                continue
            try:
                cur = _stat(path).st_mtime
            except OSError:
                out.append({"path": path, "status": "missing",
                            "mtime": mtime, "last_synced": last_synced})
                continue
            if cur > last_synced + 0.001:
                out.append({"path": path, "status": "stale",
                            "mtime": cur, "last_synced": last_synced})
        return out

    # ---- vacuum -----------------------------------------------------------

    def untrack_by_path(
        self, *, like: str | None = None, paths: "list[str] | None" = None,
        dry_run: bool = False,
    ) -> dict:
        """Untrack tracked_files whose path matches, purging their entities.

        The lever `vacuum` cannot pull: vacuum only drops paths that are GONE
        from disk, so a subtree that was ingested by mistake and still exists
        (an IDE bundle picked up by a wide crawl, a vendored dependency tree)
        stays tracked forever and re-reports `stale` on every upstream touch.

        `like` is a SQL LIKE glob over the absolute path; `paths` is an exact
        list. At least one is required — an unfiltered untrack would empty the
        partition. `dry_run` reports what would go without touching anything.

        Batched via `_bulk_purge_ids` (one Lance drop per kind, chunked SQL)
        rather than a `purge_path` loop, which spikes RSS and gets a supervised
        daemon jetsam-killed partway through a large subtree. Emits the same
        per-path `untrack` replay event `purge_path` does."""
        if not like and not paths:
            raise ValueError(
                "untrack_by_path requires `like` or `paths` — refusing to "
                "untrack an entire partition"
            )
        con = self._connect()
        matched: list[str] = []
        if like:
            matched += [
                r[0] for r in con.execute(
                    "SELECT path FROM tracked_files "
                    "WHERE partition_id=? AND path LIKE ?",
                    (self._partition_id, like),
                ).fetchall()
            ]
        if paths:
            seen = set(matched)
            for i in range(0, len(paths), 900):
                ck = paths[i:i + 900]
                ph = ",".join("?" * len(ck))
                matched += [
                    r[0] for r in con.execute(
                        f"SELECT path FROM tracked_files "
                        f"WHERE partition_id=? AND path IN ({ph})",
                        [self._partition_id, *ck],
                    ).fetchall()
                    if r[0] not in seen
                ]
        if not matched:
            return {"paths": [], "files_untracked": 0, "entities_purged": 0,
                    "dry_run": dry_run}
        info = self._entities_for_paths(matched)
        if dry_run:
            return {"paths": matched, "files_untracked": len(matched),
                    "entities_purged": len(info), "dry_run": True}
        failed0 = getattr(self, "vector_delete_failures", 0)
        self._purge_paths(matched, info)
        return {"paths": matched, "files_untracked": len(matched),
                "entities_purged": len(info), "dry_run": False,
                "vector_delete_failed":
                    getattr(self, "vector_delete_failures", 0) - failed0}

    def _entities_for_paths(
        self, paths: "list[str]"
    ) -> "list[tuple[int, str, str]]":
        """`(id, kind, name)` for every entity anchored at any of `paths`."""
        con = self._connect()
        info: list[tuple[int, str, str]] = []
        for i in range(0, len(paths), 900):
            ck = paths[i:i + 900]
            ph = ",".join("?" * len(ck))
            info += [
                (int(r[0]), r[1], r[2]) for r in con.execute(
                    f"SELECT id, kind, name FROM entities "
                    f"WHERE partition_id=? AND path IN ({ph})",
                    [self._partition_id, *ck],
                ).fetchall()
            ]
        return info

    def _purge_paths(
        self, paths: "list[str]", info: "list[tuple[int, str, str]]"
    ) -> None:
        """Bulk-purge `info`, sweep the tracked_files rows for `paths`, and emit
        one `untrack` replay event per path. Shared by `vacuum` (dead paths) and
        `untrack_by_path` (live paths we no longer want tracked)."""
        con = self._connect()
        self._bulk_purge_ids(info)
        # _bulk_purge_ids only clears rows reachable via an entity-path join, so
        # path-only tracked_files rows need their own sweep.
        for i in range(0, len(paths), 900):
            ck = paths[i:i + 900]
            ph = ",".join("?" * len(ck))
            con.execute(
                f"DELETE FROM tracked_files WHERE partition_id=? "
                f"AND path IN ({ph})", [self._partition_id, *ck])
        con.commit()
        if _log_enabled() and not self._replay_mode:
            for p in paths:
                self._log_event("untrack", path=p)

    def vacuum(self) -> dict:
        """Drop concepts that have zero linkages (empty bitmaps everywhere) and
        any tracked_files that point at paths no longer on disk. Returns a
        summary dict."""
        from os.path import exists as _exists
        con = self._connect()
        failed0 = getattr(self, "vector_delete_failures", 0)

        # 1. concepts whose every bitmap is empty == no rows in entity_links.
        # Skip protected concepts — those are user-asserted and survive vacuum
        # even when they have no links (e.g. a freshly-added bare concept).
        # Scoped to the active partition so vacuum can't drop concepts that
        # belong to a different agent's partition.
        empty_concepts = con.execute(
            """
            SELECT e.id, e.name FROM entities e
            LEFT JOIN entity_links el ON el.concept_id = e.id
            WHERE e.partition_id = ?
              AND e.kind = 'concept'
              AND el.entity_id IS NULL
              AND e.protected = 0
            """,
            (self._partition_id,),
        ).fetchall()
        # Batched purge — a per-concept purge_entity loop timed out the daemon
        # RPC on big partitions (thousands of orphaned session/term concepts).
        self._bulk_purge_ids(
            [(int(r[0]), "concept", r[1]) for r in empty_concepts])

        # 2. tracked_files for paths that no longer exist. Batch the purge: a
        #    per-path `purge_path` loop over a big relocated tree (hundreds of
        #    dead paths, e.g. a store whose project root moved) issues a Lance
        #    drop PER entity, spikes RSS, and gets the supervised daemon
        #    jetsam-killed mid-vacuum — leaving the stale count only partly
        #    drained. Gather every entity across the dead paths and bulk-purge
        #    (one Lance drop per kind, chunked SQL), then sweep any path-only
        #    tracked_files rows that produced no entities.
        gone = [
            r[0] for r in con.execute(
                "SELECT path FROM tracked_files WHERE partition_id=?",
                (self._partition_id,),
            )
            if not _exists(r[0])
        ]
        if gone:
            self._purge_paths(gone, self._entities_for_paths(gone))

        # 3. orphaned linkage_evidence rows (after purges, FKs handle this with
        # ON DELETE CASCADE — but make sure)
        con.execute(
            "DELETE FROM linkage_evidence WHERE entity_id NOT IN (SELECT id FROM entities)"
        )
        con.commit()

        return {
            "concepts_dropped": len(empty_concepts),
            "files_purged": len(gone),
            "vector_delete_failed":
                getattr(self, "vector_delete_failures", 0) - failed0,
        }

    # ---- noise pruning ----------------------------------------------------

    def prune_noise(
        self,
        *,
        namespaces: tuple[str, ...] = ("keyword",),
        min_df: int = 2,
        max_df_ratio: float = 0.25,
        drop: bool = False,
    ) -> dict:
        """Mark (or, with drop=True, delete) noise concepts in the given namespaces.

        DF = number of distinct entities the concept is linked to (across all
        linkages). Concepts with DF < min_df are too rare to matter; concepts
        with DF / total_entities > max_df_ratio are too generic.

        Default behavior is non-destructive: sets `noise=1` on offending
        concepts and clears it on concepts that no longer offend. Queries hide
        noise=1 concepts by default, but `--full` can resurrect them so the
        full graph remains available to find/grep-style use. Pass drop=True
        to actually purge marked concepts.

        Protected concepts are skipped entirely (they're never marked, never
        dropped).
        """
        con = self._connect()
        total = con.execute(
            "SELECT COUNT(*) FROM entities "
            "WHERE partition_id=? AND kind != 'concept'",
            (self._partition_id,),
        ).fetchone()[0]
        if total == 0:
            return {"marked": 0, "unmarked": 0, "kept": 0, "total_seen": 0,
                    "dropped": 0}

        max_df = max(min_df, int(total * max_df_ratio))
        seen = marked = unmarked = dropped = 0
        # Dropped concepts' vectors go in ONE Lance delete after the scan,
        # not one per concept (bug-085: each delete is a full Lance commit).
        dropped_ids: list[int] = []
        # Buffer noise transitions so log writes happen after commit.
        noise_changes: list[tuple[str, int]] = []  # (concept_name, new_value)
        for ns in namespaces:
            prefix = f"{ns}/"
            for cid, c_name, prev_noise in con.execute(
                "SELECT id, name, noise FROM entities "
                "WHERE partition_id=? AND kind='concept' AND protected=0 "
                "AND name LIKE ? || '%'",
                (self._partition_id, prefix),
            ).fetchall():
                seen += 1
                df = con.execute(
                    "SELECT COUNT(DISTINCT entity_id) FROM entity_links WHERE concept_id = ?",
                    (cid,),
                ).fetchone()[0]
                is_noise = df < min_df or df > max_df
                if is_noise:
                    if drop:
                        self.purge_entity(cid, _skip_lance=True)
                        dropped_ids.append(int(cid))
                        dropped += 1
                        continue
                    if not prev_noise:
                        con.execute(
                            "UPDATE entities SET noise=1 WHERE id=?", (cid,)
                        )
                        noise_changes.append((c_name, 1))
                    marked += 1
                else:
                    if prev_noise:
                        con.execute(
                            "UPDATE entities SET noise=0 WHERE id=?", (cid,)
                        )
                        noise_changes.append((c_name, 0))
                        unmarked += 1
        con.commit()
        failed0 = getattr(self, "vector_delete_failures", 0)
        self._drop_lance_for_purge_batch({"concept": dropped_ids})
        vector_delete_failed = getattr(self, "vector_delete_failures", 0) - failed0
        for c_name, value in noise_changes:
            self._log_event("noise", kind="concept", name=c_name, value=value)
        return {
            "marked": marked,
            "unmarked": unmarked,
            "dropped": dropped,
            "vector_delete_failed": vector_delete_failed,
            "kept": seen - marked - dropped,
            "total_seen": seen,
            "min_df": min_df,
            "max_df": max_df,
            "total_entities": total,
        }

    def is_noise(self, concept_id: int) -> bool:
        """Cheap lookup so the query engine can short-circuit noise rows."""
        row = self._connect().execute(
            "SELECT noise FROM entities WHERE id=?", (concept_id,)
        ).fetchone()
        return bool(row[0]) if row else False

    def noise_concept_ids(self) -> set[int]:
        """All concept ids currently marked as noise in the active partition.
        Used by the query engine to skip noise rows; scoping to the partition
        means partition A's noise list never shadows partition B's concepts."""
        return {
            r[0] for r in self._connect().execute(
                "SELECT id FROM entities "
                "WHERE partition_id=? AND kind='concept' AND noise=1",
                (self._partition_id,),
            )
        }

    # ---- sync log ----------------------------------------------------------

    def append_sync_log(self, line: str) -> None:
        log = self.root / "sync.log"
        try:
            with log.open("a") as f:
                f.write(line.rstrip("\n") + "\n")
        except OSError:
            pass

    def iter_concept_ids_for_linkage(self, linkage: str) -> Iterator[int]:
        """Yield distinct concept_ids that have at least one bit set in the
        given linkage. Reads from the entity_links shadow (indexed) — much
        faster than scanning the BitMap64 fragment for unique high-32 prefixes.
        """
        try:
            lid = self.get_linkage_id(linkage)
        except KeyError:
            return
        # JOIN entities so we only yield concept_ids whose concept entity lives
        # in the active partition. entity_links itself is partition-agnostic
        # (entity ids are global); the partition gate lives on entities.
        for r in self._connect().execute(
            "SELECT DISTINCT el.concept_id FROM entity_links el "
            "JOIN entities e ON e.id = el.concept_id "
            "WHERE el.linkage_id=? AND e.partition_id=?",
            (lid, self._partition_id),
        ):
            yield r[0]

    # ---- saved queries -----------------------------------------------------

    def save_query(self, name: str, body: str) -> None:
        con = self._connect()
        con.execute(
            "INSERT INTO saved_queries(partition_id, name, body, created_at) "
            "VALUES (?,?,?,?) "
            "ON CONFLICT(partition_id, name) DO UPDATE SET body=excluded.body",
            (self._partition_id, name, body, time.time()),
        )
        con.commit()

    def get_saved_query(self, name: str) -> str | None:
        row = self._connect().execute(
            "SELECT body FROM saved_queries WHERE partition_id=? AND name=?",
            (self._partition_id, name),
        ).fetchone()
        return row[0] if row else None

    def list_saved_queries(self) -> list[tuple[str, str]]:
        return [
            (r["name"], r["body"])
            for r in self._connect().execute(
                "SELECT name, body FROM saved_queries WHERE partition_id=? "
                "ORDER BY name",
                (self._partition_id,),
            )
        ]

    # ---- stats -------------------------------------------------------------

    def stats(self) -> dict:
        con = self._connect()
        out: dict = {}
        out["partition"] = self._partition_name
        out["entities"] = {
            r["kind"]: r["c"]
            for r in con.execute(
                "SELECT kind, COUNT(*) AS c FROM entities "
                "WHERE partition_id=? GROUP BY kind",
                (self._partition_id,),
            )
        }
        out["linkages"] = {}
        for lk in self.list_linkages():
            name = lk["name"]
            # Bits and concepts are counted via the active partition's entities
            # only; the bitmap fragment is already per-partition, so this also
            # matches what set-algebra queries would return.
            row = con.execute(
                "SELECT COUNT(DISTINCT el.concept_id) AS c, COUNT(*) AS b "
                "FROM entity_links el "
                "JOIN entities e ON e.id = el.entity_id "
                "WHERE el.linkage_id=? AND e.partition_id=?",
                (lk["id"], self._partition_id),
            ).fetchone()
            out["linkages"][name] = {
                "concepts": row["c"] or 0,
                "bits": row["b"] or 0,
            }
        return out

    # ---- log dump / rebuild -----------------------------------------------

    def dump_catalog_to_log(self) -> dict:
        """Snapshot the WHOLE catalog into facts.log as a fresh, replay-faithful
        event sequence. Overwrites any existing log (atomic tmp+rename).

        Faithful = a `rebuild_index_from_log()` of the result reproduces the
        catalog exactly, including:
        - every partition (each event carries `partition`; replay re-scopes),
        - memory bodies (`memory_content` events for kind=memory rows),
        - non-default linkage types (`linkage_type` events).

        This is both the bootstrap-onto-the-log primitive and the compaction
        primitive the daemon's facts.log rotation tick calls: a 2GB append log
        of churned duplicate events collapses to one minimal current-state
        snapshot."""
        con = self._connect()
        counts = {
            "entity": 0, "protect": 0, "noise": 0, "memory_content": 0,
            "link": 0, "evidence": 0, "track": 0, "linkage_type": 0,
            "pending_ref": 0, "idempotency": 0,
        }
        default_linkages = {row[0] for row in DEFAULT_LINKAGES}
        # Stream into a temp file then atomic-rename so a crash mid-dump
        # doesn't leave a half-written log.
        tmp = self.log_path.with_suffix(".log.tmp")
        with tmp.open("w", encoding="utf-8") as f:
            def emit(rec: dict) -> None:
                f.write(json.dumps(rec, sort_keys=True, ensure_ascii=False) + "\n")

            # Linkage types first (partition-independent) so link/evidence
            # replay can resolve them. Only the non-default ones — defaults are
            # recreated by init() during rebuild.
            for row in con.execute(
                "SELECT name, directed, description FROM linkage_types "
                "ORDER BY name"
            ):
                if row["name"] in default_linkages:
                    continue
                emit({
                    "ts": 0, "op": "linkage_type",
                    "name": row["name"],
                    "directed": int(row["directed"]) if row["directed"] is not None else 1,
                    "description": row["description"],
                })
                counts["linkage_type"] += 1

            # One pass per partition so every event is tagged with its
            # partition and replay lands rows in the right slot (pre-this-
            # change dumps flattened all partitions into the default one).
            partitions = [
                (r["id"], r["name"])
                for r in con.execute(
                    "SELECT id, name FROM partitions ORDER BY id"
                )
            ]
            for pid, pname in partitions:
                for row in con.execute(
                    "SELECT id, kind, name, path, tldr, meta, "
                    "       created_at, updated_at, protected, noise "
                    "FROM entities WHERE partition_id=? "
                    "ORDER BY created_at, id",
                    (pid,),
                ):
                    meta = json.loads(row["meta"]) if row["meta"] else None
                    emit({
                        "ts": row["created_at"],
                        "op": "entity", "partition": pname,
                        "kind": row["kind"], "name": row["name"],
                        "path": row["path"], "tldr": row["tldr"], "meta": meta,
                    })
                    counts["entity"] += 1
                    if row["protected"]:
                        emit({
                            "ts": row["updated_at"], "op": "protect",
                            "partition": pname,
                            "kind": row["kind"], "name": row["name"], "value": 1,
                        })
                        counts["protect"] += 1
                    if row["noise"]:
                        emit({
                            "ts": row["updated_at"], "op": "noise",
                            "partition": pname,
                            "kind": row["kind"], "name": row["name"], "value": 1,
                        })
                        counts["noise"] += 1

                # Memory bodies (sidecar) — emit AFTER the entity events so the
                # entity exists at replay time. LWW-keyed by name on replay.
                for row in con.execute(
                    "SELECT e.name AS name, mc.content, mc.mtype, mc.tags, "
                    "       mc.metadata, mc.updated_at AS ts "
                    "FROM memory_content mc "
                    "JOIN entities e ON e.id = mc.entity_id "
                    "WHERE e.partition_id=? ORDER BY mc.updated_at, e.name",
                    (pid,),
                ):
                    emit({
                        "ts": row["ts"], "op": "memory_content",
                        "partition": pname,
                        "kind": "memory", "name": row["name"],
                        "content": row["content"] or "",
                        "mtype": row["mtype"] or "observation",
                        "tags": json.loads(row["tags"]) if row["tags"] else None,
                        "metadata": json.loads(row["metadata"]) if row["metadata"] else None,
                        # The authoring time, as the docstring promises (R11.3 (a)): a
                        # compacted log must restore it on replay, not the replay's clock.
                        "updated_at": row["ts"],
                    })
                    counts["memory_content"] += 1

                # Links + evidence are scoped to the partition by requiring BOTH
                # endpoints to live in it (entity_links has no partition column).
                # entity.updated_at is the ts baseline so links sort after their
                # entities on replay even if regenerated on a different clock.
                for row in con.execute(
                    """
                    SELECT lt.name AS linkage, c.kind AS c_kind, c.name AS c_name,
                           e.kind AS e_kind, e.name AS e_name,
                           el.weight AS weight,
                           GREATEST(c.updated_at, e.updated_at) AS ts
                    FROM entity_links el
                    JOIN linkage_types lt ON lt.id = el.linkage_id
                    JOIN entities c ON c.id = el.concept_id
                    JOIN entities e ON e.id = el.entity_id
                    WHERE c.partition_id=? AND e.partition_id=?
                    ORDER BY ts, lt.name, c.name, e.name
                    """,
                    (pid, pid),
                ):
                    emit({
                        "ts": row["ts"], "partition": pname,
                        **edge_event("link", row["linkage"], row["c_kind"], row["c_name"],
                                     row["e_kind"], row["e_name"], weight=row["weight"]),
                    })
                    counts["link"] += 1

                for row in con.execute(
                    """
                    SELECT lt.name AS linkage, c.kind AS c_kind, c.name AS c_name,
                           e.kind AS e_kind, e.name AS e_name,
                           ev.file, ev.line, ev.span_end, ev.detail,
                           GREATEST(c.updated_at, e.updated_at) AS ts
                    FROM linkage_evidence ev
                    JOIN linkage_types lt ON lt.id = ev.linkage_id
                    JOIN entities c ON c.id = ev.concept_id
                    JOIN entities e ON e.id = ev.entity_id
                    WHERE c.partition_id=? AND e.partition_id=?
                    ORDER BY ts, lt.name, c.name, e.name, ev.file, ev.line
                    """,
                    (pid, pid),
                ):
                    emit({
                        "ts": row["ts"], "partition": pname,
                        **edge_event("evidence", row["linkage"], row["c_kind"],
                                     row["c_name"], row["e_kind"], row["e_name"],
                                     file=row["file"], line=row["line"],
                                     span_end=row["span_end"], detail=row["detail"]),
                    })
                    counts["evidence"] += 1

                # Pending `rel:` refs (bug-216 R13): a compaction must not drop
                # the dangling refs that bind when their target is ingested.
                for row in con.execute(
                    "SELECT s.kind AS s_kind, s.name AS s_name, pr.linkage, "
                    "       pr.target_name, pr.ref, pr.file, pr.line, pr.weight, "
                    "       pr.detail, pr.created_at AS ts "
                    "FROM pending_refs pr JOIN entities s ON s.id = pr.source_id "
                    "WHERE pr.partition_id=? "
                    "ORDER BY pr.created_at, s.name, pr.file, pr.line",
                    (pid,),
                ):
                    emit({
                        "ts": row["ts"], "op": "pending_ref", "partition": pname,
                        "s_kind": row["s_kind"], "s": row["s_name"],
                        "linkage": row["linkage"], "target_name": row["target_name"],
                        "ref": row["ref"], "file": row["file"], "line": row["line"],
                        "weight": row["weight"], "detail": row["detail"],
                    })
                    counts["pending_ref"] += 1

                for row in con.execute(
                    "SELECT path, mtime, last_synced FROM tracked_files "
                    "WHERE partition_id=? ORDER BY last_synced, path",
                    (pid,),
                ):
                    emit({
                        "ts": row["last_synced"], "op": "track",
                        "partition": pname,
                        "path": row["path"], "mtime": row["mtime"],
                    })
                    counts["track"] += 1

            # task 24.2 d10b: the idempotency keys still inside retention, so a compaction
            # never drops a key a replay could still present (a key older than 7 days is gone,
            # as the prune leaves it).
            cut = time.time() - IDEMPOTENCY_RETENTION_S
            for row in con.execute(
                "SELECT key, verb, key_ts, result_json FROM idempotency_keys "
                "WHERE key_ts >= ? ORDER BY key_ts, key", (cut,)
            ):
                emit({"ts": row["key_ts"], "op": "idempotency", "key": row["key"],
                      "verb": row["verb"], "key_ts": row["key_ts"],
                      "result_json": row["result_json"]})
                counts["idempotency"] += 1

        tmp.replace(self.log_path)
        return counts

    def apply_log_delta(
        self,
        start_offset: int,
        end_offset: int | None = None,
    ) -> dict:
        """Apply facts.log events from byte offset [start_offset..end_offset)
        to this Store in order, suppressing re-logging.

        Idempotent operations everywhere (upsert, link, INSERT OR IGNORE),
        so re-running with the same range produces the same state.

        Returns {"applied": N, "skipped_unresolved": M, "end_offset": pos}.
        `end_offset` defaults to the current end-of-log byte position so
        callers can capture a consistent snapshot range.

        Used by the daemon's two-file rotation refresh path: instead of
        copying the active slot to the inactive slot every cycle
        (O(file_size)), we apply just the new log events to the inactive
        slot (O(delta)). For typical 5-second refresh windows the delta
        is small (often zero); the file copy was wasting most of that
        budget on unchanged bytes."""
        log_path = self.log_path
        if not log_path.exists():
            return {"applied": 0, "skipped_unresolved": 0, "end_offset": 0}
        size = log_path.stat().st_size
        if end_offset is None:
            end_offset = size
        if start_offset >= end_offset:
            return {"applied": 0, "skipped_unresolved": 0,
                    "end_offset": end_offset}

        # The daemon always captures offsets at end-of-log-write boundaries
        # (log_path.stat().st_size after the writer's commit), so
        # start_offset is on a line boundary in the normal case. A naive
        # readline() at a clean boundary reads a full valid event and
        # consuming it would silently DROP the first event of the window.
        # No partial-line discard here; if external rotation lands a non-
        # boundary offset, the JSON parser will skip the malformed first
        # line and continue with the rest.
        applied = 0
        unresolved = 0
        self._replay_mode = True
        try:
            with log_path.open("r", encoding="utf-8") as fh:
                fh.seek(start_offset)
                while True:
                    pos = fh.tell()
                    if pos >= end_offset:
                        break
                    line = fh.readline()
                    if not line:
                        break
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        ev = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if self._apply_one_event(ev):
                        applied += 1
                    else:
                        unresolved += 1
        finally:
            self._replay_mode = False

        return {"applied": applied, "skipped_unresolved": unresolved,
                "end_offset": end_offset}

    def _apply_one_event(self, ev: dict) -> bool:
        """Apply a single facts.log event, re-scoping to the event's
        `partition` when it carries one (partition-faithful logs). Events
        without a partition apply to the active partition (legacy logs)."""
        part = ev.get("partition")
        if part and part != self._partition_name:
            with self.with_partition(part):
                return self._apply_event_body(ev)
        return self._apply_event_body(ev)

    def _replay_concept(self, ev: dict):
        """The concept end of an edge event, in the active partition (bug-117).

        `c_kind` names it exactly. An event written before `c_kind` existed falls back to
        `edge_records.resolve_legacy_kind` over the kinds that hold that name here: a `concept`
        wins, else a name held by ONE kind; ambiguous or missing returns None, which the caller
        counts as `skipped_unresolved`. Before this, every concept end was looked up as kind
        `concept`, so each GMD `rel:` edge (a doc or memory end) was dropped on replay."""
        kind = ev.get("c_kind")
        if kind:
            return self.get_entity(kind, ev["c"])
        kinds = [r[0] for r in self._connect().execute(
            "SELECT DISTINCT kind FROM entities WHERE partition_id=? AND name=?",
            (self._partition_id, ev["c"])).fetchall()]
        kind = resolve_legacy_kind(kinds)
        return self.get_entity(kind, ev["c"]) if kind else None

    def _apply_event_body(self, ev: dict) -> bool:
        """Apply a single facts.log event to self's active partition. Returns
        True if applied, False if the event couldn't be resolved (e.g. link
        referencing an entity that doesn't exist yet — rare; can happen if
        events arrive out of order from a concurrent writer)."""
        op = ev.get("op")
        try:
            if op == "entity":
                self.upsert_entity(
                    kind=ev["kind"], name=ev["name"],
                    path=ev.get("path"), tldr=ev.get("tldr"),
                    meta=ev.get("meta"),
                )
                return True
            if op == "protect":
                e = self.get_entity(ev["kind"], ev["name"])
                if e is None:
                    return False
                con = self._connect()
                con.execute(
                    "UPDATE entities SET protected=? WHERE id=?",
                    (int(ev.get("value", 1)), e.id),
                )
                self._maybe_commit(con)
                return True
            if op == "noise":
                e = self.get_entity(ev["kind"], ev["name"])
                if e is None:
                    return False
                con = self._connect()
                con.execute(
                    "UPDATE entities SET noise=? WHERE id=?",
                    (int(ev.get("value", 1)), e.id),
                )
                self._maybe_commit(con)
                return True
            if op == "tombstone":
                e = self.get_entity(ev["kind"], ev["name"])
                if e is None:
                    return False
                self.purge_entity(e.id)
                return True
            if op == "linkage_type":
                self.add_linkage_type(
                    ev["name"],
                    directed=bool(ev.get("directed", 1)),
                    description=ev.get("description") or None,
                )
                return True
            if op == "link":
                c = self._replay_concept(ev)
                e = self.get_entity(ev["e_kind"], ev["e"])
                if c is None or e is None:
                    return False
                self.link(ev["linkage"], c.id, e.id, weight=ev.get("weight"))
                return True
            if op == "unlink":
                c = self._replay_concept(ev)
                e = self.get_entity(ev["e_kind"], ev["e"])
                if c is None or e is None:
                    return False
                self.unlink(ev["linkage"], c.id, e.id)
                return True
            if op == "evidence":
                c = self._replay_concept(ev)
                e = self.get_entity(ev["e_kind"], ev["e"])
                if c is None or e is None:
                    return False
                self.add_evidence(
                    ev["linkage"], c.id, e.id,
                    file=ev.get("file"), line=ev.get("line"),
                    span_end=ev.get("span_end"), detail=ev.get("detail"),
                )
                return True
            if op == "memory_content":
                # add_memory upserts the entity (idempotent — the prior
                # `entity` event already created it) and (re)writes the body.
                # `updated_at` (R11.3 (b)): the event's authoring time, so the guard in
                # `add_memory` orders an older event appended later (a held dial that
                # landed late) below the newer content. A legacy event passes None.
                self.add_memory(
                    name=ev["name"],
                    content=ev.get("content", ""),
                    mtype=ev.get("mtype", "observation"),
                    tags=ev.get("tags"),
                    metadata=ev.get("metadata"),
                    updated_at=ev.get("updated_at"),
                )
                return True
            if op == "track":
                mtime = ev.get("mtime")
                if mtime is not None:
                    self.mark_tracked(ev["path"], float(mtime))
                return True
            if op == "untrack":
                # purge_path is the live API but also tombstones the
                # entities; on replay those tombstones come as their own
                # events. Untrack-the-tracking-row alone is the right
                # operation here.
                con = self._connect()
                con.execute(
                    "DELETE FROM tracked_files WHERE partition_id=? AND path=?",
                    (self._partition_id, ev["path"]),
                )
                self._maybe_commit(con)
                return True
        except Exception:
            return False
        return False

    def rebuild_index_from_log(self) -> dict:
        """Wipe the catalog file (fragments included) and replay facts.log into a fresh
        catalog. Convergent: re-running yields the same final state.

        Replay rules:
        - ENTITY upsert: per-(kind, name), 'last non-null wins' on path/tldr/meta
        - TOMBSTONE: per-(kind, name), drops the entity if its ts > the
          latest entity event for that key
        - PROTECT/NOISE: LWW per-(kind, name)
        - LINK/UNLINK: OR-Set with tombstones — for each
          (linkage, c, e_kind, e), keep the event with the largest ts
        - TRACK/UNTRACK: LWW per-path
        - EVIDENCE: replayed in log order, together with `rel_evidence_clear`
          (bug-216 R13): a clear drops the `rel:` evidence its partition holds
          for that file so far, exactly as `Store.clear_rel_evidence` did
        - PENDING REFS (bug-216 R13): `pending_ref` / `pending_ref_delete` /
          `pending_refs_clear` and the `tombstone` of a source applied in log
          order; the surviving rows whose source survives are written
        """
        if not self.log_path.exists():
            raise FileNotFoundError(self.log_path)

        # Wipe derived state. Close the connection first so no handle of this
        # process holds the file being unlinked. Fragments are catalog rows, so
        # the unlink wipes them; a file-layout dir is left in place and named
        # by `repair_fragments` (bsd-s1 r1 #s-1, 2026-11-19).
        self.close()
        if self.db_path.exists():
            self.db_path.unlink()
        self._clear_fragment_caches()

        self.init()

        # Pass 1: load and sort all events by timestamp. For a small log this
        # is fine; for a huge log we'd stream and rely on file-order plus a
        # later compaction pass.
        events: list[dict] = []
        with self.log_path.open("r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    events.append(json.loads(line))
                except json.JSONDecodeError:
                    # Tolerate stray lines (e.g. from a botched manual edit).
                    continue
        events.sort(key=lambda e: e.get("ts", 0))

        # Events lacking a `partition` field (legacy pre-partition-faithful
        # logs) default to the store's active partition — same as before this
        # change, so old logs still rebuild into one partition.
        dpart = self._partition_name

        # Pass 2: collapse to final state per key. Keys are partition-qualified
        # so the same (kind, name) in two partitions stays distinct.
        entity_state: dict[tuple[str, str, str], dict] = {}
        tombstone_ts: dict[tuple[str, str, str], float] = {}
        protect_lww: dict[tuple[str, str, str], tuple[float, int]] = {}
        noise_lww: dict[tuple[str, str, str], tuple[float, int]] = {}
        link_state: dict[tuple, tuple[float, str, float | None]] = {}
        track_state: dict[tuple[str, str], tuple[float, str, float | None]] = {}
        evidence_events: list[dict] = []
        # bug-216 R13: pending rows by identity, folded in log order.
        pending_state: dict[tuple, dict] = {}
        # Memory bodies, LWW by (partition, entity name).
        memory_content_lww: dict[tuple[str, str], tuple[tuple, dict]] = {}
        # Linkage types referenced anywhere in the log (partition-independent).
        # Pre-2.0 logs don't carry `linkage_type` events, so we also derive the
        # set from link/unlink/evidence events and register the missing ones
        # before replay or `get_linkage_id` blows up mid-replay.
        linkage_types_seen: dict[str, dict] = {}
        # task 24.2 d10b: idempotency keys, one per key (the first recorded answer stands, as
        # `record_idempotency` leaves a present key as it is).
        idempotency_keys: dict[str, dict] = {}

        for ev in events:
            op = ev.get("op")
            ts = ev.get("ts", 0)
            part = ev.get("partition") or dpart
            if op == "idempotency":
                if ev.get("key") and ev["key"] not in idempotency_keys:
                    idempotency_keys[ev["key"]] = ev
                continue
            if op == "linkage_type":
                name = ev["name"]
                cur = linkage_types_seen.setdefault(name, {
                    "directed": 1, "description": "",
                })
                cur["directed"] = int(ev.get("directed", cur["directed"]))
                desc = ev.get("description")
                if desc:
                    cur["description"] = desc
                continue
            if op in ("link", "unlink", "evidence"):
                lname = ev.get("linkage")
                if lname:
                    linkage_types_seen.setdefault(
                        lname, {"directed": 1, "description": ""},
                    )
            if op == "entity":
                key = (part, ev["kind"], ev["name"])
                cur = entity_state.setdefault(key, {})
                for field in ("path", "tldr", "meta"):
                    val = ev.get(field)
                    if val is not None:
                        cur[field] = val
                cur["latest_ts"] = max(cur.get("latest_ts", 0), ts)
            elif op == "tombstone":
                key = (part, ev["kind"], ev["name"])
                if ts > tombstone_ts.get(key, -1):
                    tombstone_ts[key] = ts
                # `purge_entity` deletes the purged source's pending rows.
                for pk in [k for k in pending_state if k[:3] == key]:
                    del pending_state[pk]
            elif op in ("pending_ref", "pending_ref_delete"):
                pk = (part, ev["s_kind"], ev["s"], ev["linkage"], ev["target_name"],
                      ev["file"], int(ev["line"]))
                if op == "pending_ref":
                    pending_state[pk] = ev
                else:
                    pending_state.pop(pk, None)
            elif op == "pending_refs_clear":
                for pk in [k for k in pending_state
                           if k[0] == part and k[5] == ev["file"]]:
                    del pending_state[pk]
            elif op in ("rel_evidence_delete", "evidence_delete"):
                # One evidence row the GMD re-derive removed with the row the
                # edit no longer names (task 31.1 R6): drop the matching
                # evidence events logged so far, as `take_rel_evidence_at` did.
                k_ = tuple(ev.get(f) for f in ("linkage", "c_kind", "c", "e_kind", "e",
                                                "file", "line", "detail"))
                evidence_events = [
                    x for x in evidence_events
                    if not ((x.get("partition") or dpart) == part
                            and tuple(x.get(f) for f in ("linkage", "c_kind", "c", "e_kind",
                                                          "e", "file", "line", "detail")) == k_)]
            elif op == "rel_evidence_clear":
                # Same predicate as `clear_rel_evidence`: this partition's
                # `rel:` evidence for the file, as of this point in the log.
                f_ = ev["file"]
                evidence_events = [
                    x for x in evidence_events
                    if not ((x.get("partition") or dpart) == part and x.get("file") == f_
                            and str(x.get("detail") or "").startswith("rel: "))]
            elif op == "protect":
                key = (part, ev["kind"], ev["name"])
                prev = protect_lww.get(key)
                if prev is None or ts > prev[0]:
                    protect_lww[key] = (ts, int(ev.get("value", 1)))
            elif op == "noise":
                key = (part, ev["kind"], ev["name"])
                prev = noise_lww.get(key)
                if prev is None or ts > prev[0]:
                    noise_lww[key] = (ts, int(ev.get("value", 1)))
            elif op in ("link", "unlink"):
                # `c_kind` is None on an event written before bug-117's fix; resolved below,
                # once every entity name in the log is known.
                key = (part, ev["linkage"], ev.get("c_kind"), ev["c"],
                       ev["e_kind"], ev["e"])
                prev = link_state.get(key)
                if prev is None or ts > prev[0]:
                    link_state[key] = (ts, op, ev.get("weight"))
            elif op == "evidence":
                evidence_events.append(ev)
            elif op == "track":
                key = (part, ev["path"])
                prev = track_state.get(key)
                if prev is None or ts > prev[0]:
                    track_state[key] = (ts, "track", ev.get("mtime"))
            elif op == "untrack":
                key = (part, ev["path"])
                prev = track_state.get(key)
                if prev is None or ts > prev[0]:
                    track_state[key] = (ts, "untrack", None)
            elif op == "memory_content":
                # Ordered by the AUTHORING time when the event carries it (R11.3 (c),
                # task-hook-writes-queue, 2026-11-24): a later-appended event with an older
                # `updated_at` must not win. Legacy events keep the append `ts` ordering.
                key = (part, ev["name"])
                # A tie on the authoring time goes to the later append (`ts`): 26.2's
                # path-refresh event keeps the row's `updated_at` and must win over the write
                # it refreshes.
                order = ev.get("updated_at")
                order = (ts if order is None else float(order), ts)
                prev = memory_content_lww.get(key)
                if prev is None or order > prev[0]:
                    memory_content_lww[key] = (order, ev)

        # Pass 2b (bug-117): a legacy edge event names its concept end by NAME only. Resolve it
        # with the one legacy rule (`edge_records.resolve_legacy_kind`) over every kind that name
        # has in the partition, then merge it with any kind-carrying event for the same edge
        # (largest ts wins). An ambiguous or missing name is COUNTED, never guessed.
        kinds_by_name: dict[tuple[str, str], set[str]] = {}
        for (p_, k_, n_) in entity_state:
            kinds_by_name.setdefault((p_, n_), set()).add(k_)
        links_unresolved = 0
        merged_links: dict[tuple, tuple[float, str, float | None]] = {}
        for key, val in link_state.items():
            p_, lk_, ck_, cn_, ek_, en_ = key
            if ck_ is None:
                ck_ = resolve_legacy_kind(kinds_by_name.get((p_, cn_), ()))
                if ck_ is None:
                    if val[1] == "link":
                        links_unresolved += 1
                    continue
            k2 = (p_, lk_, ck_, cn_, ek_, en_)
            prev = merged_links.get(k2)
            if prev is None or val[0] > prev[0]:
                merged_links[k2] = val
        link_state = merged_links
        evidence_unresolved = 0
        resolved_evidence: list[dict] = []
        for ev in evidence_events:
            ck_ = ev.get("c_kind")
            if not ck_:
                p_ = ev.get("partition") or dpart
                ck_ = resolve_legacy_kind(kinds_by_name.get((p_, ev["c"]), ()))
                if ck_ is None:
                    evidence_unresolved += 1
                    continue
            resolved_evidence.append({**ev, "c_kind": ck_})
        evidence_events = resolved_evidence

        # Pass 3: materialize, with logging suppressed to avoid the rebuild
        # appending duplicate events to the same log we're replaying. Work
        # one partition at a time under `with_partition` (auto-creates the
        # partition row) so rows land in the right slot.
        counts = {
            "entities": 0, "links": 0, "evidence": 0,
            "tracked": 0, "memory_content": 0,
            # bug-117: nothing a rebuild skips is silent. `*_unresolved` = a legacy event whose
            # concept name is ambiguous or missing; `*_skipped_dead` = an end that did not
            # survive (tombstoned or never created).
            "links_unresolved": links_unresolved,
            "evidence_unresolved": evidence_unresolved,
            "links_skipped_dead": 0, "evidence_skipped_dead": 0,
            "pending_refs": 0, "pending_refs_skipped_dead": 0,
        }
        self._replay_mode = True
        try:
            # Register every linkage type seen in the log before any
            # link/evidence replay touches them. Idempotent (INSERT OR IGNORE).
            for lname, props in linkage_types_seen.items():
                self.add_linkage_type(
                    lname, directed=bool(props.get("directed", 1)),
                    description=props.get("description") or None,
                )

            parts = sorted({k[0] for k in entity_state}
                           | {k[0] for k in track_state})
            for pname in parts:
                with self.with_partition(pname):
                    # (kind, name) -> id within THIS partition.
                    name_to_id: dict[tuple[str, str], int] = {}
                    for key, state in entity_state.items():
                        if key[0] != pname:
                            continue
                        _, kind, name = key
                        ts_dead = tombstone_ts.get(key)
                        if ts_dead is not None and ts_dead >= state.get("latest_ts", 0):
                            continue
                        eid = self.upsert_entity(
                            kind=kind, name=name,
                            path=state.get("path"),
                            tldr=state.get("tldr"),
                            meta=state.get("meta"),
                        )
                        name_to_id[(kind, name)] = eid
                    counts["entities"] += len(name_to_id)

                    con = self._connect()
                    for key, (_, val) in protect_lww.items():
                        if key[0] != pname:
                            continue
                        eid = name_to_id.get((key[1], key[2]))
                        if eid is not None:
                            con.execute(
                                "UPDATE entities SET protected=? WHERE id=?",
                                (val, eid),
                            )
                    for key, (_, val) in noise_lww.items():
                        if key[0] != pname:
                            continue
                        eid = name_to_id.get((key[1], key[2]))
                        if eid is not None:
                            con.execute(
                                "UPDATE entities SET noise=? WHERE id=?",
                                (val, eid),
                            )
                    con.commit()

                    for key, (_, op, weight) in link_state.items():
                        if key[0] != pname or op != "link":
                            continue
                        _, linkage, c_kind, c_name, e_kind, e_name = key
                        cid = name_to_id.get((c_kind, c_name))
                        eid = name_to_id.get((e_kind, e_name))
                        if cid is None or eid is None:
                            counts["links_skipped_dead"] += 1
                            continue
                        self.link(linkage, cid, eid, weight=weight)
                        counts["links"] += 1

                    for ev in evidence_events:
                        if (ev.get("partition") or dpart) != pname:
                            continue
                        cid = name_to_id.get((ev["c_kind"], ev["c"]))
                        eid = name_to_id.get((ev["e_kind"], ev["e"]))
                        if cid is None or eid is None:
                            counts["evidence_skipped_dead"] += 1
                            continue
                        self.add_evidence(
                            ev["linkage"], cid, eid,
                            file=ev.get("file"), line=ev.get("line"),
                            span_end=ev.get("span_end"), detail=ev.get("detail"),
                        )
                        counts["evidence"] += 1

                    for pk, pev in pending_state.items():
                        if pk[0] != pname:
                            continue
                        sid = name_to_id.get((pk[1], pk[2]))
                        if sid is None:
                            counts["pending_refs_skipped_dead"] += 1
                            continue
                        self.add_pending_ref(
                            sid, pev["linkage"], pev["target_name"], ref=pev["ref"],
                            file=pev["file"], line=int(pev["line"]),
                            weight=pev.get("weight"), detail=pev.get("detail"))
                        counts["pending_refs"] += 1

                    for key, (_, op, mtime) in track_state.items():
                        if key[0] != pname:
                            continue
                        if op == "track" and mtime is not None:
                            self.mark_tracked(key[1], mtime)
                            counts["tracked"] += 1

                    # Memory bodies: attach to surviving memory entities.
                    for key, (_, ev) in memory_content_lww.items():
                        if key[0] != pname:
                            continue
                        if ("memory", key[1]) not in name_to_id:
                            continue
                        self.add_memory(
                            name=key[1],
                            content=ev.get("content", ""),
                            mtype=ev.get("mtype", "observation"),
                            tags=ev.get("tags"),
                            metadata=ev.get("metadata"),
                            updated_at=ev.get("updated_at"),
                        )
                        counts["memory_content"] += 1
            for key, ev in idempotency_keys.items():
                self.record_idempotency(
                    key, str(ev.get("verb") or ""),
                    _json_obj(ev.get("result_json")),
                    key_ts=float(ev.get("key_ts") or ev.get("ts") or 0.0))
        finally:
            self._replay_mode = False

        self.flush_fragments()
        return {
            "idempotency_keys": len(idempotency_keys),
            "entities": counts["entities"],
            "links": counts["links"],
            "evidence": counts["evidence"],
            "tracked": counts["tracked"],
            "memory_content": counts["memory_content"],
            "events_replayed": len(events),
            "links_unresolved": counts["links_unresolved"],
            "evidence_unresolved": counts["evidence_unresolved"],
            "links_skipped_dead": counts["links_skipped_dead"],
            "evidence_skipped_dead": counts["evidence_skipped_dead"],
            "pending_refs": counts["pending_refs"],
            "pending_refs_skipped_dead": counts["pending_refs_skipped_dead"],
        }
