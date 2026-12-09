"""
Ingestion: turn a project directory into entities + linkages.

Sources, in order of preference:

1. **metadata** — `.tldr/cache/semantic/metadata.json` (llm-tldr's per-unit
   semantic dump). Strictly richer than call_graph.json: signature, unit_type
   (function/class/method/...), per-unit calls/called_by, dependencies, CFG
   and DFG summaries. Preferred when present.
2. **tldr** — `.tldr/cache/call_graph.json`. Just (from_file, from_func) ->
   (to_file, to_func) edges. Used when metadata.json isn't there.
3. **tree** — walk the directory, register every text file as a `doc` or
   `code`. No call graph; you still get a per-file entity to `link` against.
4. **semantic** (Python only, opt-in via --semantic) — stdlib ast pass that
   adds `imports` and docstring-keyword `mentions` linkages. Redundant when
   metadata.json is available, but harmless and cross-source-additive.

Always-on, language-specific regex passes layer structure onto files the tree
pass only registered at file level (each gated on its own `*sem:<abs>` marker):
`.pseudo` (types/funcs/calls) and `.sql` (PL/pgSQL — CREATE
TABLE/VIEW/TYPE/TRIGGER/INDEX/SCHEMA + FUNCTION/PROCEDURE as `defines`, plus
in-body table `mentions` and function `calls`).
"""
from __future__ import annotations

import ast
import json
import os
import re
from collections import Counter
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from refmatrix.ingest_records import IngestRecord
from pathlib import Path

from refmatrix.store import Store

CODE_EXTS = {
    ".py", ".pyi", ".js", ".jsx", ".ts", ".tsx", ".go", ".rs", ".java",
    ".kt", ".swift", ".c", ".cc", ".cpp", ".h", ".hpp", ".rb", ".php",
    ".cs", ".scala", ".sh", ".bash", ".zsh", ".sql", ".lua", ".pseudo",
}
DOC_EXTS = {".md", ".markdown", ".rst", ".txt", ".adoc"}
# Markdown handled by the GMD pass (see `_ingest_tree`). `.rst`/`.txt`/`.adoc`
# stay on the plain path -- the GMD parser reads markdown headings.
GMD_EXTS = {".md", ".markdown", ".gmd"}

# Non-dot directory segments excluded from every walk, ALWAYS: no `!path`
# re-include line and no built-in include beats them (bug-216 R1). Dotfile dirs
# (anything starting with `.`) are excluded by the built-in hidden-directory
# rule in `ignore_reason` -- enumerating them was unsustainable and missed
# tooling dirs like .wolf / .claude / .cursor / .idea that get appended to repos
# all the time.
#
# ONE list (bug-216 R12, 2026-11-13): `watch.py` kept a private `IGNORE_DIRS`
# that added `__pycache__`, `dist` and `build`, so the watcher and the ingest
# walks disagreed on those dirs. They live here now and every walker reads them
# through `should_ignore`.
#
# Per-repo extras live in `<project>/.refmatrix/.refmatrix_ignore`
# (gitignore-ish, loaded by load_ignore_spec) -- e.g. a `workflow/` dir of
# Claude operational content that should stay out of the concept graph but
# remain reachable via `rmx session`/`rmx memory` recall.
INGEST_IGNORE_DIRS = ("node_modules", "venv", "__pycache__", "dist", "build")

# Name of the per-repo ignore file, read from the project-local .refmatrix dir.
IGNORE_FILE = ".refmatrix_ignore"
_IGNORE_CACHE: dict[str, tuple[float, "IgnoreSpec | None"]] = {}

# The project's two GMD rule docs (bug-216 R11, 2026-11-13). The cat-herder
# bootstrap made `CLAUDE.md` (`id: claude`) and `.claude/PROJECT_PROFILE.md`
# (`id: project-profile`) GMD docs that 247 authored `rel:` lines cite; the
# hidden-directory rule kept the profile out of every store, and a fresh clone
# or CI checkout has no ignore file to re-include it. A file at one of these
# root-relative paths that carries GMD frontmatter is INCLUDED by default. An
# explicit ignore line still beats it (the fleet's ignore files list both until
# the user removes the lines), and a `!path` line beats that.
BUILTIN_INCLUDES = ("CLAUDE.md", ".claude/PROJECT_PROFILE.md")

_GMD_SNIFF_BYTES = 512


def is_gmd_file(path: Path) -> bool:
    """Cheap sniff: the file opens with `---` and has `gmd:` in its first ~512
    bytes. One copy for the sync GMD dispatch (`sync._is_gmd_file`) and the
    built-in include above, so "carries GMD frontmatter" means one thing."""
    try:
        with path.open("rb") as f:
            head = f.read(_GMD_SNIFF_BYTES)
    except OSError:
        return False
    if not head.startswith(b"---"):
        return False
    return b"\ngmd:" in head or b"\ngmd :" in head


class IgnoreSpec:
    """A tiny gitignore-ish matcher for `.refmatrix_ignore`. Supports three
    ignore pattern shapes, one per line (blank lines and `#` comments skipped):

    - bare name  (`workflow`, `node_modules`) -> matches that path SEGMENT
      anywhere in the tree (a trailing `/` is allowed and stripped).
    - basename glob  (`*.md`, `*.log`)        -> fnmatch against the filename.
    - path with `/`  (`docs/bullshit`, `a/b`) -> anchored to the repo root:
      matches that relative path or anything beneath it (and fnmatch).

    and one re-include shape (bug-216 R1, 2026-11-13):

    - `!path` (`!.claude/PROJECT_PROFILE.md`, `!.claude/*PROFILE*.md`) ->
      ANCHORED to the project root (never a basename match), a glob allowed.
      A file it matches is not ignored, whatever ignore line matches it and
      wherever that line sits, and despite the built-in hidden-directory
      rule. It never beats `INGEST_IGNORE_DIRS`. It applies to FILES only: a
      `!dir` line (a trailing `/`, or a path that is a directory under the
      root when the spec loads) re-includes nothing and is reported once by
      `load_ignore_spec`.

    Not full gitignore (no `**`), but covers the dir- and glob-exclusion cases
    refmatrix needs."""

    def __init__(self, lines: list[str], root: "Path | None" = None):
        self.names: list[str] = []
        self.globs: list[str] = []
        self.anchored: list[str] = []
        self.reincludes: list[str] = []
        # `!dir` lines, dropped from `reincludes`; `load_ignore_spec` reports them.
        self.dir_reincludes: list[str] = []
        for raw in lines:
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("!"):
                pat = line[1:].strip().lstrip("/")
                if not pat:
                    continue
                is_dir = pat.endswith("/")
                pat = pat.rstrip("/")
                if not pat:
                    continue
                if not is_dir and root is not None and not any(
                        ch in pat for ch in "*?["):
                    is_dir = (root / pat).is_dir()
                (self.dir_reincludes if is_dir else self.reincludes).append(pat)
                continue
            line = line.rstrip("/")
            if not line:
                continue
            if "/" in line:
                self.anchored.append(line)
            elif any(ch in line for ch in "*?["):
                self.globs.append(line)
            else:
                self.names.append(line)

    def __bool__(self) -> bool:
        # A spec holding nothing but re-includes is NOT empty: it overrides the
        # built-in hidden-directory rule on its own.
        return bool(self.names or self.globs or self.anchored or self.reincludes)

    def matching_pattern(self, rel: Path) -> "str | None":
        """The first ignore line that matches `rel` (as written in the file),
        or None. Re-includes are not consulted here."""
        from fnmatch import fnmatch
        segs = rel.parts
        for n in self.names:
            if n in segs:
                return n
        name = rel.name
        for g in self.globs:
            if fnmatch(name, g):
                return g
        posix = rel.as_posix()
        for pat in self.anchored:
            if posix == pat or posix.startswith(pat + "/") or fnmatch(posix, pat):
                return pat
        return None

    def match(self, rel: Path) -> bool:
        """True when an ignore line matches `rel`. Re-includes are NOT applied:
        the one predicate that applies them is `should_ignore`."""
        return self.matching_pattern(rel) is not None

    def reincluded(self, rel: Path) -> bool:
        """True when a `!path` line matches `rel` -- a path relative to the
        project root, compared whole (anchored), fnmatch allowed."""
        from fnmatch import fnmatch
        posix = rel.as_posix()
        return any(posix == pat or fnmatch(posix, pat) for pat in self.reincludes)


def load_ignore_spec(project_root: Path) -> "IgnoreSpec | None":
    """Load `<project_root>/.refmatrix/.refmatrix_ignore` if present, cached by
    (path, mtime) so a walk reads it once. Returns None when absent/empty.

    A `!dir` line is reported on stderr once per load (bug-216 R1): it would
    otherwise re-include nothing in silence, and the author would believe the
    files under it were back in the graph."""
    f = project_root / ".refmatrix" / IGNORE_FILE
    try:
        mtime = f.stat().st_mtime
    except OSError:
        _IGNORE_CACHE.pop(str(f), None)
        return None
    cached = _IGNORE_CACHE.get(str(f))
    if cached is not None and cached[0] == mtime:
        return cached[1]
    spec = IgnoreSpec(f.read_text().splitlines(), root=project_root)
    if spec.dir_reincludes:
        import sys as _sys
        for pat in spec.dir_reincludes:
            print(f"refmatrix: {f}: `!{pat}` names a directory; a re-include applies to "
                  f"files only, so this line re-includes nothing (list each file)",
                  file=_sys.stderr)
    spec = spec if spec else None
    _IGNORE_CACHE[str(f)] = (mtime, spec)
    return spec


def _ignored_dir_segment(parts: "tuple[str, ...] | set[str]") -> "str | None":
    return next((seg for seg in INGEST_IGNORE_DIRS if seg in parts), None)


def _hidden_segment(parts: "tuple[str, ...]") -> "str | None":
    """The first hidden-directory segment (starts with `.`). The `seg != "."`
    guard keeps a leading `.` in relative paths (Path(".").parts == ('.',))
    from excluding the cwd itself."""
    return next((seg for seg in parts if seg.startswith(".") and seg != "."), None)


def _rel_to_root(p: Path, root: Path) -> "Path | None":
    """`p` relative to `root`, trying the resolved forms when the literal ones
    disagree (`/tmp` -> `/private/tmp` on macOS); None when `p` is outside."""
    try:
        return p.relative_to(root)
    except ValueError:
        pass
    try:
        return p.resolve().relative_to(root.resolve())
    except (ValueError, OSError):
        return None


def find_project_root(start: Path) -> "Path | None":
    """The nearest directory at or above `start` that holds a `.refmatrix/`
    dir -- where that project's ignore spec lives. `rmx ingest-gmd docs/`
    anchors the spec here, not at `docs/` (bug-216 #rev-4-accepted): taking the
    target as the root re-anchored `docs/private` to `docs/docs/private`."""
    cur = start if start.is_dir() else start.parent
    for d in (cur, *cur.parents):
        if (d / ".refmatrix").is_dir():
            return d
    return None


def ingest_ignore_root(s: "Store", target: Path) -> Path:
    """The PROJECT ROOT an ingest of `target` is judged against: the store's own
    project (the parent of its `.refmatrix/`), ALWAYS -- never the target, never
    another store (bug-216 remedy B1 + B1-r2, rulings L81 + L94, 2026-11-14).

    - A target INSIDE the project: the spec is read there and the segment rules
      apply below it, so `rmx ingest <proj>/.claude[/projects/x/memory]` stores
      nothing but a built-in-included GMD profile.
    - A target OUTSIDE it has no path relative to the root, so `ignore_reason`
      judges its ABSOLUTE path, as 758bca1 did: a memdir under any `.claude/`
      is excluded whole. Two earlier fallbacks were wrong: the target itself
      (r1: its own hidden ancestors went unchecked and memories landed as
      kind=doc) and the nearest `.refmatrix/` above it (r2: a FOREIGN store's
      spec -- the global store's `claude_tools` line -- silently dropped a tree
      this store was asked to ingest).

    The target is the root only for a store with no root at all.
    `ingest-gmd <dir>` keeps its explicit `base=<dir>` carve-out
    (`collect_gmd_files`), which `rmx session ingest` needs."""
    try:
        return Path(s.root).resolve().parent
    except (AttributeError, OSError, TypeError):
        return target.resolve()


def is_builtin_include_path(p: Path, root: Path | None) -> bool:
    """True when `p` sits at one of `BUILTIN_INCLUDES` under `root`, whatever
    the file holds or whether it exists. The watcher passes every such path to
    `_sync_one`, which decides include or purge (bug-216 remedy M1-r2)."""
    if root is None:
        return False
    rel = _rel_to_root(p, root)
    return rel is not None and rel.as_posix() in BUILTIN_INCLUDES


def ignore_reason(p: Path, root: Path | None = None, *,
                  base: Path | None = None) -> "str | None":
    """Why `p` is excluded from ingest, or None when it is included. The ONE
    implementation of the rule (bug-216 R2): `should_ignore` is this, and the
    scope-parity gate (`scripts/check-gmd-parity.py`, R3) prints it.

    Precedence (bug-216 R1 + R11, 2026-11-13):
      1. an `INGEST_IGNORE_DIRS` segment -- ALWAYS ignored;
      2. a `!path` re-include in the spec -- included;
      3. an explicit ignore line in the spec -- ignored;
      4. the built-in include of GMD `CLAUDE.md` / `.claude/PROJECT_PROFILE.md`
         at the project root -- included;
      5. the built-in hidden-directory rule -- ignored.
    `root` None (no project to read a spec from) applies 1 and 5 only, to the
    ABSOLUTE path's parts. Otherwise the segment rules (1, 5) read only the
    parts BELOW `base`, which defaults to `root` (bug-216 #r2-base, spec-t56,
    2026-11-13): on absolute parts a project at `<x>/.hidden/proj` or
    `<x>/build/proj` (R12 put `build` / `dist` / `__pycache__` in the list)
    synced nothing through the watcher, sync or `ingest_path`; a `build/` dir
    INSIDE the project is still ignored. `ingest-gmd <dir>` passes the target
    as `base` -- the directory it was handed is taken as given, which is why
    `rmx session ingest` (cards under `<project>/.refmatrix/sessions/`) still
    indexes its cards."""
    parts = p.parts
    if base is None:
        base = root
    if base is not None:
        try:
            parts = p.relative_to(base).parts
        except ValueError:
            pass
    seg = _ignored_dir_segment(parts)
    if seg is not None:
        return f"built-in ignore dir `{seg}` (INGEST_IGNORE_DIRS; never re-included)"
    rel: "Path | None" = None
    spec: "IgnoreSpec | None" = None
    if root is not None:
        rel = _rel_to_root(p, root)
        spec = load_ignore_spec(root)
    if spec is not None:
        if rel is not None and spec.reincluded(rel):
            return None
        pat = spec.matching_pattern(rel if rel is not None else Path(p.name))
        if pat is not None:
            return f"pattern `{pat}` in {root / '.refmatrix' / IGNORE_FILE}"
    # A MISSING file at a built-in path stays included (bug-216 remedy M3,
    # 2026-11-13): the sniff cannot read a deleted file, so the hidden-dir rule
    # won, the watcher dropped the delete event, and the deleted profile's doc
    # stayed in the store. Kept in, the event reaches `_sync_one`, which purges
    # a path that no longer exists.
    if (rel is not None and rel.as_posix() in BUILTIN_INCLUDES
            and (is_gmd_file(p) or not p.exists())):
        return None
    hidden = _hidden_segment(parts)
    if hidden is not None:
        return f"built-in hidden-directory rule (segment `{hidden}`)"
    return None


def should_ignore(p: Path, root: Path | None = None, *,
                  base: Path | None = None) -> bool:
    """Walk-filter predicate -- the ONE every walker calls (bug-216 R2: the
    `ingest_path` tree walk, both watchers through `watch.is_relevant`,
    `sync._sync_one` including its purge of a path that became ignored, and
    `ingest-gmd`'s doc walk). See `ignore_reason` for the precedence and
    `base`."""
    return ignore_reason(p, root, base=base) is not None


class IngestFileTargetError(ValueError):
    """`ingest` was handed a file. A caller mistake, not a runtime condition (bug-240)."""


def refuse_file_target(path: "Path | str") -> None:
    """Refuse a file as the target of a whole-tree ingest, naming the single-file path.

    WHY (bug-240, 2026-11-14): at the 0.83.0 deploy `rmx ingest CLAUDE.md` exited 0 with
    `ingested 0 entities` and wrote nothing -- `ingest` walks a DIRECTORY, a file walks no
    tree, and a write the user asked for became a quiet success. The MCP tool did the same by
    another road (`{job_id, status: running}`, the job ending `done` with 0). Lead ruling:
    REFUSE, one message on every route. `rmx sync -f` is the single-file path.

    THE one check. Its call sites are the entry points a file can arrive through, each of
    which must answer before it does anything else: the `rmx_ingest` verb (before
    `require_daemon`, or a daemon-down agent hears "not running" and retries the same wrong
    call), the daemon's `ingest_path_start` (before a job is registered), and `ingest_path`
    itself (the blocking op and the CLI's in-process route). A path that does not exist is
    left to the caller's own existence check (the CLI's `click.Path(exists=True)`)."""
    p = Path(path)
    if p.exists() and not p.is_dir():
        raise IngestFileTargetError(
            f"rmx ingest takes a directory; for one file use rmx sync -f {path}")


def ingest_path(
    s: Store, path: Path, source: str = "auto", semantic: bool = False,
    *, yield_lock=None, yield_every: int = 200, progress_cb=None,
) -> int:
    """Run a full ingest.

    `progress_cb(phase: str, done: int, total: int)` is called at each pass
    boundary (and within the dominant per-file loops) so a caller — the daemon,
    which logs `ingest-progress` for the CLI to tail — has visibility into an
    otherwise-opaque blocking ingest. Optional; default no-op.

    Two modes:

    * Direct (``yield_lock is None``): wrap the entire body in one
      ``s.transaction()`` so every inner mutation's commit collapses into a
      single final commit — historically the single dominant cost
      (per-INSERT WAL fsync). This is the daemon-down / in-process fast path.

    * Cooperative (``yield_lock`` provided): used when the daemon runs the
      ingest, so a big warm doesn't hold the writer lock for minutes and
      stall latency-sensitive writes (memory hooks). No single mega-
      transaction; the dominant inner loops flush bitmap fragments and call
      ``yield_lock`` every ``yield_every`` units, releasing ``_store_lock``
      so queued writes interleave. Each yield lands on a consistent on-disk
      state (relational autocommitted + fragments flushed). Trades the
      single-commit batching for bounded lock-hold.
    """
    from refmatrix.store import is_memory_only_root
    refuse_file_target(path)
    if is_memory_only_root(s.root):
        raise RuntimeError(
            f"ingest refused: {s.root} is the memory-only global store and "
            "does not track filesystem paths. Ingest into a project store, "
            "or use `rmx ingest-gmd --as-memory` for memory rows."
        )
    if yield_lock is None:
        with s.transaction():
            n = _ingest_path_inner(s, path, source=source, semantic=semantic,
                                   progress_cb=progress_cb)
        # Stamp AFTER the transaction commits, and only on a clean return: a
        # crashed ingest must leave the previous stamp standing rather than
        # claim a derive that did not finish (bug-039).
        _stamp_ingest(s, semantic=semantic)
        return n
    # Cooperative path: drive windowed transactions so per-row WAL fsync
    # collapses to one fsync per yield window. The inner loops call their
    # yield hook (`_yield_flush`) every `yield_every` units; routing that hook
    # through `_CommitWindow.boundary` makes each boundary a COMMIT + lock
    # hand-off + fresh window. Without this the daemon ingest autocommits
    # every row (~28k fsyncs / ~20 min on a viascope warm) — the elevated-RSS
    # window that lets jetsam kill the daemon mid-warm.
    win = _CommitWindow(s, yield_lock)
    win.open()
    try:
        n = _ingest_path_inner(
            s, path, source=source, semantic=semantic,
            yield_lock=win.boundary, yield_every=yield_every,
            progress_cb=progress_cb,
        )
    finally:
        win.close()
    _stamp_ingest(s, semantic=semantic)
    return n


def _stamp_ingest(s: Store, *, semantic: bool) -> None:
    """Record which code derived this partition's graph (bug-039).

    The store had no way to say "this graph was built by 0.49.1" while the
    binary ran 0.71.0, so ten days of ingest changes left the derived layer
    behind with every health surface green. Failure to stamp is SAID, never
    swallowed: a store that silently stopped stamping would rebuild exactly
    the blind spot this closes.
    """
    for name in ("ingest", "semantic") if semantic else ("ingest",):
        try:
            s.stamp_derive(name)
        except Exception as exc:      # noqa: BLE001 — said, never mute
            import sys as _sys
            print(f"warning: derive stamp `{name}` failed: "
                  f"{type(exc).__name__}: {exc}", file=_sys.stderr)


def _md_file_changed(pre_tracked: "dict[str, float]", p: Path) -> bool:
    """True if `p` should be (re)ingested by the markdown passes: not in the
    pre-ingest tracked snapshot, or its on-disk mtime differs. Gating against a
    snapshot captured BEFORE any pass writes is essential -- otherwise
    `_ingest_tree` (which tracks files earlier in the SAME ingest) would make
    every .md look 'already ingested' and the markdown passes would no-op."""
    try:
        cur = p.stat().st_mtime
    except OSError:
        return True
    prev = pre_tracked.get(str(p))
    return prev is None or abs(prev - cur) > 1e-6


def _ingest_path_inner(
    s: Store, path: Path, source: str = "auto", semantic: bool = False,
    *, yield_lock=None, yield_every: int = 200, progress_cb=None,
) -> int:
    path = path.resolve()
    # Every walk below is judged against the PROJECT root, not `path` (B1).
    ign_root = ingest_ignore_root(s, path)

    def _phase(name: str, done: int = 0, total: int = 0) -> None:
        if progress_cb is not None:
            try:
                progress_cb(name, done, total)
            except Exception:
                pass  # progress is best-effort; never fail an ingest on it
    # Snapshot tracked mtimes up front: the markdown passes gate against PRIOR
    # ingests only, not files an earlier pass (e.g. _ingest_tree) tracks during
    # this same call.
    try:
        _pre_tracked = dict(s.list_tracked())
    except Exception:
        _pre_tracked = {}
    metadata_path = path / ".tldr" / "cache" / "semantic" / "metadata.json"
    call_graph_path = path / ".tldr" / "cache" / "call_graph.json"
    graphify_path = path / "graphify-out" / "graph.json"
    n = 0
    _phase("code+docs: tldr/tree")
    if source in ("auto", "metadata") and metadata_path.exists():
        n = _ingest_tldr_metadata(s, path, pre_tracked=_pre_tracked,
                                  ignore_root=ign_root,
                                  yield_lock=yield_lock,
                                  yield_every=yield_every)
    if n == 0 and source in ("auto", "tldr") and call_graph_path.exists():
        n = _ingest_tldr(s, path, yield_lock=yield_lock, yield_every=yield_every,
                         ignore_root=ign_root)
    tree_ran = source in ("auto", "tree") and n == 0
    if tree_ran:
        n = _ingest_tree(s, path, ignore_root=ign_root,   # routes markdown itself
                         yield_lock=yield_lock)
    else:
        # A tldr cache answered (or `--source metadata|tldr|graphify` was
        # explicit): markdown still goes to the GMD pass (bug-241). `source`
        # chooses where CODE structure comes from; none of those sources
        # covers markdown, and every markdown pass below already runs whatever
        # `source` is, so the GMD routing does too -- skipping it under an
        # explicit source would be this bug again.
        _phase("code+docs: markdown/gmd")
        n += _ingest_markdown_gmd(s, path, ignore_root=ign_root, yield_lock=yield_lock)
    # Graphify is additive — when source=auto and the cache is present, layer
    # its cross-modal edges (rationale_for, semantically_similar_to, etc.) on
    # top of whatever the primary source produced. source=graphify forces it
    # to be the only CODE source (markdown already went to the GMD pass above).
    if source == "graphify":
        _phase("code+docs: graphify")
        n = _ingest_graphify(s, path, pre_tracked=_pre_tracked)
    elif source == "auto" and graphify_path.exists():
        _phase("code+docs: graphify")
        _ingest_graphify(s, path, pre_tracked=_pre_tracked)
    if semantic:
        _phase("code+docs: python-semantic (scanning)")
        from concurrent.futures import ThreadPoolExecutor
        from refmatrix.ingest_records import bulk_apply_records
        # Gate on a DEDICATED `pysem:<abs>` marker key. .py files are ALSO
        # tracked by the tldr pass under their real path, so the shared
        # tracking key can't tell whether the *semantic* pass has seen a
        # file -- gating on it would skip files tldr tracked but --semantic
        # never processed (wrong on the FIRST --semantic run). Only this
        # pass writes pysem: markers, so a mismatch means "changed since the
        # last --semantic run, or never run". Snapshot is _pre_tracked,
        # captured before any pass writes (same rationale as the md gate).
        changed_py: list[tuple[Path, float]] = []
        for p in path.rglob("*.py"):
            if should_ignore(p, ign_root):
                continue
            try:
                cur = p.stat().st_mtime
            except OSError:
                continue
            prev = _pre_tracked.get(f"pysem:{str(p)}")
            if prev is None or abs(prev - cur) > 1e-6:
                changed_py.append((p, cur))
        if changed_py:
            n_py = len(changed_py)
            _phase("code+docs: python-semantic", 0, n_py)
            sworkers = int(os.environ.get("RMX_INGEST_WORKERS", "8") or "8")
            sem_records = []
            with ThreadPoolExecutor(max_workers=sworkers,
                                    thread_name_prefix="rmx-pysem-parse") as ex:
                # ex.map yields in input order; count completions for per-file
                # progress (throttled) so a big --semantic tree shows movement.
                for _i, _rec in enumerate(ex.map(
                    lambda fp: _build_python_semantic_record(fp, path),
                    [p for p, _ in changed_py],
                ), 1):
                    sem_records.append(_rec)
                    if _i == n_py or _i % 25 == 0:
                        _phase("code+docs: python-semantic", _i, n_py)
            # One bulk apply across all changed .py files instead of ~1 upsert
            # per concept per file (the per-row cost that dominated
            # `rmx ingest . --semantic` on a large tree).
            bulk_apply_records(s, sem_records)
            # Write the gate markers in one batched statement. bulk_apply
            # already marked the real .py paths tracked (harmless, same value
            # tldr writes); the pysem: key is what this pass gates on.
            s.bulk_mark_tracked([
                (f"pysem:{str(p)}", mtime) for p, mtime in changed_py
            ])
            if yield_lock is not None:
                _yield_flush(s, yield_lock)
    # .pseudo pseudocode semantic enrichment. Gate on a DEDICATED
    # `pssem:<abs>` marker: .pseudo is in CODE_EXTS, so the tree pass ALSO
    # tracks these files under their real path -- gating on the shared key
    # would skip files tree tracked but the .pseudo pass never applied (wrong
    # on the FIRST run). Same rationale as the pysem: gate above. Snapshot is
    # _pre_tracked, captured before any pass writes.
    changed_pseudo: list[tuple[Path, float]] = []
    for p in path.rglob("*.pseudo"):
        if should_ignore(p, ign_root):
            continue
        try:
            cur = p.stat().st_mtime
        except OSError:
            continue
        prev = _pre_tracked.get(f"pssem:{str(p)}")
        if prev is None or abs(prev - cur) > 1e-6:
            changed_pseudo.append((p, cur))
    if changed_pseudo:
        n_ps = len(changed_pseudo)
        _phase("code+docs: pseudo", 0, n_ps)
        from concurrent.futures import ThreadPoolExecutor
        from refmatrix.ingest_records import bulk_apply_records
        pworkers = int(os.environ.get("RMX_INGEST_WORKERS", "8") or "8")
        ps_records = []
        with ThreadPoolExecutor(max_workers=pworkers,
                                thread_name_prefix="rmx-ps-parse") as ex:
            for _i, _rec in enumerate(ex.map(
                lambda fp: _build_pseudo_record(fp, path),
                [p for p, _ in changed_pseudo],
            ), 1):
                ps_records.append(_rec)
                if _i == n_ps or _i % 25 == 0:
                    _phase("code+docs: pseudo", _i, n_ps)
        # One bulk apply across all changed .pseudo files instead of one
        # apply_record per file (the per-row cost the other passes already
        # shed). bulk_apply_records filters None records and marks the real
        # .pseudo paths tracked; the pssem: key is what this pass gates on.
        bulk_apply_records(s, ps_records)
        s.bulk_mark_tracked([
            (f"pssem:{str(p)}", mtime) for p, mtime in changed_pseudo
        ])
        if yield_lock is not None:
            _yield_flush(s, yield_lock)

    # SQL / PL/pgSQL semantic enrichment. Gate on a DEDICATED `sqlsem:<abs>`
    # marker: .sql is in CODE_EXTS, so the tree pass ALSO tracks these files
    # under their real path -- gating on the shared key would skip files tree
    # tracked but the .sql pass never applied (wrong on the FIRST run). Same
    # rationale as the pysem:/pssem: gates above. Runs always (cheap regex
    # pass, no --semantic flag) so DDL structure is graphed by default.
    changed_sql: list[tuple[Path, float]] = []
    for p in path.rglob("*.sql"):
        if should_ignore(p, ign_root):
            continue
        try:
            cur = p.stat().st_mtime
        except OSError:
            continue
        prev = _pre_tracked.get(f"sqlsem:{str(p)}")
        if prev is None or abs(prev - cur) > 1e-6:
            changed_sql.append((p, cur))
    if changed_sql:
        n_sql = len(changed_sql)
        _phase("code+docs: sql", 0, n_sql)
        from concurrent.futures import ThreadPoolExecutor
        from refmatrix.ingest_records import bulk_apply_records
        qworkers = int(os.environ.get("RMX_INGEST_WORKERS", "8") or "8")
        sql_records = []
        with ThreadPoolExecutor(max_workers=qworkers,
                                thread_name_prefix="rmx-sql-parse") as ex:
            for _i, _rec in enumerate(ex.map(
                lambda fp: _build_sql_record(fp, path),
                [p for p, _ in changed_sql],
            ), 1):
                sql_records.append(_rec)
                if _i == n_sql or _i % 25 == 0:
                    _phase("code+docs: sql", _i, n_sql)
        bulk_apply_records(s, sql_records)
        s.bulk_mark_tracked([
            (f"sqlsem:{str(p)}", mtime) for p, mtime in changed_sql
        ])
        if yield_lock is not None:
            _yield_flush(s, yield_lock)

    # ADR semantic extraction — two-pass so cross-references resolve.
    # Build adr_num_to_eid for EVERY ADR (so changed docs' @adr refs resolve),
    # but only parse + apply the ones whose mtime changed. bulk_apply marks the
    # changed ones tracked; unchanged ones stay tracked from the prior ingest.
    _phase("code+docs: markdown/adr")
    adr_files: list[tuple[Path, str]] = []
    adr_num_to_eid: dict[str, int] = {}
    adr_seen: list[tuple[Path, str]] = []
    for p in path.rglob("*.md"):
        if should_ignore(p, ign_root):
            continue
        adr_num = _is_adr_file(p)
        if adr_num is None:
            continue
        rel = (
            p.relative_to(path).as_posix() if p.is_relative_to(path) else str(p)
        )
        adr_seen.append((p, rel))
        if _md_file_changed(_pre_tracked, p):
            adr_files.append((p, adr_num))
    # THE ADR lookup, shared with `rmx sync` (bsd-331 B1): by the GMD pass's doc row.
    adr_num_to_eid.update(adr_doc_ids(s, adr_seen))
    if adr_files:
        n_adr = len(adr_files)
        _phase("code+docs: adr", 0, n_adr)
        from concurrent.futures import ThreadPoolExecutor
        from refmatrix.ingest_records import bulk_apply_records
        adr_workers = int(os.environ.get("RMX_INGEST_WORKERS", "8") or "8")
        adr_records = []
        with ThreadPoolExecutor(max_workers=adr_workers,
                                thread_name_prefix="rmx-adr-parse") as ex:
            for _i, _rec in enumerate(ex.map(
                lambda fp: _build_adr_record(fp, path, adr_num_to_eid),
                [p for p, _ in adr_files],
            ), 1):
                adr_records.append(_rec)
                if _i == n_adr or _i % 25 == 0:
                    _phase("code+docs: adr", _i, n_adr)
        bulk_apply_records(s, adr_records, adr_num_to_eid=adr_num_to_eid)

    # General markdown semantic extraction (non-ADR). Runs after ADR pass so
    # ADR-NNNN cross-references from generic docs can resolve via
    # adr_num_to_eid. Parsed in parallel via ThreadPoolExecutor so the
    # regex+walk work no longer pins one CPU core; applied sequentially
    # against the daemon-owned Store under the active transaction.
    md_files: list[Path] = []
    for p in path.rglob("*.md"):
        if should_ignore(p, ign_root):
            continue
        if _is_adr_file(p) is not None:
            continue
        # Skip files already ingested at their current mtime: a re-ingest over
        # an unchanged tree then does no markdown work. Their entities + links
        # persist from the prior ingest and cross-doc refs still resolve.
        if not _md_file_changed(_pre_tracked, p):
            continue
        md_files.append(p)
    if md_files:
        n_md = len(md_files)
        _phase("code+docs: markdown", 0, n_md)
        from concurrent.futures import ThreadPoolExecutor
        from refmatrix.ingest_records import bulk_apply_records
        workers = int(os.environ.get("RMX_INGEST_WORKERS", "8") or "8")
        records = []
        with ThreadPoolExecutor(max_workers=workers,
                                thread_name_prefix="rmx-md-parse") as ex:
            for _i, _rec in enumerate(ex.map(
                lambda fp: _build_markdown_record(fp, path, adr_num_to_eid),
                md_files,
            ), 1):
                records.append(_rec)
                if _i == n_md or _i % 25 == 0:
                    _phase("code+docs: markdown", _i, n_md)
        # One bulk apply across all changed docs instead of ~1 upsert per
        # concept per file (the per-row cost that dominated ingest on a large
        # tree). See ingest_records.bulk_apply_records.
        bulk_apply_records(s, records, adr_num_to_eid=adr_num_to_eid)
    # Inverse-linkage derivation: materialize `called_by` from `calls` once
    # every pass has written its call edges. Source-agnostic (operates on the
    # final entity_links) so it covers metadata / call-graph / graphify /
    # python-semantic at once; idempotent, and a no-op when there are no calls.
    _phase("code+docs: derive called_by")
    s.derive_called_by()
    return n


# --- tldr metadata.json (richest source) ------------------------------------


# Fields kept on each unit's `meta` blob. Anything bulky (code_preview, full
# docstring) is stored when present; querying paths can ignore it.
_UNIT_META_FIELDS = (
    "language", "unit_type", "name", "line",
    "cfg_summary", "dfg_summary", "docstring", "code_preview", "signature",
)

# What counts as a "trivial" callee. These would explode `calls`-bitmap
# cardinality without adding signal — every test has __init__, every async
# class has __aexit__, etc. Keep them out of the concept layer entirely.
_CALLEE_BLOCKLIST = frozenset({
    "__init__", "__new__", "__call__", "__enter__", "__exit__",
    "__aenter__", "__aexit__", "__repr__", "__str__", "__hash__",
    "__eq__", "__ne__", "__lt__", "__le__", "__gt__", "__ge__",
})


def _yield_flush(s: Store, yield_lock) -> None:
    """Cooperative yield point. `yield_lock` here is `_CommitWindow.boundary`
    (the only cooperative caller, wired up in `ingest_path`): it COMMITs the
    current window — atomically flushing dirty bitmap fragments alongside the
    relational rows — then releases the writer lock briefly so queued writes
    interleave, then opens the next window.

    Fragments are deliberately NOT flushed here: a mid-window flush would push
    bitmaps to disk ahead of their still-uncommitted relational rows — the
    exact drift `Store.transaction()` guards against. The window COMMIT owns
    the flush instead."""
    yield_lock()


class _CommitWindow:
    """Windowed transactions for the cooperative (daemon) ingest path.

    The daemon can't wrap a whole warm in one transaction: it must yield the
    writer lock periodically so latency-sensitive writes (memory hooks)
    interleave. But autocommitting every mutation means one WAL fsync PER ROW
    — ~28k fsyncs on a viascope warm, which is both ~20 min of wall time and
    ~20 min of elevated daemon RSS, long enough for macOS jetsam to kill the
    daemon mid-warm. This batches commits to one per `yield_every` window:
    open a transaction, accumulate the window's writes, COMMIT (one fsync +
    atomic fragment flush) at the boundary, hand off the lock, reopen the next
    window. Collapses the fsync count by `yield_every`x while preserving the
    bounded lock-hold the cooperative path exists for."""

    def __init__(self, s: Store, real_yield) -> None:
        self.s = s
        self.real_yield = real_yield
        self._cm = None

    def open(self) -> None:
        self._cm = self.s.transaction()
        self._cm.__enter__()

    def boundary(self) -> None:
        # Close the window: COMMIT + atomic fragment flush (one fsync).
        if self._cm is not None:
            self._cm.__exit__(None, None, None)
            self._cm = None
        # Release the writer lock so queued writes interleave, then refresh
        # the read snapshot. (The daemon's `_yield` does
        # release -> sleep -> snapshot -> reacquire.)
        if self.real_yield is not None:
            self.real_yield()
        # Begin the next window under the reacquired lock.
        self.open()

    def close(self) -> None:
        if self._cm is not None:
            self._cm.__exit__(None, None, None)
            self._cm = None


def _ingest_tldr_metadata(s: Store, project: Path, *, pre_tracked=None,
                          yield_lock=None, yield_every: int = 200,
                          ignore_root: "Path | None" = None) -> int:
    """Ingest llm-tldr's per-unit semantic dump. Returns the number of units
    processed (not linkages). See the module docstring for source priority.

    Bulk path: one scan collects unique files / units / concepts (bare,
    `kind/<type>`, `import/<mod>`) and the planned links, then they're created
    in batched statements (`bulk_upsert_entity` + deferred `bulk_link`) instead
    of ~N single-row executes per unit. Same graph as the old per-row code;
    only creation order differs. Mirror of `_ingest_tldr`."""
    cache = project / ".tldr" / "cache" / "semantic" / "metadata.json"
    # Front-door no-op gate. `tldr` regenerates metadata.json only when source
    # actually changes, so an unchanged mtime guarantees this pass would
    # re-derive a byte-identical graph -- yet without a gate it still re-runs
    # every bulk upsert + link flush (thousands of DuckDB executes against the
    # big entity index: ~18s on a re-ingest of an unchanged tree). f3b7c9d
    # killed the *embed* re-stale tax via the updated_at predicate; this kills
    # the *write* tax. Gate on a dedicated `tldrmeta:<cache>` marker (the unit
    # paths are also tracked under their real names by the link flush, so the
    # shared key can't tell whether THIS pass has run). The recorded unit count
    # rides a sibling `tldrmeta_n:` marker so the no-op return keeps the
    # caller's `n == 0` source-chaining and the "ingested N" tally truthful.
    _gate_key = f"tldrmeta:{cache}"
    _count_key = f"tldrmeta_n:{cache}"
    try:
        _cache_mtime = cache.stat().st_mtime
    except OSError:
        _cache_mtime = None
    if pre_tracked is not None and _cache_mtime is not None:
        _prev = pre_tracked.get(_gate_key)
        if _prev is not None and abs(_prev - _cache_mtime) <= 1e-6:
            return int(pre_tracked.get(_count_key, 0))
    payload = json.loads(cache.read_text())
    units = payload.get("units") or []
    # The tldr cache indexes the whole tree; honor `.refmatrix_ignore` here too
    # (the tree-walk + semantic passes already filter, but this cache path
    # bypassed it and re-added ignored units — e.g. a vendored duplicate tree).
    units = [
        u for u in units
        if u.get("file") and not should_ignore(project / u["file"],
                                                 ignore_root or project)
    ]
    if not units:
        return 0

    # ---- Pass 1: scan units -> unique entities/concepts + planned links ----
    # dicts-as-ordered-sets so bulk ids line up with insertion order.
    file_rels: dict[str, None] = {}
    for u in units:
        rel = u.get("file")
        if rel:
            file_rels.setdefault(rel)

    # unit entity rows keyed by qname (last value wins — every field is
    # non-null so this matches the old per-row COALESCE-on-conflict merge).
    unit_rows: dict[str, tuple[str, str, dict]] = {}
    # concept (name -> description); first description wins per distinct name.
    concept_desc: dict[str, str] = {}
    # planned unit links: (linkage, concept_name, qname).
    unit_links: list[tuple[str, str, str]] = []
    # planned file imports: rel -> set of `import/<mod>` concept names.
    file_imports: dict[str, set[str]] = {}

    def _concept(name: str, desc: str) -> None:
        if name and name not in concept_desc:
            concept_desc[name] = desc

    unit_count = 0
    for u in units:
        qname = u.get("qualified_name")
        rel = u.get("file")
        bare = u.get("name")
        if not qname or not rel or not bare:
            continue

        ap = project / rel
        meta = {k: u[k] for k in _UNIT_META_FIELDS if u.get(k)}
        signature = (u.get("signature")
                     or f"{u.get('unit_type', 'symbol')} {bare} in {rel}")
        unit_rows[qname] = (str(ap), signature, meta)
        unit_count += 1

        _concept(bare, f"symbol '{bare}'")
        unit_links.append(("defines", bare, qname))

        utype = u.get("unit_type")
        if utype:
            kn = f"kind/{utype}"
            _concept(kn, f"unit_type '{utype}'")
            unit_links.append(("is_a", kn, qname))

        for callee in u.get("calls") or ():
            if not callee or callee in _CALLEE_BLOCKLIST:
                continue
            _concept(callee, f"symbol '{callee}'")
            unit_links.append(("calls", callee, qname))

        for caller in u.get("called_by") or ():
            if not caller or caller in _CALLEE_BLOCKLIST:
                continue
            _concept(caller, f"symbol '{caller}'")
            unit_links.append(("called_by", caller, qname))

        # dependencies: comma-separated module list. Aggregate to file-level
        # so a 50-function file with 5 imports doesn't make 250 link rows.
        deps = u.get("dependencies") or ""
        if deps and rel in file_rels:
            bucket = file_imports.setdefault(rel, set())
            for raw in deps.split(","):
                mod = raw.strip().split(".")[0]
                if mod:
                    mn = f"import/{mod}"
                    _concept(mn, f"module '{mod}'")
                    bucket.add(mn)

    # ---- Pass 2: bulk-create files, units, concepts ----
    file_rows = [("code", rel, str(project / rel), None, None)
                 for rel in file_rels]
    file_id_list = _bulk_upsert_chunked(s, file_rows)
    file_ids = dict(zip(file_rels, file_id_list))
    for rel in file_ids:
        ap = project / rel
        try:
            s.mark_tracked(str(ap), ap.stat().st_mtime)
        except OSError:
            pass

    qnames = list(unit_rows)
    # Precedence: an AUTHORED docstring outranks a generated body.
    #
    # The on-conflict clause is `tldr = COALESCE(excluded.tldr, entities.tldr)`,
    # so a non-null write always wins and pass ORDER silently decided which
    # body the embeddings were built from — a tldr-warm after ingest replaced
    # docstrings with generated summaries, an ingest after tldr-warm reversed
    # it, and nothing recorded which kind of body a row held.
    #
    # Passing None where a body already exists makes COALESCE preserve it, so
    # this pass GAP-FILLS: it supplies a body for units that have none and
    # never overwrites one that does. Order-independent by construction.
    _has_body = _entities_with_bodies(s, qnames)
    unit_entity_rows = [
        ("code", q, unit_rows[q][0],
         None if q in _has_body else unit_rows[q][1],
         unit_rows[q][2])
        for q in qnames
    ]
    unit_id_list = _bulk_upsert_chunked(s, unit_entity_rows)
    qname_to_eid = dict(zip(qnames, unit_id_list))

    concept_ids = _bulk_add_concepts(s, concept_desc.items())

    # Hand off the writer lock once entities exist, before the link flush.
    if yield_lock is not None:
        _yield_flush(s, yield_lock)

    # ---- Pass 3: bulk-create links (one deferred Arrow batch) ----
    with s.deferred_links():
        for linkage, cname, qname in unit_links:
            s.link(linkage, concept_ids[cname], qname_to_eid[qname])
        for rel, mods in file_imports.items():
            fid = file_ids[rel]
            for mn in mods:
                s.link("imports", concept_ids[mn], fid)

    # Stamp the no-op gate: next ingest over an unchanged metadata.json mtime
    # short-circuits at the top. Count rides alongside so the skip path can
    # return the right `n` without re-parsing the cache.
    if _cache_mtime is not None:
        s.mark_tracked(_gate_key, _cache_mtime)
        s.mark_tracked(_count_key, float(unit_count))
    return unit_count


# --- tldr -------------------------------------------------------------------


def _entities_with_bodies(s: Store, names: list[str], *,
                          kind: str = "code") -> set[str]:
    """Names in `names` whose entity already carries a non-empty `tldr`.

    Chunked: `names` is one entry per code unit and runs to the thousands on a
    real tree, which is past what a single bound IN-list wants to carry.
    """
    out: set[str] = set()
    if not names:
        return out
    con = s._connect()
    CHUNK = 900
    for i in range(0, len(names), CHUNK):
        batch = names[i:i + CHUNK]
        in_list = ",".join("?" * len(batch))
        try:
            rows = con.execute(
                f"SELECT name FROM entities WHERE partition_id = ? "
                f"AND kind = ? AND name IN ({in_list}) "
                f"AND coalesce(tldr, '') <> ''",
                [s._partition_id, kind, *batch],
            ).fetchall()
        except Exception:
            continue
        out.update(r[0] for r in rows)
    return out


def _bulk_upsert_chunked(s: Store, rows: list) -> list[int]:
    """Thin wrapper over `Store.bulk_upsert_entity`. (It historically chunked
    the id-lookup `IN`-list; bulk_upsert_entity now does a single Arrow-JOIN
    id-lookup that scales to any batch in one table scan, so chunking is no
    longer needed.) Returns ids in input order, [] for empty input."""
    return s.bulk_upsert_entity(rows) if rows else []


def _bulk_add_concepts(s: Store, named_descs) -> dict[str, int]:
    """Bulk equivalent of repeated `Store.add_concept` (and, since
    `add_namespaced_concept` is just `add_concept('ns/name', ...)`, of that
    too): upsert every canonical + variant concept in batched
    `bulk_upsert_entity` calls, wire the `same_as` variant links in one
    deferred-link flush, and return `{input_name: canonical_entity_id}`.

    `named_descs` is an iterable of `(name, description)` — first description
    wins per distinct name. Matches add_concept's per-row semantics exactly:
    the canonical row carries the supplied description; each variant row
    carries `alias of '<canonical>'`. Concept creation was the dominant cost
    in the tldr ingest profile (~56% of wall time via per-name upsert +
    variant expansion) — this collapses it to a handful of statements."""
    from refmatrix.store import _concept_variants
    seen: dict[str, str] = {}  # input name -> description (first wins)
    for nm, desc in named_descs:
        if nm and nm not in seen:
            seen[nm] = desc
    if not seen:
        return {}
    canon_of: dict[str, str] = {}
    variants_of: dict[str, list[str]] = {}
    desc_of: dict[str, str] = {}
    order: list[str] = []

    def _want(entity_name: str, desc: str) -> None:
        # First writer wins the description, mirroring upsert's COALESCE-on-
        # conflict when two source names canonicalize to the same entity.
        if entity_name not in desc_of:
            desc_of[entity_name] = desc
            order.append(entity_name)

    for name, desc in seen.items():
        canonical, variants = _concept_variants(name)
        canon_of[name] = canonical
        variants_of[name] = variants
        _want(canonical, desc)
        for v in variants:
            _want(v, f"alias of '{canonical}'")

    rows = [("concept", nm, None, None, {"description": desc_of[nm]})
            for nm in order]
    ids = _bulk_upsert_chunked(s, rows)
    id_by_name = {nm: i for nm, i in zip(order, ids)}

    with s.deferred_links():
        for name in seen:
            cid = id_by_name[canon_of[name]]
            for v in variants_of[name]:
                vid = id_by_name[v]
                if vid != cid:
                    s.link("same_as", vid, cid)
    return {name: id_by_name[canon_of[name]] for name in seen}


def _ingest_tldr(s: Store, project: Path, *, yield_lock=None,
                 yield_every: int = 200, ignore_root: "Path | None" = None) -> int:
    """Ingest llm-tldr's `call_graph.json` (edge list).

    Bulk path: one scan collects the unique files / functions / concepts and
    the planned links, then they're created in batched statements
    (`bulk_upsert_entity` + deferred `bulk_link`) instead of ~30 single-row
    DuckDB executes per edge. The per-edge path was the dominant ingest cost
    (profile: ~90% in `_duckdb.execute`, ~833k executes on a viascope warm) —
    the slow, RSS-elevated window that made the daemon a jetsam target. The
    produced graph is identical; only creation order differs (link existence
    is order-independent)."""
    cache = project / ".tldr" / "cache" / "call_graph.json"
    data = json.loads(cache.read_text())
    edges = data.get("edges", [])
    if not edges:
        return 0

    # ---- Pass 1: scan edges -> unique entities/concepts + planned links ----
    # dicts-as-ordered-sets so bulk ids line up with insertion order.
    file_rels: dict[str, None] = {}
    func_keys: dict[tuple[str, str], None] = {}
    concept_names: dict[str, None] = {}
    # (linkage, concept_name, (rel, fn)) — ids resolved after bulk create.
    link_plan: list[tuple[str, str, tuple[str, str]]] = []
    n = 0

    for e in edges:
        from_file = e.get("from_file") or ""
        from_func = e.get("from_func") or ""
        to_file = e.get("to_file") or ""
        to_func = e.get("to_func") or ""

        # Honor `.refmatrix_ignore` on the cache path too (see metadata ingest).
        if from_file and should_ignore(project / from_file, ignore_root or project):
            continue
        if to_file and should_ignore(project / to_file, ignore_root or project):
            continue

        if from_file:
            file_rels.setdefault(from_file)
        if to_file:
            file_rels.setdefault(to_file)

        if from_file and from_func:
            func_keys.setdefault((from_file, from_func))
            concept_names.setdefault(from_func)
            link_plan.append(("defines", from_func, (from_file, from_func)))
            n += 1

        if to_file and to_func:
            func_keys.setdefault((to_file, to_func))
            concept_names.setdefault(to_func)
            link_plan.append(("defines", to_func, (to_file, to_func)))
            n += 1

        if from_file and from_func and to_func:
            concept_names.setdefault(to_func)
            # function entity (from_file, from_func) 'calls' the to_func concept
            link_plan.append(("calls", to_func, (from_file, from_func)))
            if to_file and to_func:
                func_keys.setdefault((to_file, to_func))
                concept_names.setdefault(from_func)
                link_plan.append(
                    ("called_by", from_func, (to_file, to_func)))
            n += 1

    # ---- Pass 2: bulk-create file + function entities, then concepts ----
    file_rows = [("code", rel, str(project / rel), None, None)
                 for rel in file_rels]
    file_id_list = _bulk_upsert_chunked(s, file_rows)
    file_ids = dict(zip(file_rels, file_id_list))
    for rel in file_ids:
        ap = project / rel
        try:
            s.mark_tracked(str(ap), ap.stat().st_mtime)
        except OSError:
            pass

    func_rows = [
        ("code", f"{rel}::{fn}", str(project / rel),
         f"function {fn} in {rel}",
         {"file": rel, "func": fn, "kind": "function"})
        for (rel, fn) in func_keys
    ]
    func_id_list = _bulk_upsert_chunked(s, func_rows)
    func_ids = dict(zip(func_keys, func_id_list))

    concept_ids = _bulk_add_concepts(
        s, ((fn, f"function name '{fn}'") for fn in concept_names))

    # Hand off the writer lock once entities exist, before the link flush.
    if yield_lock is not None:
        _yield_flush(s, yield_lock)

    # ---- Pass 3: bulk-create links (one deferred Arrow batch) ----
    with s.deferred_links():
        for linkage, cname, fkey in link_plan:
            s.link(linkage, concept_ids[cname], func_ids[fkey])
    return n


# --- graphify (knowledge-graph JSON) ---------------------------------------


# Graphify edge `relation` → rmx linkage type. Verbs not listed here are
# auto-created via store.add_linkage_type() so custom graphify schemas still
# work — they just won't inherit any predefined inverse or weight semantics.
_GRAPHIFY_VERB_MAP = {
    "calls":                     "calls",
    "called_by":                 "called_by",
    "contains":                  "has-part",
    "inherits":                  "is_a",
    "implements":                "defines",
    "references":                "mentions",
    "uses":                      "depends-on",
    "cites":                     "related-to",
    "method":                    "has-part",
    "rationale_for":             "specifies",
    "conceptually_related_to":   "related-to",
    "semantically_similar_to":   "similar_to",
    "shares_data_with":          "shares_data_with",
}

# Graphify confidence labels → multiplier applied to edge weight. INFERRED
# and AMBIGUOUS edges are still ingested but down-weighted so the bitmap
# scorer can distinguish them from EXTRACTED ground-truth edges.
_GRAPHIFY_CONFIDENCE_W = {
    "EXTRACTED": 1.0,
    "INFERRED":  0.5,
    "AMBIGUOUS": 0.3,
}


def _graphify_kind(file_type: str | None) -> str:
    """Map graphify's file_type → rmx entity kind."""
    if file_type in ("doc", "web", "paper"):
        return "doc"
    return "code"


def _parse_source_line(loc: str | None) -> int | None:
    """Graphify writes line numbers as 'L<n>' or 'L<n>-<m>'. Pull the start."""
    if not loc or not loc.startswith("L"):
        return None
    try:
        return int(loc[1:].split("-", 1)[0])
    except ValueError:
        return None


def _ingest_graphify(s: Store, project: Path, *, pre_tracked=None) -> int:
    """Ingest a graphify knowledge graph (graphify-out/graph.json).

    Two-pass: nodes → entities + concept handles, then edges → linkages
    with file:line evidence. Returns the number of edges processed.
    """
    cache = project / "graphify-out" / "graph.json"
    if not cache.exists():
        return 0
    # Front-door no-op gate, same contract as `_ingest_tldr_metadata`: graph.json
    # is rewritten only when graphify re-runs, so an unchanged mtime means this
    # additive pass (per-row upsert_entity + add_concept + weighted_link +
    # add_evidence, ~18s on a re-ingest) would re-derive an identical subgraph.
    _gate_key = f"graphify:{cache}"
    _count_key = f"graphify_n:{cache}"
    try:
        _cache_mtime = cache.stat().st_mtime
    except OSError:
        _cache_mtime = None
    if pre_tracked is not None and _cache_mtime is not None:
        _prev = pre_tracked.get(_gate_key)
        if _prev is not None and abs(_prev - _cache_mtime) <= 1e-6:
            return int(pre_tracked.get(_count_key, 0))
    data = json.loads(cache.read_text())
    nodes = data.get("nodes") or []
    edges = data.get("links") or data.get("edges") or []
    if not nodes:
        return 0

    # Pass 1: register every node as both an entity (so it has a column id
    # for bitmap membership) and a concept (so it has a row id for the
    # source side of edges). Build id → (eid, cid) so pass 2 can resolve
    # both ends of each edge.
    nid_to_eid: dict[str, int] = {}
    nid_to_cid: dict[str, int] = {}
    for node in nodes:
        nid = node.get("id")
        if not nid:
            continue
        label = node.get("label") or nid
        src_file = node.get("source_file")
        meta: dict = {}
        for k in ("community", "file_type", "source_url",
                  "captured_at", "author", "contributor", "norm_label"):
            v = node.get(k)
            if v is not None:
                meta[k] = v
        eid = s.upsert_entity(
            kind=_graphify_kind(node.get("file_type")),
            name=f"graphify::{nid}",
            path=str(project / src_file) if src_file else None,
            tldr=label,
            meta=meta,
        )
        nid_to_eid[nid] = eid
        cid = s.add_concept(
            f"gf/{nid}",
            description=f"graphify node '{label}'",
        )
        nid_to_cid[nid] = cid

    # Track verbs we've already ensured to avoid per-edge linkage lookups.
    verbs_seen: set[str] = set()

    def ensure_verb(verb: str) -> None:
        if verb in verbs_seen:
            return
        try:
            s.get_linkage_id(verb)
        except KeyError:
            s.add_linkage_type(
                verb, directed=True,
                description=f"graphify relation '{verb}'",
            )
        verbs_seen.add(verb)

    # Pass 2: edges → linkages with weighted evidence.
    n = 0
    with s.deferred_links():
        for edge in edges:
            src = edge.get("source")
            tgt = edge.get("target")
            relation = edge.get("relation")
            if not src or not tgt or not relation:
                continue
            if src not in nid_to_cid or tgt not in nid_to_eid:
                continue
            verb = _GRAPHIFY_VERB_MAP.get(relation, relation)
            if verb is None:
                continue
            ensure_verb(verb)
            confidence = edge.get("confidence") or "EXTRACTED"
            cw = _GRAPHIFY_CONFIDENCE_W.get(confidence, 1.0)
            weight = float(edge.get("weight") or 1.0) * cw * float(
                edge.get("confidence_score") or 1.0
            )
            src_cid = nid_to_cid[src]
            tgt_eid = nid_to_eid[tgt]
            s.weighted_link(verb, src_cid, tgt_eid, weight=weight)
            s.add_evidence(
                verb, src_cid, tgt_eid,
                file=edge.get("source_file"),
                line=_parse_source_line(edge.get("source_location")),
                detail=edge.get("context") or f"graphify:{confidence}",
            )
            n += 1
    if _cache_mtime is not None:
        s.mark_tracked(_gate_key, _cache_mtime)
        s.mark_tracked(_count_key, float(n))
    return n


# --- tree -------------------------------------------------------------------


def _ingest_tree(s: Store, root: Path, *, ignore_root: "Path | None" = None,
                 yield_lock=None) -> int:
    """Walk the tree, batching entity upserts.

    `yield_lock` is the cooperative ingest's hook, passed on to the markdown GMD pass at the
    end (ch-bsd r1 #s1, ruling L112): the walk itself is batched and short, the GMD pass is
    not. The GMD pass picks its own per-doc cadence (`gmd_doc_yield_every`, ruling L114).

    Per-row upsert_entity was O(N) cursor + (pre-transaction-wrap) commit
    calls. Batching via bulk_upsert_entity reduces it to a handful of
    executemany batches, which under the outer ingest transaction land
    in one final WAL flush.
    """
    BATCH = 1000
    batch: list[tuple[str, str, str | None, str | None, dict | None]] = []
    track_payload: list[tuple[str, float]] = []

    def _flush() -> None:
        if not batch:
            return
        s.bulk_upsert_entity(batch)
        for tpath, tmtime in track_payload:
            s.mark_tracked(tpath, tmtime)
        batch.clear()
        track_payload.clear()

    n = 0
    for p in root.rglob("*"):
        if not p.is_file():
            continue
        if should_ignore(p, ignore_root or root):
            continue
        rel = p.relative_to(root).as_posix()
        ext = p.suffix.lower()
        # Markdown is routed to the GMD pass by `_ingest_markdown_gmd` below,
        # never registered here as a plain `doc` (see its docstring).
        if ext in GMD_EXTS:
            continue
        if ext in DOC_EXTS:
            kind = "doc"
        elif ext in CODE_EXTS:
            kind = "code"
        else:
            continue
        try:
            mtime = p.stat().st_mtime
        except OSError:
            continue
        batch.append((kind, rel, str(p), None, None))
        track_payload.append((str(p), mtime))
        n += 1
        if len(batch) >= BATCH:
            _flush()
    _flush()
    return n + _ingest_markdown_gmd(s, root, ignore_root=ignore_root, yield_lock=yield_lock)


def gmd_doc_yield_every() -> int:
    """THE GMD pass's lock-yield cadence, in DOCS: `RMX_INGEST_YIELD_EVERY`, default 1.

    One knob for both GMD routes (ch-bsd r2 #m1, ruling L114, 2026-11-14): the daemon's
    `ingest_gmd` job and the markdown pass inside a code+docs `ingest_path`. A GMD doc costs
    ~0.5 s; the code passes' `yield_every` (200, `RMX_INGEST_YIELD_EVERY_UNITS`) counts cheap
    per-file units, and inherited by the GMD pass it held the store lock up to 15.0 s (p95
    9.9 s) on 211 docs, against 5.4 s (p95 1.3 s) per doc, same total time (bsd probe)."""
    return max(1, int(os.environ.get("RMX_INGEST_YIELD_EVERY", "1") or "1"))


def gmd_pass_failure_message(result: dict, path) -> "str | None":
    """The one sentence for a failed markdown GMD pass, or None when it did not fail.

    `result` carries `entities`, `gmd_pass_failed` and `gmd_pass_error` (the daemon's
    `ingest_path` op result). The CLI renders it as its `Error:` line (exit 1) and the daemon's
    `ingest_path_start` job as its `error` (ch-bsd r2 #m2, ruling L114): one condition, one
    verdict and one wording on both routes.

    A pass that ran but SKIPPED files (task 31.1 R2 `#r2-ingest`, `plan-31 D11`): `result`'s
    `gmd_files_skipped` (`[path, error]` each) and `gmd_files_covered` (the files the pass was
    given) give the skip sentence instead: the rest of the batch landed, and the command still
    fails naming each file, the shape of a failed pass. Before 31.1 such a file (a non-UTF-8
    one) was skipped and said nowhere on `rmx ingest` (bug-258)."""
    failed = int(result.get("gmd_pass_failed") or 0)
    if not failed:
        skipped = [list(r) for r in (result.get("gmd_files_skipped") or [])]
        if not skipped:
            return None
        rest = max(0, int(result.get("gmd_files_covered") or 0) - len(skipped))
        named = " | ".join(f"{p}: {' '.join(str(e).split())}" for p, e in skipped)
        return (f"GMD pass skipped {len(skipped)} markdown file(s) under {path}: {named}; "
                f"the other {rest} were GMD-parsed. Fix the file(s) and re-run.")
    err = result.get("gmd_pass_error")
    why = " ".join(str(err).split()) if err else "cause in daemon.stderr.log"
    return (f"GMD pass failed ({why}): {failed} markdown file(s) under {path} were "
            f"registered as plain docs, not GMD-parsed; {result.get('entities', 0)} entities "
            f"ingested otherwise. Fix the file(s) and re-run.")


def _ingest_markdown_gmd(s: Store, root: Path, *, ignore_root: "Path | None" = None,
                         yield_lock=None) -> int:
    """THE code+docs routing of markdown to the GMD pass; returns the docs it
    ingested. Every markdown file under `root` that `should_ignore` keeps
    (judged against `ignore_root`, the project root) goes to ONE batched
    `ingest_gmd_paths` call, so cross-doc `[[doc-id#anchor]]` refs resolve
    within the run.

    WHY one routing (bug-241, 2026-11-14): it lived inside `_ingest_tree`, and
    `_ingest_path_inner` runs the tree pass only when no tldr cache answered.
    On a tree with `.tldr/cache/semantic/metadata.json` or `call_graph.json` --
    the live refmatrix tree -- no markdown was ever GMD-parsed by `rmx ingest`
    or `rmx reingest --force`: the rule docs stayed plain relpath rows with no
    anchors, and bug-216's repair-by-reingest was a no-op. `_ingest_tree` and
    `_ingest_path_inner` (when the tree pass did not run) both call this.

    Markdown goes to the GMD pass ALWAYS -- not just when it carries `gmd:`
    frontmatter. Registered as a plain `doc` it has NO body terms, so it is
    unretrievable by its own content at any k, and its `mark_tracked(mtime)`
    makes the sync mtime gate skip it forever afterwards; that pairing
    stranded 43-72% of the doc/memory entities in every store measured. The
    parser handles plain markdown (`lenient=True`); `_lenient_doc_id` derives a
    collision-free id from the path when there is no frontmatter.

    The plain-doc row named by a path's relpath (the old tree pass named it so,
    and the semantic pass re-makes it) is purged first, and ONLY that row
    (`Store.purge_legacy_relpath_doc`, the helper `sync._sync_one` calls too):
    until task 31.1 R6 (bug-264, 2026-11-27) this was `purge_path`, which took
    the doc-id row and every anchor with their inbound `rel:` edges on every
    re-ingest of an edited doc. A GMD pass that raises does not abort the ingest: its
    files are registered as plain docs, and the failure is printed and counted
    -- it is a memory path (CLAUDE.md #no-silent-failures).

    Cooperative (ch-bsd r1 #s1, ruling L112, 2026-11-14): `yield_lock` goes to
    `ingest_gmd_paths`, which yields every `gmd_doc_yield_every()` docs (per doc by default,
    ruling L114 -- never the caller's code-unit cadence) and every N node-ops inside a doc.
    On the daemon route the hook is `_CommitWindow.boundary`; without it the pass ran in ONE
    commit window holding the store lock throughout (733 docs in 1027.7 s measured on a
    repo-sized tree), the lock-holding wedge class of bug-085.

    Counted on the store (ch-bsd r1 #s2, ruling L112): a failed pass adds the files it covered
    to `s.gmd_pass_failures` and keeps its error in `s.gmd_pass_last_error`. The daemon's
    `ingest_path` op returns the delta (`gmd_pass_failed`), and the CLI turns it into an
    `Error:` line and a non-zero exit -- a stderr print alone reaches only `daemon.stderr.log`.
    """
    import sys as _sys
    judge = ignore_root or root
    gmd_paths: list[Path] = []
    for ext in sorted(GMD_EXTS):
        for p in sorted(root.rglob(f"*{ext}")):
            if not p.is_file() or should_ignore(p, judge):
                continue
            # Only the legacy relpath-named row (task 31.1 R6, bug-264): the GMD pass updates
            # the doc-id row and its anchors in place and removes what the edit dropped. Since
            # bug-334 (`markdown_doc_name`) the semantic pass writes onto the doc-id row, so the
            # relpath row exists only in a store synced before that fix. Same helper as
            # `sync._sync_one`.
            s.purge_legacy_relpath_doc(p.relative_to(root).as_posix(), str(p))
            gmd_paths.append(p)
    if not gmd_paths:
        return 0
    from refmatrix.ingest_gmd import ingest_gmd_paths
    try:
        st = ingest_gmd_paths(s, gmd_paths, lenient=True, project_root=root,
                              yield_lock=yield_lock, yield_every=gmd_doc_yield_every())
        # The rows the pass removed ride back on the store, as the failure
        # count does: the daemon's `ingest_path` op and the CLI's in-process
        # leg reset the list before the ingest and print it after (task 31.1
        # R6, ruling L305).
        s.gmd_anchors_removed = (list(getattr(s, "gmd_anchors_removed", []))
                                 + list(st.anchors_removed_names))
        # Files the pass refused per path (L322) ride back the same way and
        # are NOT raised here: a raise inside `ingest_path`'s transaction rolls
        # back the healthy docs and aborts the passes after this one (graphify,
        # the semantic pass; bsd-311r6 r1 M2, G1). The CLI's `_ingest` raises
        # them as an `Error:` line after the whole ingest committed, from the
        # daemon op's result or this attribute (L325 (3)).
        s.gmd_memory_ownership_refused = (
            list(getattr(s, "gmd_memory_ownership_refused", []))
            + [list(r) for r in st.memory_ownership_refused])
        # Files the pass's per-file guard skipped (task 31.1 R2 `#r2-ingest`, bug-258): a
        # refused frontmatter (`GmdFrontmatterError`) or a non-UTF-8 file. They were counted on
        # `st` and printed nowhere on this route. They ride back on the store beside the
        # failure count, `[path, error]` each, with the number of files this pass covered, so
        # `gmd_pass_failure_message` can say how many of the rest were GMD-parsed.
        skipped = [[str(p), e] for p, e in st.skipped_unparseable]
        s.gmd_files_skipped = list(getattr(s, "gmd_files_skipped", [])) + skipped
        s.gmd_files_covered = getattr(s, "gmd_files_covered", 0) + len(gmd_paths)
        # The pass's whole report rides back the same way (bsd-350 B1, 2026-12-08): the
        # fields above were picked one by one, and every counter not picked
        # (`commit_unresolved` among them) reached no `rmx ingest` output. The daemon's
        # `ingest_path` op and the CLI's in-process leg return it as `gmd_report`.
        s.gmd_reports = list(getattr(s, "gmd_reports", [])) + [st.report()]
    except Exception as exc:  # noqa: BLE001 — printed, counted, and the files kept
        print(f"rmx ingest: GMD pass failed ({type(exc).__name__}: {exc}); "
              f"registering {len(gmd_paths)} markdown file(s) as plain docs",
              file=_sys.stderr)
        s.gmd_pass_failures = getattr(s, "gmd_pass_failures", 0) + len(gmd_paths)
        s.gmd_pass_last_error = f"{type(exc).__name__}: {exc}"
        n = 0
        failed = 0
        for gp in gmd_paths:
            try:
                s.upsert_entity(kind="doc", name=gp.relative_to(root).as_posix(),
                                path=str(gp))
                s.mark_tracked(str(gp), gp.stat().st_mtime)
                n += 1
            except Exception as e2:  # noqa: BLE001 — counted and printed below
                failed += 1
                print(f"rmx ingest: could not register {gp}: {type(e2).__name__}: {e2}",
                      file=_sys.stderr)
        if failed:
            print(f"rmx ingest: {failed} markdown file(s) not registered at all",
                  file=_sys.stderr)
        return n
    return st.docs


# --- Python semantic enrichment --------------------------------------------

# crude stop-list to keep docstring-mined concepts useful
_DOCSTRING_STOP = {
    "the", "a", "an", "and", "or", "of", "to", "for", "in", "is", "are",
    "be", "this", "that", "it", "as", "on", "from", "with", "by", "if",
    "into", "out", "not", "but", "so", "we", "you", "i", "me", "my", "our",
    "use", "used", "uses", "using", "see", "also", "can", "may", "must",
    "will", "should", "would", "could", "args", "arg", "kwargs", "kwarg",
    "param", "params", "return", "returns", "raise", "raises", "yields",
    "yield", "note", "notes", "example", "examples", "default", "true", "false",
    "none", "self", "cls", "type", "types", "value", "values", "object", "objects",
}
_WORD_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]{2,}")

# Multi-word concept capture, borrowed from intropretor's CTST: its tree levels
# are whole WORDS and the eq-chain encodes word SEQUENCES, so a concept can be
# `shared model worker` rather than three unrelated tokens.
#
# The motivating measurement: file-level `co-occurs` pairs share only 5-11% of
# their `keyword/*` concepts (jaccard 0.08 for daemon.py<->embedder.py), and
# the overlap that does exist is contaminated with prose — `one`, `when`,
# `same`, `already`, `which`. Single words are the wrong granularity to
# associate over. A phrase is a far better discriminator: `model` and `worker`
# each appear all over the tree, `model_worker` does not.
# A phrase pair is emitted for every two content words within this many
# positions of each other. Measured on this corpus, dropping the contiguity
# requirement is by far the largest of the phrase normalizations: hapax rate
# 87.1% -> 82.8% on docstrings and 85.6% -> 81.6% on prose, with df>=3 keys up
# 56% and 38% respectively, for ~10% more distinct keys. Widening to 6 buys
# nothing further (hapax 82.8% -> 82.9%) while inflating the key space 12%,
# which is itself the evidence that the co-occurrence signal is local.
_PHRASE_WINDOW = 4

# Cap per unit. A 30-word docstring yields ~29 bigrams + ~28 trigrams, and
# emitting all of them across thousands of units would swamp the concept table
# with hapaxes that can never link anything to anything.
_MAX_PHRASES_PER_UNIT = 12

# A phrase never spans these: they end a clause, so the words on either side
# were never adjacent in meaning. Without this, "... the store. Returns a
# handle" yields `store_returns`, which is an artifact of formatting.
_CLAUSE_BREAK_RE = re.compile(r"[.;:,!?()\[\]{}\n\r|/\\\"'`]+|\s-\s|--+")


def phrases_enabled() -> bool:
    """Emit multi-word `phrase/*` concepts alongside `keyword/*` unigrams.

    OFF by default, and measurement says keep it that way. On MemAware
    Layer-A (1307 prose session docs, 90 questions, identical corpus, only
    this flag differing) phrases bought NOTHING and cost a little:

        surface   metric     unigram   +phrases
        context   hit@20       0.422      0.422
        context   hit@10       0.344      0.322
        scan      MRR          0.240      0.225
        scan      hit@5        0.300      0.278

    hit@20 is IDENTICAL on both surfaces, which is the whole story: a phrase
    key's constituent words are already `mentions` on the same node, so pairs
    cannot reach a document the unigrams missed. They only redistribute weight
    inside a candidate set that never grows -- and that redistribution is
    mildly harmful. The price was 13x the concept table (42k -> 549k) and 2.4x
    the ingest. See eval/memaware/REPORT.md.

    Kept behind the flag, not deleted, because the miner itself is sound and
    the A/B is worth being able to re-run (`eval/production/run.py --condition
    phrases` builds the code-corpus arm)."""
    return os.environ.get("RMX_INGEST_PHRASES", "0") not in (
        "0", "false", "False")


# Suffix families folded before a phrase key is built. Deliberately crude —
# a real stemmer is a dependency and a per-token cost on the ingest hot path,
# and measured on this corpus the whole family of normalizations is worth about
# one point of hapax rate. This one is the only variant that improves BOTH
# axes: fewer distinct phrases (19571 -> 19199) AND more that recur (df>=2
# 2173 -> 2321, df>=3 714 -> 779). Stripping stopwords instead RAISES the hapax
# rate (88.9% -> 90.7%) by inventing adjacencies across the words it removes.
_STEM_SUFFIXES = ("ingly", "edly", "ing", "ies", "ied", "es", "ed", "s")


def _stem(word: str) -> str:
    """Fold `loaded`/`loads`/`loading` onto one key.

    Guards on length so short words are never truncated into collisions
    (`is`, `was`, `des`), and restores the `y` that `-ies`/`-ied` replaced.
    """
    for suf in _STEM_SUFFIXES:
        if len(word) <= len(suf) + 3 or not word.endswith(suf):
            continue
        # A bare trailing `s` after s/u/i is part of the stem, not a plural.
        # Without this, `process` -> `proces` while `processes` -> `process`,
        # so the singular and plural SPLIT instead of merging — the exact
        # opposite of the point, on exactly the domain words that matter
        # (`process`, `status`, `analysis`).
        if suf == "s" and word[-2:-1] in ("s", "u", "i"):
            continue
        base = word[: -len(suf)]
        return base + "y" if suf in ("ies", "ied") else base
    return word


def text_phrases(
    doc: str,
    stop: "set[str] | frozenset[str] | None" = None,
    window: int = _PHRASE_WINDOW,
) -> "Counter[str]":
    """Co-occurring CONTENT-word pairs within a window, as sorted `a_b` keys.

    Not contiguous n-grams. `loads the sentence transformer model` and `the
    model, which is a sentence transformer` share no trigram in any order, but
    they share the pairs `load_model`, `model_transformer`, `sentence_
    transformer` -- the structural comparison, not the exact sequence. Keys are
    alphabetized so word order is not part of the identity either; that is a
    smaller win than dropping contiguity but a free one (see _PHRASE_WINDOW).

    Stopwords and clause punctuation BREAK a run rather than being skipped
    over: skipping would pair words that were never near each other in meaning.
    `stop` defaults to the docstring stoplist; prose callers pass their own so
    phrases and that corpus's unigrams agree on what counts as content.
    """
    stopset = _DOCSTRING_STOP if stop is None else stop
    out: "Counter[str]" = Counter()
    for segment in _CLAUSE_BREAK_RE.split(doc or ""):
        run: list[str] = []
        for m in _WORD_RE.finditer(segment):
            w = m.group(0).lower()
            if w in stopset or w.isdigit():
                run = []          # a stopword ENDS the run
                continue
            w = _stem(w)
            for prev in run[-(window - 1):]:
                if prev == w:     # a repeat is not a pair
                    continue
                a, b = (prev, w) if prev < w else (w, prev)
                out[f"{a}_{b}"] += 1
            run.append(w)
    return out


# The docstring pass's name for it, kept because that is the only corpus the
# unigram miner and this share a stoplist on.
_docstring_phrases = text_phrases


# Cap on a stored body. Docstrings are usually short; a module-level one can
# run long, and the embedder truncates at MAX_INPUT_CHARS anyway.
_MAX_TLDR_CHARS = 1500


def _bodies_enabled() -> bool:
    """Write docstrings as entity bodies? Default on.

    `RMX_INGEST_BODIES=0` exists for measurement, not for production: it makes
    the semantic pass build an otherwise IDENTICAL graph — same concepts, same
    mentions edges, same links — with the `tldr` write suppressed, so an A/B
    isolates the bodies alone. Without it the only available comparison is
    `ingest` vs `ingest --semantic`, and that is not an isolation: a plain
    ingest of Python extracts no concepts at all, so `content_rank` has no
    index and scores zero on everything. Comparing those two measures whether
    the store was indexed, not whether nodes could describe themselves.
    """
    return os.environ.get("RMX_INGEST_BODIES", "1") not in ("0", "false", "False")


def _docstring_body(node) -> str:
    """A node's docstring, whitespace-normalized and length-capped."""
    if not _bodies_enabled():
        return ""
    try:
        doc = ast.get_docstring(node)
    except Exception:
        return ""
    if not doc:
        return ""
    return " ".join(doc.split())[:_MAX_TLDR_CHARS]


def _unit_signature(node) -> str:
    """`def name(a, b=...)` / `class Name(Base)` — the shape of the unit,
    which a docstring often omits."""
    name = getattr(node, "name", "") or ""
    if isinstance(node, ast.ClassDef):
        bases = []
        for b in node.bases:
            try:
                bases.append(ast.unparse(b))
            except Exception:
                continue
        return f"class {name}({', '.join(bases)})" if bases else f"class {name}"
    try:
        args = ast.unparse(node.args)
    except Exception:
        args = ""
    kw = "async def" if isinstance(node, ast.AsyncFunctionDef) else "def"
    return f"{kw} {name}({args})"


def _ingest_python_semantics(s: Store, file_path: Path, project_root: Path) -> int:
    """Emit namespaced concepts so noise is filterable:
    - import/<module>  for ImportNode targets
    - keyword/<word>   for docstring keywords
    Function-name concepts (from the call graph) stay bare so they collide
    naturally with user concepts (which is the desired join behavior).
    Records linkage_evidence with file:line for explainability.

    Direct path: parses + writes against a real Store in one call. The
    parallel-parse path (`_build_python_semantic_record`) shares the same
    AST-walk body via `_python_semantic_emit_body`.
    """
    try:
        src = file_path.read_text(encoding="utf-8", errors="ignore")
        tree = ast.parse(src)
    except (SyntaxError, OSError):
        return 0
    rel = (
        file_path.relative_to(project_root).as_posix()
        if file_path.is_relative_to(project_root)
        else str(file_path)
    )
    return _python_semantic_emit_body(s, tree, rel, file_path)


def _build_python_semantic_record(
    file_path: Path,
    project_root: Path,
) -> "IngestRecord | None":
    """Pure-parse builder for a .py file -- worker-thread safe. Runs the same
    AST walk as `_ingest_python_semantics` against a RecordingStore so the
    applier can replay it in one bulk batch. Mirrors `_build_pseudo_record`."""
    from refmatrix.ingest_records import RecordingStore
    try:
        src = file_path.read_text(encoding="utf-8", errors="ignore")
        tree = ast.parse(src)
    except (SyntaxError, OSError):
        return None
    rel = (
        file_path.relative_to(project_root).as_posix()
        if file_path.is_relative_to(project_root)
        else str(file_path)
    )
    try:
        mtime: float | None = file_path.stat().st_mtime
    except OSError:
        mtime = None
    rb = RecordingStore(
        rel=rel, file_path=str(file_path), mtime=mtime, doc_kind="code",
    )
    _python_semantic_emit_body(rb, tree, rel, file_path)
    return rb.record


def _python_semantic_emit_body(s, tree, rel: str, file_path: Path) -> int:
    """Shared AST-walk body. `s` is a real Store (direct path) or a
    RecordingStore (parallel-parse path); both expose the same mutation
    surface (upsert_entity / add_namespaced_concept / add_evidence /
    bulk_link), so the walk is identical for either."""
    # Module docstring as the FILE's body. Without it a code entity describes
    # itself to every semantic consumer as its own path: measured on the dev
    # store, 695 code entities, 196 with a `tldr`, average length 9 characters
    # -- so the dense vector for `src/refmatrix/daemon.py` was the vector of
    # that string, and a cross-encoder asked to rank it scored the query
    # against a filename. The text was already parsed here and thrown away.
    _mod_doc = _docstring_body(tree)
    file_id = s.upsert_entity(kind="code", name=rel, path=str(file_path),
                              tldr=_mod_doc or None)
    s.add_linkage_type(
        "has-part", directed=True,
        description="container holds this unit (file -> function/class)")
    try:
        s.mark_tracked(str(file_path), file_path.stat().st_mtime)
    except OSError:
        pass
    n = 0
    # Buffer (linkage, concept_id, entity_id, weight) tuples so the entity_links
    # writes flush as one Arrow batch (DuckDB) or one executemany (SQLite).
    # Saves orders of magnitude on per-row binder overhead in large files.
    pending_links: list[tuple[str, int, int, float | None]] = []

    for node in ast.walk(tree):
        line = getattr(node, "lineno", None)
        if isinstance(node, ast.Import):
            for alias in node.names:
                mod = alias.name.split(".")[0]
                cid = s.add_namespaced_concept("import", mod,
                                               description=f"Python module '{mod}'")
                pending_links.append(("imports", cid, file_id, None))
                s.add_evidence("imports", cid, file_id, file=rel, line=line,
                               detail=f"import {alias.name}")
                n += 1
        elif isinstance(node, ast.ImportFrom):
            mod = (node.module or "").split(".")[0]
            if mod:
                cid = s.add_namespaced_concept("import", mod,
                                               description=f"Python module '{mod}'")
                pending_links.append(("imports", cid, file_id, None))
                s.add_evidence("imports", cid, file_id, file=rel, line=line,
                               detail=f"from {node.module} import ...")
                n += 1
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef,
                               ast.ClassDef)):
            doc = ast.get_docstring(node)
            if not doc:
                continue
            fname = f"{rel}::{node.name}"
            is_class = isinstance(node, ast.ClassDef)
            # `_UNIT_META_FIELDS` has always listed `docstring` and
            # `signature`, but only the external llm-tldr cache ever filled
            # them, so a natively-ingested store had neither. Both are in hand
            # right here.
            f_id = s.upsert_entity(
                kind="code", name=fname, path=str(file_path),
                tldr=_docstring_body(node) or None,
                meta={"file": rel, "func": node.name,
                      "kind": "class" if is_class else "function",
                      "signature": _unit_signature(node),
                      **({"docstring": doc[:_MAX_TLDR_CHARS]}
                         if _bodies_enabled() else {})},
            )
            # File CONTAINS unit, as a real edge.
            #
            # `file.py` and `file.py::fn` were related only by a `::` prefix in
            # the name — a convention, not something the graph could walk. That
            # left the file rung semantically empty: measured on the dev store,
            # all 22823 keyword `mentions` edges attach to UNITS and exactly
            # zero to files, so a file entity carried `imports` and nothing
            # else. Anything that lands on a file (STM refs are file paths, and
            # so are the `co-occurs` edges promoted from them) had no route to
            # the concepts describing it.
            #
            # `has-part` already exists and already means this: the graphify
            # extractor writes `gf/<file> -has-part-> graphify::<unit>`. Reuse
            # the verb rather than inventing a second containment relation.
            pending_links.append(("has-part", file_id, f_id, None))
            words = [
                w.lower() for w in _WORD_RE.findall(doc)
                if w.lower() not in _DOCSTRING_STOP and not w.isdigit()
            ]
            for word, count in Counter(words).items():
                cid = s.add_namespaced_concept("keyword", word,
                                               description=f"keyword '{word}'")
                pending_links.append(("mentions", cid, f_id, float(count)))
                s.add_evidence("mentions", cid, f_id, file=rel, line=line,
                               detail=f"docstring keyword (×{count})")
                n += 1
            if phrases_enabled():
                ranked = sorted(_docstring_phrases(doc).items(),
                                key=lambda kv: (-kv[1], kv[0]))
                for phrase, count in ranked[:_MAX_PHRASES_PER_UNIT]:
                    cid = s.add_namespaced_concept(
                        "phrase", phrase,
                        description=f"phrase '{phrase.replace(chr(95), chr(32))}'")
                    pending_links.append(("mentions", cid, f_id, float(count)))
                    n += 1
    if pending_links:
        s.bulk_link(pending_links)
    return n


# --- .pseudo pseudocode semantic enrichment --------------------------------

_PSEUDO_TYPE_RE = re.compile(r'^([A-Z][A-Za-z0-9]+):\s*(?:#.*)?$')
_PSEUDO_FUNC_RE = re.compile(
    r'^([a-z_][a-z0-9_]*)\s*\(([^)]*)\)(?:\s*->\s*(.+?))?\s*:\s*(?:#.*)?$'
)
_PSEUDO_FUNC_MULTILINE_RE = re.compile(r'^([a-z_][a-z0-9_]*)\s*\(')
_PSEUDO_FIELD_RE = re.compile(r'^\s+([a-z_][a-z0-9_]*)\s*:\s*(.+?)(?:\s*#.*)?$')
_PSEUDO_ENUM_VALUE_RE = re.compile(r'^\s+([A-Z][A-Z_0-9]+)(?:\s*=\s*.+)?\s*(?:#.*)?$')
_PSEUDO_IMPORT_RE = re.compile(r'^from\s+(\w+)\s+import\s+(.+)')
_PSEUDO_TYPE_REF_RE = re.compile(r'[A-Z][A-Za-z0-9]{2,}')
_PSEUDO_CALL_RE = re.compile(r'\b([a-z_][a-z0-9_]{2,})\s*\(')

_PSEUDO_BUILTIN_TYPES = frozenset({
    "None", "True", "False", "int", "int32", "int64", "uint32", "uint64",
    "float", "double", "string", "bool", "bytes", "UUID", "JSON",
    "list", "dict", "map", "set", "tuple", "optional",
})


def _build_pseudo_record(
    file_path: Path,
    project_root: Path,
) -> "IngestRecord | None":
    """Pure-parse builder for a .pseudo file -- worker-thread safe."""
    from refmatrix.ingest_records import RecordingStore
    try:
        lines = file_path.read_text(encoding="utf-8", errors="ignore").splitlines()
    except OSError:
        return None
    rel = (
        file_path.relative_to(project_root).as_posix()
        if file_path.is_relative_to(project_root)
        else str(file_path)
    )
    try:
        mtime: float | None = file_path.stat().st_mtime
    except OSError:
        mtime = None
    rb = RecordingStore(
        rel=rel, file_path=str(file_path), mtime=mtime, doc_kind="code",
    )
    _pseudo_emit_body(rb, lines, rel, file_path)
    return rb.record


# --- SQL / PL/pgSQL semantic enrichment ------------------------------------
#
# No stdlib AST for SQL, so this is a regex pass (like .pseudo). It graphs the
# high-value DDL structure: CREATE TABLE/VIEW/TYPE/TRIGGER/INDEX/SCHEMA and
# CREATE FUNCTION/PROCEDURE as `defines` edges, plus -- inside dollar-quoted
# PL/pgSQL bodies -- table references (FROM/JOIN/INTO/UPDATE -> `mentions`) and
# nested function calls (`calls`). Linkages reuse the existing vocab so the
# graph stays uniform with the Python/pseudo extractors.

_SQL_IDENT = r'(?:"[^"]+"|[A-Za-z_][A-Za-z0-9_$]*)'
_SQL_QNAME = rf'(?:{_SQL_IDENT}\s*\.\s*)*{_SQL_IDENT}'

_SQL_LINE_COMMENT_RE = re.compile(r'--[^\n]*')
_SQL_BLOCK_COMMENT_RE = re.compile(r'/\*.*?\*/', re.DOTALL)

_SQL_FUNC_RE = re.compile(
    rf'\bCREATE\s+(?:OR\s+REPLACE\s+)?(FUNCTION|PROCEDURE)\s+({_SQL_QNAME})\s*\(',
    re.IGNORECASE)
_SQL_TABLE_RE = re.compile(
    rf'\bCREATE\s+(?:(?:GLOBAL|LOCAL)\s+)?(?:(?:TEMP|TEMPORARY|UNLOGGED)\s+)?'
    rf'TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?({_SQL_QNAME})',
    re.IGNORECASE)
_SQL_VIEW_RE = re.compile(
    rf'\bCREATE\s+(?:OR\s+REPLACE\s+)?(?:MATERIALIZED\s+)?VIEW\s+'
    rf'(?:IF\s+NOT\s+EXISTS\s+)?({_SQL_QNAME})',
    re.IGNORECASE)
_SQL_TYPE_RE = re.compile(
    rf'\bCREATE\s+TYPE\s+({_SQL_QNAME})', re.IGNORECASE)
_SQL_TRIGGER_RE = re.compile(
    rf'\bCREATE\s+(?:OR\s+REPLACE\s+)?(?:CONSTRAINT\s+)?TRIGGER\s+({_SQL_QNAME})',
    re.IGNORECASE)
_SQL_INDEX_RE = re.compile(
    rf'\bCREATE\s+(?:UNIQUE\s+)?INDEX\s+(?:CONCURRENTLY\s+)?'
    rf'(?:IF\s+NOT\s+EXISTS\s+)?({_SQL_QNAME})',
    re.IGNORECASE)
_SQL_SCHEMA_RE = re.compile(
    rf'\bCREATE\s+SCHEMA\s+(?:IF\s+NOT\s+EXISTS\s+)?(?:AUTHORIZATION\s+)?({_SQL_IDENT})',
    re.IGNORECASE)

# (object-kind label, regex). Functions/procedures handled separately so their
# bodies can be scanned for references + calls.
_SQL_OBJECT_RES = (
    ("table", _SQL_TABLE_RE),
    ("view", _SQL_VIEW_RE),
    ("type", _SQL_TYPE_RE),
    ("trigger", _SQL_TRIGGER_RE),
    ("index", _SQL_INDEX_RE),
    ("schema", _SQL_SCHEMA_RE),
)

# Dollar-quoted body: $$ ... $$ or $tag$ ... $tag$ (backref pins the tag).
_SQL_DOLLAR_BODY_RE = re.compile(r'(\$[A-Za-z0-9_]*\$)(.*?)\1', re.DOTALL)
# Table references inside a body.
_SQL_REF_RE = re.compile(
    rf'\b(?:FROM|JOIN|INTO|UPDATE)\s+(?:ONLY\s+)?({_SQL_QNAME})', re.IGNORECASE)
# Function calls: identifier immediately followed by '('.
_SQL_CALL_RE = re.compile(r'\b([A-Za-z_][A-Za-z0-9_]{2,})\s*\(')

# Keywords / builtins that read as calls or table refs but are noise.
_SQL_STOP = frozenset({
    "select", "from", "where", "join", "inner", "outer", "left", "right",
    "full", "cross", "on", "using", "group", "order", "having", "limit",
    "offset", "union", "all", "into", "values", "insert", "update", "delete",
    "set", "and", "or", "not", "is", "null", "as", "by", "with", "lateral",
    "case", "when", "then", "else", "end", "if", "elsif", "elseif", "loop",
    "while", "for", "foreach", "return", "returns", "begin", "declare",
    "exception", "raise", "perform", "execute", "create", "table", "view",
    "function", "procedure", "trigger", "index", "type", "schema", "exists",
    "distinct", "asc", "desc", "only",
    # DDL / constraint keywords — appear at file scope (esp. CHECK(...)) and
    # would otherwise read as calls once the top-level scan looks outside
    # function bodies.
    "alter", "add", "constraint", "check", "references", "foreign", "primary",
    "unique", "key", "default", "column", "do", "drop", "grant", "revoke",
    "comment", "rename", "sequence", "materialized", "refresh", "truncate",
    "copy", "analyze", "owner", "to", "tablespace", "cascade", "restrict",
    "returning", "conflict", "nothing", "do_nothing", "generated", "always",
    # common builtin functions
    "count", "sum", "avg", "min", "max", "coalesce", "nullif", "cast",
    "array", "row", "over", "partition", "between", "like", "ilike", "abs",
    "now", "extract", "to_char", "to_date", "to_timestamp", "length", "lower",
    "upper", "trim", "concat", "nextval", "currval", "setval", "substring",
    "position", "replace", "split_part", "format", "round", "floor", "ceil",
    "greatest", "least", "jsonb_build_object", "json_build_object", "unnest",
})


def _sql_norm_name(raw: str) -> str:
    """Strip schema-qualification + quotes; return the leaf identifier."""
    leaf = raw.split(".")[-1].strip()
    if len(leaf) >= 2 and leaf.startswith('"') and leaf.endswith('"'):
        leaf = leaf[1:-1]
    return leaf


def _sql_blank_comments(text: str) -> str:
    """Replace comment spans with same-length whitespace (newlines preserved)
    so byte offsets still map to the right source line."""
    def blank(m: "re.Match") -> str:
        return re.sub(r'[^\n]', ' ', m.group(0))
    text = _SQL_BLOCK_COMMENT_RE.sub(blank, text)
    text = _SQL_LINE_COMMENT_RE.sub(blank, text)
    return text


def _ingest_sql_semantics(s: Store, file_path: Path, project_root: Path) -> int:
    """Direct-path SQL extractor. Shares its body with the parallel-parse path
    (`_build_sql_record`) via `_sql_emit_body`."""
    try:
        text = file_path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return 0
    rel = (
        file_path.relative_to(project_root).as_posix()
        if file_path.is_relative_to(project_root)
        else str(file_path)
    )
    return _sql_emit_body(s, text, rel, file_path)


def _sql_emit_body(s, text: str, rel: str, file_path: Path) -> int:
    file_id = s.upsert_entity(kind="code", name=rel, path=str(file_path))
    try:
        s.mark_tracked(str(file_path), file_path.stat().st_mtime)
    except OSError:
        pass
    n = 0
    concept_cache: dict[str, object] = {}

    def get_concept(name: str):
        key = name.lower()
        if key in concept_cache:
            return concept_cache[key]
        cid = s.add_concept(name, description=f"sql symbol '{name}'")
        concept_cache[key] = cid
        return cid

    # Blank comments so CREATE matches don't fire inside comments, and so
    # offsets still map to lines (blanking preserves length + newlines).
    blanked = _sql_blank_comments(text)

    def line_of(pos: int) -> int:
        return blanked.count("\n", 0, pos) + 1

    # 1) Plain object definitions (table/view/type/trigger/index/schema).
    for okind, rx in _SQL_OBJECT_RES:
        for m in rx.finditer(blanked):
            name = _sql_norm_name(m.group(1))
            if not name:
                continue
            lineno = line_of(m.start())
            qname = f"{rel}::{name}"
            eid = s.upsert_entity(
                kind="code", name=qname, path=str(file_path),
                meta={"file": rel, "func": name, "kind": okind, "line": lineno},
            )
            cid = get_concept(name)
            s.link("defines", cid, eid)
            s.add_evidence("defines", cid, eid, file=rel, line=lineno,
                           detail=f"{okind} {name}")
            n += 1

    # 2) Functions / procedures — define + scan dollar-quoted body.
    func_matches = list(_SQL_FUNC_RE.finditer(blanked))
    func_regions: list = []   # (start, end) spans of CREATE FUNCTION header+body
    for idx, m in enumerate(func_matches):
        subtype = m.group(1).lower()   # function | procedure
        name = _sql_norm_name(m.group(2))
        if not name:
            continue
        lineno = line_of(m.start())
        qname = f"{rel}::{name}"
        eid = s.upsert_entity(
            kind="code", name=qname, path=str(file_path),
            meta={"file": rel, "func": name, "kind": subtype, "line": lineno},
        )
        cid = get_concept(name)
        s.link("defines", cid, eid)
        s.add_evidence("defines", cid, eid, file=rel, line=lineno,
                       detail=f"{subtype} {name}")
        n += 1

        # Body = first dollar-quoted block between this CREATE and the next,
        # read from the ORIGINAL text so content survives (offsets align with
        # `blanked` since blanking preserves length).
        end_bound = (func_matches[idx + 1].start()
                     if idx + 1 < len(func_matches) else len(text))
        body_m = _SQL_DOLLAR_BODY_RE.search(text, m.start(), end_bound)
        # Record this function's full span (header + body) so the top-level
        # call scan below excises it: a CREATE header's own signature must not
        # read as a call, and in-body calls are already emitted here.
        func_regions.append((m.start(),
                             body_m.end(2) if body_m else end_bound))
        if body_m is None:
            continue
        body = _sql_blank_comments(body_m.group(2))
        body_line0 = text.count("\n", 0, body_m.start(2)) + 1
        nm_lower = name.lower()

        seen_refs: set[str] = set()
        for rm in _SQL_REF_RE.finditer(body):
            ref = _sql_norm_name(rm.group(1))
            rl = ref.lower()
            if not ref or rl in _SQL_STOP or rl == nm_lower or rl in seen_refs:
                continue
            seen_refs.add(rl)
            rc = get_concept(ref)
            s.link("mentions", rc, eid)
            s.add_evidence("mentions", rc, eid, file=rel,
                           line=body_line0 + body.count("\n", 0, rm.start()),
                           detail=f"references {ref}")
            n += 1

        seen_calls: set[str] = set()
        for cm in _SQL_CALL_RE.finditer(body):
            callee = cm.group(1)
            cl = callee.lower()
            if cl in _SQL_STOP or cl == nm_lower or cl in seen_calls:
                continue
            seen_calls.add(cl)
            cc = get_concept(callee)
            s.link("calls", cc, eid)
            n += 1

    # 3) Top-level call sites — calls that live OUTSIDE any function body:
    # CHECK constraints, DO blocks, maintenance statements, materialize SQL,
    # `EXECUTE format(...)` at file scope. The per-function scan above only sees
    # inside dollar-quoted bodies, so these were silently dropped — a caller
    # census that read as complete but was a fraction of reality. Excise the
    # function regions (header + body, already scanned) and attribute the
    # remaining call sites to the FILE entity, so the callee gains a caller
    # edge with file:line evidence.
    toplevel = list(blanked)
    for a, b in func_regions:
        for k in range(a, min(b, len(toplevel))):
            if toplevel[k] != "\n":
                toplevel[k] = " "
    top_text = "".join(toplevel)
    seen_top: set[str] = set()
    for cm in _SQL_CALL_RE.finditer(top_text):
        callee = cm.group(1)
        cl = callee.lower()
        if cl in _SQL_STOP or cl in seen_top:
            continue
        seen_top.add(cl)
        cc = get_concept(callee)
        s.link("calls", cc, file_id)
        s.add_evidence("calls", cc, file_id, file=rel, line=line_of(cm.start()),
                       detail=f"top-level call {callee}")
        n += 1

    return n


def _build_sql_record(
    file_path: Path, project_root: Path,
) -> "IngestRecord | None":
    """Pure-parse builder for a .sql file -- worker-thread safe."""
    from refmatrix.ingest_records import RecordingStore
    try:
        text = file_path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return None
    rel = (
        file_path.relative_to(project_root).as_posix()
        if file_path.is_relative_to(project_root)
        else str(file_path)
    )
    try:
        mtime: float | None = file_path.stat().st_mtime
    except OSError:
        mtime = None
    rb = RecordingStore(
        rel=rel, file_path=str(file_path), mtime=mtime, doc_kind="code",
    )
    _sql_emit_body(rb, text, rel, file_path)
    return rb.record


def _ingest_pseudo_semantics(s: Store, file_path: Path, project_root: Path) -> int:
    """Extract types, enums, functions, and cross-references from .pseudo files.

    Delegates to _pseudo_emit_body so the same body runs against either a
    real Store (direct path) or a RecordingStore (parallel-parse path)."""
    try:
        lines = file_path.read_text(encoding="utf-8", errors="ignore").splitlines()
    except OSError:
        return 0
    rel = (
        file_path.relative_to(project_root).as_posix()
        if file_path.is_relative_to(project_root)
        else str(file_path)
    )
    return _pseudo_emit_body(s, lines, rel, file_path)


def _pseudo_emit_body(
    s, lines: list[str], rel: str, file_path: Path,
) -> int:
    file_id = s.upsert_entity(kind="code", name=rel, path=str(file_path))
    try:
        s.mark_tracked(str(file_path), file_path.stat().st_mtime)
    except OSError:
        pass
    n = 0

    STATE_TOP, STATE_TYPE, STATE_ENUM, STATE_FUNC = range(4)
    state = STATE_TOP
    cur_eid: int | None = None
    cur_name: str | None = None

    concept_cache: dict[str, int] = {}

    def get_concept(name: str) -> int:
        if name in concept_cache:
            return concept_cache[name]
        cid = s.add_concept(name, description=f"pseudo symbol '{name}'")
        concept_cache[name] = cid
        return cid

    def extract_type_refs(annotation: str) -> list[str]:
        return [
            t for t in _PSEUDO_TYPE_REF_RE.findall(annotation)
            if t not in _PSEUDO_BUILTIN_TYPES
        ]

    for lineno, line in enumerate(lines, 1):
        stripped = line.strip()
        if not stripped or stripped.startswith('#') or stripped.startswith('//'):
            continue

        indent = len(line) - len(line.lstrip())

        # Top-level definitions (col 0)
        if indent == 0:
            # Import statement
            m = _PSEUDO_IMPORT_RE.match(line)
            if m:
                mod = m.group(1)
                cid = s.add_namespaced_concept(
                    "import", mod, description=f"pseudo module '{mod}'")
                s.link("imports", cid, file_id)
                s.add_evidence("imports", cid, file_id, file=rel, line=lineno,
                               detail=f"from {mod} import {m.group(2).strip()}")
                n += 1
                state = STATE_TOP
                continue

            # Type/struct/enum definition
            m = _PSEUDO_TYPE_RE.match(line)
            if m:
                name = m.group(1)
                qname = f"{rel}::{name}"
                cur_eid = s.upsert_entity(
                    kind="code", name=qname, path=str(file_path),
                    meta={"file": rel, "func": name, "kind": "type", "line": lineno},
                )
                cur_name = name
                cid = get_concept(name)
                s.link("defines", cid, cur_eid)
                s.add_evidence("defines", cid, cur_eid, file=rel, line=lineno,
                               detail=f"type {name}")
                n += 1
                state = STATE_TYPE
                continue

            # Function definition
            m = _PSEUDO_FUNC_RE.match(line)
            if not m:
                m = _PSEUDO_FUNC_MULTILINE_RE.match(line)
            if m:
                name = m.group(1)
                qname = f"{rel}::{name}"
                cur_eid = s.upsert_entity(
                    kind="code", name=qname, path=str(file_path),
                    meta={"file": rel, "func": name, "kind": "function", "line": lineno},
                )
                cur_name = name
                cid = get_concept(name)
                s.link("defines", cid, cur_eid)
                s.add_evidence("defines", cid, cur_eid, file=rel, line=lineno,
                               detail=f"function {name}")
                n += 1
                # Extract type refs from params and return type
                if hasattr(m, 'group') and m.lastindex and m.lastindex >= 2:
                    params = m.group(2) or ""
                    ret = m.group(3) if m.lastindex >= 3 else None
                    for tref in extract_type_refs(params):
                        tc = get_concept(tref)
                        s.link("mentions", tc, cur_eid)
                        n += 1
                    if ret:
                        for tref in extract_type_refs(ret):
                            tc = get_concept(tref)
                            s.link("mentions", tc, cur_eid)
                            n += 1
                state = STATE_FUNC
                continue

            # Anything else at col 0 resets state
            state = STATE_TOP
            cur_eid = None
            continue

        # Indented lines — context-dependent
        if cur_eid is None:
            continue

        if state == STATE_TYPE:
            # Check if this is actually an enum
            if _PSEUDO_ENUM_VALUE_RE.match(line):
                state = STATE_ENUM
                continue
            # Field: extract type references
            m = _PSEUDO_FIELD_RE.match(line)
            if m:
                annotation = m.group(2)
                for tref in extract_type_refs(annotation):
                    tc = get_concept(tref)
                    s.link("mentions", tc, cur_eid)
                    s.add_evidence("mentions", tc, cur_eid, file=rel, line=lineno,
                                   detail=f"field type ref {tref}")
                    n += 1

        elif state == STATE_ENUM:
            pass  # enum values don't generate linkages

        elif state == STATE_FUNC:
            # Scan for function calls
            for call_match in _PSEUDO_CALL_RE.finditer(line):
                callee = call_match.group(1)
                if callee == cur_name:
                    continue
                cc = get_concept(callee)
                s.link("calls", cc, cur_eid)
                n += 1
            # Scan for type references
            for tref in extract_type_refs(line):
                tc = get_concept(tref)
                s.link("mentions", tc, cur_eid)
                n += 1

    return n


# --- ADR markdown semantic enrichment --------------------------------------

_ADR_FILENAME_RE = re.compile(r'^(\d{4})-.*\.md$')
_ADR_HEADER_FIELD_RE = re.compile(
    r'^\*{0,2}([A-Z][A-Za-z-]+):\*{0,2}\s*(.+?)\s*$'
)
_ADR_REF_RE = re.compile(r'\bADR-(\d{4})\b')
_ADR_CLASS_RE = re.compile(
    r'^(?:(?:class|enum|struct|interface)\s+)?([A-Z][A-Za-z0-9_]+)\s*(?:(?:\(|extends\s+)([A-Za-z0-9_,\s]+)\)?)?\s*:\s*(?:#.*)?$'
)
_ADR_TREE_CHILD_RE = re.compile(
    r'^\s*[+\-|]+--\s*([A-Z][A-Za-z0-9_]+)'
    r'(?:\s*\(([A-Za-z0-9_,\s]+)\))?'
)
_ADR_METHOD_RE = re.compile(
    r'^\s+([a-z_][a-z0-9_]*)\s*\(([^)]*)\)\s*(?:->\s*([^#]+?))?\s*(?:#.*)?$'
)
_ADR_GOVERNS_TOKEN_RE = re.compile(r'\b([A-Z][A-Za-z0-9_]{2,})\b')

_ADR_STATUS_WEIGHT = {
    "Accepted": 1.0,
    "Proposed": 0.3,
    "Draft": 0.2,
    "Superseded": 0.0,
    "Deprecated": 0.0,
    "Rejected": 0.0,
}


def _adr_authority() -> float:
    """Source-authority multiplier for STRUCTURAL edges emitted by ADRs
    (defines / is_a / related-to). An accepted ADR's assertion is a
    decision, not a co-mention, and should outrank baseline references in
    every weight-ordered surface. Applies ONLY to structural verbs —
    `mentions` weight is read as term frequency by content_rank's BM25
    and must never carry a magic multiplier. Composes with the status
    weight (Accepted 1.0 x authority; Proposed 0.3 x authority)."""
    try:
        return float(os.environ.get("RMX_ADR_AUTHORITY", "3.0") or "3.0")
    except ValueError:
        return 3.0


def adr_doc_ids(s: Store, files: "Iterable[tuple[Path, str]]") -> "dict[str, int]":
    """ADR number -> the live doc row of its file: THE lookup `rmx ingest` and `rmx sync`
    share (bsd-331 B1: sync's own builder found an ADR only by a relpath-named row or
    `name LIKE '%/adr/%'`, which a GMD ADR's id row matches neither, so a sync of a citer
    unlinked its ADR cross-reference).

    `files` (`(path, rel)` of the ADR files this run touches or walks): each by the name the
    GMD pass gives its doc (`markdown_doc_name`); a row is made only when that pass made none
    (green-331 A2: a relpath twin here was tombstoned by the next ingest). Every other ADR of
    the partition: its doc-level row found by PATH (`_is_adr_file`), a GMD row before any
    other, never a `::` sub-row."""
    out: dict[str, int] = {}
    for p, rel in files:
        num = _is_adr_file(p)
        if num is None:
            continue
        try:
            doc_name = markdown_doc_name(
                p.read_text(encoding="utf-8", errors="ignore").splitlines(), rel)
        except OSError:
            doc_name = rel
        found = s.get_entity("doc", doc_name)
        out[num] = found.id if found is not None else s.upsert_entity(
            kind="doc", name=doc_name, path=str(p), meta={"adr_number": num})
    best: dict[str, tuple[int, int]] = {}
    for eid, name, epath, meta in s._connect().execute(
            "SELECT id, name, path, meta FROM entities "
            "WHERE partition_id = ? AND kind = 'doc' AND path IS NOT NULL",
            (s.partition_id,)).fetchall():
        if "::" in name:
            continue
        num = _is_adr_file(Path(epath))
        if num is None or num in out:
            continue
        rank = 0 if meta and '"gmd_version"' in meta else 1
        if num not in best or (rank, eid) < best[num]:
            best[num] = (rank, int(eid))
    out.update({n: v[1] for n, v in best.items()})
    return out


def _is_adr_file(p: Path) -> str | None:
    """Return zero-padded ADR number if p looks like an ADR markdown, else None."""
    if p.suffix.lower() != ".md":
        return None
    if not any(part.lower() == "adr" for part in p.parts):
        return None
    m = _ADR_FILENAME_RE.match(p.name)
    return m.group(1) if m else None


def _parse_adr_header(lines: list[str]) -> dict[str, str]:
    """Pull YAML-ish header fields from the top of an ADR.

    Stops at the first ## section heading. Tolerates a leading '# Title' line
    and blank lines. Continuation lines (indented under a field) are joined
    with a space so multi-line Governs/Cross-references survive.
    """
    header: dict[str, str] = {}
    last_key: str | None = None
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("## "):
            break
        if not stripped:
            last_key = None
            continue
        if stripped.startswith("# ") and last_key is None:
            continue
        m = _ADR_HEADER_FIELD_RE.match(stripped)
        if m:
            last_key = m.group(1)
            assert last_key is not None  # group 1 is non-optional in the pattern
            header[last_key] = m.group(2).strip()
        elif last_key and (line.startswith(" ") or line.startswith("\t")):
            header[last_key] = (header[last_key] + " " + stripped).strip()
        else:
            last_key = None
    return header


def _build_adr_record(
    file_path: Path,
    project_root: Path,
    adr_num_to_eid: dict[str, int],
) -> "IngestRecord | None":
    """Pure-parse builder for an ADR markdown file. Returns a record that
    apply_record materializes against the real Store. Mirrors the legacy
    _ingest_adr_semantics logic but writes through a RecordingStore so
    workers can parse in parallel without touching the catalog.
    """
    from refmatrix.ingest_records import RecordingStore
    adr_num = _is_adr_file(file_path)
    if adr_num is None or adr_num not in adr_num_to_eid:
        return None
    try:
        text = file_path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return None
    lines = text.splitlines()
    rel = (
        file_path.relative_to(project_root).as_posix()
        if file_path.is_relative_to(project_root)
        else str(file_path)
    )
    try:
        mtime: float | None = file_path.stat().st_mtime
    except OSError:
        mtime = None
    header = _parse_adr_header(lines)
    status_raw = header.get("Status", "Proposed")
    status = status_raw.split()[0] if status_raw else "Proposed"
    weight = _ADR_STATUS_WEIGHT.get(status, 0.3)
    if weight == 0.0:
        return None

    # The record writes onto the GMD pass's doc, by its name (green-331 A2, as bug-334 did for
    # the markdown pass), and sets no meta: `{"adr_number"}` over the GMD row's meta was a
    # change on every apply. Its evidence stays keyed by the relpath.
    doc_name = markdown_doc_name(lines, rel)
    rb = RecordingStore(
        rel=doc_name, file_path=str(file_path), mtime=mtime, doc_kind="doc",
    )
    if doc_name != rel:
        rb.record.evidence_file = rel
    adr_eid = rb.upsert_entity(kind="doc", name=doc_name, path=str(file_path))

    concept_cache: dict[str, str] = {}

    def get_concept(name: str) -> str:
        if name in concept_cache:
            return concept_cache[name]
        cid = rb.add_concept(name, description=f"symbol '{name}'")
        concept_cache[name] = cid
        return cid

    _adr_emit_body(
        rb, lines, text, rel, file_path, adr_num, adr_eid,
        adr_num_to_eid, weight, get_concept,
    )
    return rb.record


def _ingest_adr_semantics(
    s: Store,
    file_path: Path,
    project_root: Path,
    adr_num_to_eid: dict[str, int],
) -> int:
    """Compatibility wrapper around _build_adr_record + apply_record so
    direct callers (sync.py, tests) keep working. The parallel ingest
    path bypasses this and calls the builder directly."""
    from refmatrix.ingest_records import apply_record
    rec = _build_adr_record(file_path, project_root, adr_num_to_eid)
    if rec is None:
        return 0
    return apply_record(s, rec, adr_num_to_eid=adr_num_to_eid)


def _adr_emit_body(
    s,
    lines: list[str],
    text: str,
    rel: str,
    file_path: Path,
    adr_num: str,
    adr_eid,
    adr_num_to_eid: dict[str, int],
    weight: float,
    get_concept,
) -> int:
    """Body extraction shared between the legacy single-call path and the
    record-builder. `s` is either a real Store or a RecordingStore; this
    fn never branches on the type."""
    header = _parse_adr_header(lines)
    n = 0
    # Structural-edge weight: status x authority. `weight` (status only)
    # stays on the mentions/tf channel below.
    sw = weight * _adr_authority()

    # Governs line → mentions linkage on CamelCase tokens
    governs = header.get("Governs", "")
    for tok in _ADR_GOVERNS_TOKEN_RE.findall(governs):
        if tok in _PSEUDO_BUILTIN_TYPES:
            continue
        cid = get_concept(tok)
        s.weighted_link("mentions", cid, adr_eid, weight=weight)
        s.add_evidence("mentions", cid, adr_eid, file=rel, line=1,
                       detail=f"Governs: {tok}")
        n += 1

    # Cross-references → related_to via adr/NNNN namespaced concept hub
    seen_refs: set[str] = set()
    for m in _ADR_REF_RE.finditer(text):
        ref_num = m.group(1)
        if ref_num == adr_num or ref_num in seen_refs:
            continue
        seen_refs.add(ref_num)
        if hasattr(s, "register_ref_resolve"):
            if ref_num not in adr_num_to_eid:
                continue
            target_eid = f"@adr:{ref_num}"
        else:
            target_eid = adr_num_to_eid.get(ref_num)
            if target_eid is None:
                continue
        ref_concept = s.add_namespaced_concept(
            "adr", ref_num, description=f"ADR-{ref_num}"
        )
        s.link("related-to", ref_concept, adr_eid, weight=sw)
        s.link("related-to", ref_concept, target_eid, weight=sw)
        s.add_evidence("related-to", ref_concept, adr_eid,
                       file=rel, detail=f"references ADR-{ref_num}")
        n += 1

    # Class / struct specs + subclass trees
    in_fence = False
    cur_class_eid: int | None = None
    cur_class_name: str | None = None
    class_block_indent: int = -1

    for lineno, line in enumerate(lines, 1):
        stripped = line.strip()

        if stripped.startswith("```"):
            in_fence = not in_fence
            cur_class_eid = None
            cur_class_name = None
            class_block_indent = -1
            continue

        if not stripped:
            continue

        if not in_fence and stripped.startswith("#"):
            cur_class_eid = None
            cur_class_name = None
            class_block_indent = -1
            continue

        indent = len(line) - len(line.lstrip())

        # Subclass tree line e.g. "+-- AnnotatedZone(Zone)"
        tm = _ADR_TREE_CHILD_RE.match(line)
        if tm:
            child = tm.group(1)
            parents_str = tm.group(2) or ""
            child_qname = f"{rel}::{child}"
            child_eid = s.upsert_entity(
                kind="doc", name=child_qname, path=str(file_path),
                meta={"file": rel, "func": child, "kind": "class",
                      "adr": adr_num, "line": lineno},
            )
            cc = get_concept(child)
            s.weighted_link("defines", cc, child_eid, weight=sw)
            s.add_evidence("defines", cc, child_eid, file=rel, line=lineno,
                           detail=f"ADR-{adr_num} subclass {child}")
            n += 1
            for parent in (p.strip() for p in parents_str.split(",")):
                if not parent or parent in _PSEUDO_BUILTIN_TYPES:
                    continue
                pc = get_concept(parent)
                s.weighted_link("is_a", pc, child_eid, weight=sw)
                s.add_evidence("is_a", pc, child_eid, file=rel, line=lineno,
                               detail=f"{child} subclass of {parent}")
                n += 1
            cur_class_eid = None
            cur_class_name = None
            class_block_indent = -1
            continue

        # Class definition: CamelCase at col 0 inside fence, OR CamelCase at
        # col 0 outside fence (indented pseudocode block under a heading)
        cm = _ADR_CLASS_RE.match(line) if indent == 0 else None
        if cm and (in_fence or _looks_like_class_block(lines, lineno)):
            name = cm.group(1)
            parents_str = cm.group(2) or ""
            qname = f"{rel}::{name}"
            cur_class_eid = s.upsert_entity(
                kind="doc", name=qname, path=str(file_path),
                meta={"file": rel, "func": name, "kind": "class",
                      "adr": adr_num, "line": lineno},
            )
            cur_class_name = name
            class_block_indent = 0
            cid = get_concept(name)
            s.weighted_link("defines", cid, cur_class_eid, weight=sw)
            s.add_evidence("defines", cid, cur_class_eid, file=rel, line=lineno,
                           detail=f"ADR-{adr_num} class {name}")
            n += 1
            for parent in (p.strip() for p in parents_str.split(",")):
                if not parent or parent in _PSEUDO_BUILTIN_TYPES:
                    continue
                pc = get_concept(parent)
                s.weighted_link("is_a", pc, cur_class_eid, weight=sw)
                s.add_evidence("is_a", pc, cur_class_eid, file=rel, line=lineno,
                               detail=f"{name} subclass of {parent}")
                n += 1
            continue

        # Body of an open class block: methods + type refs
        if cur_class_eid is not None and indent > class_block_indent:
            mm = _ADR_METHOD_RE.match(line)
            if mm:
                method = mm.group(1)
                mc = get_concept(method)
                s.weighted_link("mentions", mc, cur_class_eid, weight=weight)
                n += 1
                # Type refs in params + return
                for blob in (mm.group(2) or "", mm.group(3) or ""):
                    for tref in _PSEUDO_TYPE_REF_RE.findall(blob):
                        if tref in _PSEUDO_BUILTIN_TYPES or tref == cur_class_name:
                            continue
                        tc = get_concept(tref)
                        s.weighted_link("mentions", tc, cur_class_eid, weight=weight)
                        n += 1
            else:
                for tref in _PSEUDO_TYPE_REF_RE.findall(line):
                    if tref in _PSEUDO_BUILTIN_TYPES or tref == cur_class_name:
                        continue
                    tc = get_concept(tref)
                    s.weighted_link("mentions", tc, cur_class_eid, weight=weight)
                    n += 1
        elif cur_class_eid is not None and indent <= class_block_indent:
            # Dedent back to col 0 with non-class content closes the block
            cur_class_eid = None
            cur_class_name = None
            class_block_indent = -1

    return n


def _looks_like_class_block(lines: list[str], lineno_1based: int) -> bool:
    """Heuristic: a 'Name:' line outside a fence opens a class block only if
    the next non-blank line is indented. Avoids treating markdown labels like
    'Status:' or 'Decision:' as class definitions (they're caught by header
    parser, but also appear in prose)."""
    idx = lineno_1based  # next line index in 0-based
    while idx < len(lines):
        nxt = lines[idx]
        if not nxt.strip():
            idx += 1
            continue
        return nxt.startswith(" ") or nxt.startswith("\t")
    return False


# --- General markdown semantic enrichment ----------------------------------

# Concept-doc detection: a markdown file is a concept doc if any of these dir
# names appears in its path. Concept docs get H1 + H3 extraction.
_CONCEPT_DOC_DIRS = frozenset({"concepts", "concept", "glossary"})

# Plan-doc detection: a markdown file is a plan/spec/issue if filename or any
# path segment matches. Plan docs get the same H1+H3 extraction as concept
# docs but emit `specifies` (not `defines`) so provenance back to the spec
# survives queries on the produced concept.
_PLAN_DOC_DIRS = frozenset({
    "plans", "plan", "specs", "spec", "issues", "issue", "roadmap",
})
_PLAN_FILENAME_RE = re.compile(
    r"^(?:PLAN|ISSUE|SPEC|ROADMAP)(?:[-_][\w.\-]+)?\.md$",
    re.IGNORECASE,
)

# Bold-labeled metadata refs in design-doc headers.
# Matches: **Source:** path.md  /  **Referenced by:** a.md, b.md
_MD_BOLD_LABEL_RE = re.compile(
    r'^\*\*([A-Za-z][A-Za-z \-]*?):\*\*\s*(.+?)\s*$'
)

# Labels that point at other docs/ADRs. Other bold labels (Created, Authors,
# Date, Tags) are ignored — they're metadata about this doc, not refs.
_MD_REF_LABELS = frozenset({
    "Source", "Referenced by", "Companion", "Implements",
    "Supersedes", "Replaces", "See also", "Related", "Related to",
    "Depends on", "Extends", "Builds on",
})

# H3 with a single CamelCase token (optionally followed by parenthetical or
# em-dash continuation). The captured group is the concept name.
_MD_H3_CONCEPT_RE = re.compile(
    r'^###\s+([A-Z][A-Za-z0-9]+)(?:\s*[\(\-—–:].*)?$'
)
_MD_H1_RE = re.compile(r'^#\s+(.+?)\s*$')
_MD_FIRST_CAMEL_RE = re.compile(r'\b([A-Z][A-Za-z0-9]{2,})\b')

# Inheritance prose inside an H3 body. Two forms:
#   "X subclasses Y"  /  "X extends Y"            (both CamelCase)
#   "...subclasses Y" / "...extends Y"            (use H3 title as child)
_MD_SUBCLASS_RE = re.compile(
    r'\b(?:subclasses|extends)\s+([A-Z][A-Za-z0-9]+)\b'
)
_MD_SUBCLASS_BOTH_RE = re.compile(
    r'\b([A-Z][A-Za-z0-9]+)\s+(?:subclasses|extends)\s+([A-Z][A-Za-z0-9]+)\b'
)


def _is_concept_doc(file_path: Path) -> bool:
    return any(part.lower() in _CONCEPT_DOC_DIRS for part in file_path.parts)


def _is_plan_file(file_path: Path) -> bool:
    if file_path.suffix.lower() != ".md":
        return False
    if _PLAN_FILENAME_RE.match(file_path.name):
        return True
    return any(part.lower() in _PLAN_DOC_DIRS for part in file_path.parts)


def _kebab_to_pascal(stem: str) -> str:
    """Convert kebab-case filename stem to PascalCase concept name."""
    parts = re.split(r'[-_]', stem)
    return "".join(p[:1].upper() + p[1:] for p in parts if p)


def _resolve_ref_target(
    s,
    raw: str,
    project_root: Path,
    source_dir: Path,
):
    """Resolve a bold-metadata value to a doc/code entity.

    Tries the value as project-relative path, source-relative path, and
    bare basename. Returns the entity id (real Store mode) or a symbolic
    @ref handle (RecordingStore mode -- resolved by the applier later)
    or None if no candidate could be built.
    """
    raw = raw.strip().strip("`").strip()
    if not raw:
        return None
    candidate_names: list[str] = []
    candidate_names.append(raw)
    try:
        sr = (source_dir / raw).resolve().relative_to(project_root).as_posix()
        candidate_names.append(sr)
    except (ValueError, OSError):
        pass
    try:
        pr = (project_root / raw).resolve().relative_to(project_root).as_posix()
        candidate_names.append(pr)
    except (ValueError, OSError):
        pass
    if not candidate_names:
        return None
    # RecordingStore mode -- defer resolution to apply phase
    if hasattr(s, "register_ref_resolve"):
        candidates = [
            (kind, name)
            for name in candidate_names
            for kind in ("doc", "code")
        ]
        return s.register_ref_resolve(candidates)
    # Real Store -- resolve immediately
    for cand in candidate_names:
        for kind in ("doc", "code"):
            ent = s.get_entity(kind, cand)
            if ent is not None:
                return ent.id
    return None


def markdown_doc_name(lines: "list[str]", rel: str) -> str:
    """The name of a markdown file's ONE doc entity: the name the GMD pass gives it, on
    every route (`ingest_gmd.frontmatter_doc_id`), else its project-relative path (the rule
    `ingest_gmd._lenient_doc_id` states: an authored doc is named by its id, everything else by
    its path).

    bug-334 (task-I1.d AC-2, 2026-11-26): the GMD pass names an authored file's doc by its id,
    and this markdown pass named the same file's doc by its path, so every GMD file in a synced
    or ingested tree was TWO doc entities (on a copy of the live catalog, 964 of 1,040 GMD
    files), the GMD graph on one and the markdown links on the other. The markdown record now
    writes onto the GMD pass's doc. bsd-331 M2 / B2 (fix round 331b): `rmx sync` runs the same
    lenient GMD pass `rmx ingest` runs, so one rule names a doc on both routes; the two rules
    this had (strict for sync, lenient for ingest) made a relpath twin on every sync of an
    `id:`-only doc that the next ingest tombstoned."""
    from refmatrix.ingest_gmd import _parse_frontmatter, frontmatter_doc_id
    fm, _body = _parse_frontmatter(lines)
    return frontmatter_doc_id(fm) or rel


def _build_markdown_record(
    file_path: Path,
    project_root: Path,
    adr_num_to_eid: dict[str, int],
) -> "IngestRecord | None":
    """Pure-parse build of an IngestRecord for a non-ADR markdown file.

    No Store access. Safe to call from worker threads in parallel; the
    returned record is replayed sequentially against the real Store via
    ingest_records.apply_record. Mirrors the semantics of the old
    _ingest_markdown_semantics path -- helpers below accept a
    RecordingStore in place of a real Store and emit the same calls.
    """
    from refmatrix.ingest_records import RecordingStore
    try:
        text = file_path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return None
    lines = text.splitlines()

    rel = (
        file_path.relative_to(project_root).as_posix()
        if file_path.is_relative_to(project_root)
        else str(file_path)
    )
    try:
        mtime: float | None = file_path.stat().st_mtime
    except OSError:
        mtime = None

    # bug-334: the GMD pass's doc, not a twin (one rule on both routes: bsd-331 M2)
    doc_name = markdown_doc_name(lines, rel)
    rb = RecordingStore(
        rel=doc_name, file_path=str(file_path), mtime=mtime, doc_kind="doc",
    )
    if doc_name != rel:
        # the helpers key this record's evidence by the relpath (`file=rel`), so R6's
        # `clear_record_output` finds the previous version's output by that key
        rb.record.evidence_file = rel
    doc_eid = rb.upsert_entity(kind="doc", name=doc_name, path=str(file_path))

    concept_cache: dict[str, str] = {}

    def get_concept(name: str) -> str:
        if name in concept_cache:
            return concept_cache[name]
        cid = rb.add_concept(name, description=f"symbol '{name}'")
        concept_cache[name] = cid
        return cid

    _emit_bold_metadata_refs(
        rb, lines, rel, doc_eid, file_path, project_root,
        adr_num_to_eid, get_concept,
    )

    seen_adr_refs: set[str] = set()
    for m in _ADR_REF_RE.finditer(text):
        ref_num = m.group(1)
        if ref_num in seen_adr_refs:
            continue
        seen_adr_refs.add(ref_num)
        if ref_num not in adr_num_to_eid:
            continue
        ref_concept = rb.add_namespaced_concept(
            "adr", ref_num, description=f"ADR-{ref_num}"
        )
        rb.link("related-to", ref_concept, doc_eid)
        rb.link("related-to", ref_concept, f"@adr:{ref_num}")
        rb.add_evidence("related-to", ref_concept, doc_eid,
                        file=rel, detail=f"references ADR-{ref_num}")

    is_plan = _is_plan_file(file_path)
    if _is_concept_doc(file_path):
        _emit_concept_doc_linkages(
            rb, lines, rel, doc_eid, file_path, get_concept,
        )
    elif is_plan:
        _emit_concept_doc_linkages(
            rb, lines, rel, doc_eid, file_path, get_concept,
            verb="specifies",
        )

    _emit_md_fenced_class_specs(
        rb, lines, rel, doc_eid, file_path, get_concept, weight=0.5,
        verb="specifies" if is_plan else "defines",
    )

    return rb.record


def _ingest_markdown_semantics(
    s: Store,
    file_path: Path,
    project_root: Path,
    adr_num_to_eid: dict[str, int],
) -> int:
    """Compatibility wrapper: build a record, apply it. Preserves the
    old single-call entry point for any direct callers (sync.py, tests).
    The parallel ingest path bypasses this and calls
    _build_markdown_record + apply_record directly."""
    from refmatrix.ingest_records import apply_record
    rec = _build_markdown_record(file_path, project_root, adr_num_to_eid)
    if rec is None:
        return 0
    return apply_record(s, rec, adr_num_to_eid=adr_num_to_eid)


def _emit_bold_metadata_refs(
    s: Any,  # Store or RecordingStore (duck-typed)
    lines: list[str],
    rel: str,
    doc_eid: int | str,  # int (direct) or recording handle
    file_path: Path,
    project_root: Path,
    adr_num_to_eid: dict[str, int],
    get_concept,
) -> int:
    """Scan first 50 non-blank lines for **Label:** value refs."""
    n = 0
    scanned = 0
    source_dir = file_path.parent
    for lineno, line in enumerate(lines, 1):
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("## "):
            break
        scanned += 1
        if scanned > 50:
            break
        m = _MD_BOLD_LABEL_RE.match(stripped)
        if not m:
            continue
        label = m.group(1).strip()
        value = m.group(2).strip()
        if label not in _MD_REF_LABELS:
            continue
        # Split on commas; values may be paths or ADR-NNNN refs
        for raw in value.split(","):
            tok = raw.strip().strip("`").strip()
            if not tok:
                continue
            # ADR ref?
            adr_m = _ADR_REF_RE.search(tok)
            if adr_m:
                ref_num = adr_m.group(1)
                # In record-build mode we can't reference the real id by
                # int; use the symbolic @adr:NNNN handle so the applier
                # binds it via adr_num_to_eid at apply time. In direct
                # mode the dict carries real ids, so look it up.
                if hasattr(s, "register_ref_resolve"):
                    if ref_num not in adr_num_to_eid:
                        continue
                    target_eid = f"@adr:{ref_num}"
                else:
                    target_eid = adr_num_to_eid.get(ref_num)
                    if target_eid is None:
                        continue
                ref_concept = s.add_namespaced_concept(
                    "adr", ref_num, description=f"ADR-{ref_num}"
                )
                s.link("related-to", ref_concept, doc_eid)
                s.link("related-to", ref_concept, target_eid)
                s.add_evidence("related-to", ref_concept, doc_eid,
                               file=rel, line=lineno,
                               detail=f"{label}: ADR-{ref_num}")
                n += 1
                continue
            # Path ref?
            target_eid = _resolve_ref_target(s, tok, project_root, source_dir)
            if target_eid is not None and target_eid != doc_eid:
                path_concept = s.add_namespaced_concept(
                    "ref", tok, description=f"reference to {tok}"
                )
                s.link("related-to", path_concept, doc_eid)
                s.link("related-to", path_concept, target_eid)
                s.add_evidence("related-to", path_concept, doc_eid,
                               file=rel, line=lineno,
                               detail=f"{label}: {tok}")
                n += 1
    return n


def _emit_concept_doc_linkages(
    s: Any,  # Store or RecordingStore (duck-typed)
    lines: list[str],
    rel: str,
    doc_eid: int | str,  # int (direct) or recording handle
    file_path: Path,
    get_concept,
    verb: str = "defines",
) -> int:
    """Concept-doc shape: filename + H1 → <verb> this doc; H3 PascalCase →
    sub-entity with <verb> + is_a-from-prose. `verb` is "defines" for concept
    docs / glossary entries, "specifies" for plan / issue / spec files (where
    the doc declares intent for code that should exist)."""
    n = 0

    # Filename stem → PascalCase concept linked to this doc
    stem = file_path.stem
    fname_concept = _kebab_to_pascal(stem)
    if fname_concept:
        cid = get_concept(fname_concept)
        s.link(verb, cid, doc_eid)
        s.add_evidence(verb, cid, doc_eid, file=rel,
                       detail=f"concept doc filename: {stem}")
        n += 1

    # H1 first CamelCase token linked to this doc
    for line in lines:
        h1 = _MD_H1_RE.match(line)
        if h1:
            first = _MD_FIRST_CAMEL_RE.search(h1.group(1))
            if first:
                cid = get_concept(first.group(1))
                s.link(verb, cid, doc_eid)
                s.add_evidence(verb, cid, doc_eid, file=rel, line=1,
                               detail=f"H1 concept: {first.group(1)}")
                n += 1
            break

    # H3 sections: each single-CamelCase H3 defines a sub-concept entity.
    # Collect H3 ranges so we can scan body for subclass/extends.
    h3_ranges: list[tuple[str, int, int]] = []  # (concept_name, start, end)
    cur_h3: str | None = None
    cur_start: int = -1
    for i, line in enumerate(lines):
        if line.startswith("###"):
            if cur_h3 is not None:
                h3_ranges.append((cur_h3, cur_start, i))
            m = _MD_H3_CONCEPT_RE.match(line)
            if m:
                cur_h3 = m.group(1)
                cur_start = i + 1
            else:
                cur_h3 = None
        elif line.startswith("## ") or line.startswith("# "):
            if cur_h3 is not None:
                h3_ranges.append((cur_h3, cur_start, i))
            cur_h3 = None
    if cur_h3 is not None:
        h3_ranges.append((cur_h3, cur_start, len(lines)))

    for name, start, end in h3_ranges:
        qname = f"{rel}::{name}"
        sub_eid = s.upsert_entity(
            kind="doc", name=qname, path=str(file_path),
            meta={"file": rel, "func": name, "kind": "concept",
                  "line": start},
        )
        cc = get_concept(name)
        s.link(verb, cc, sub_eid)
        s.add_evidence(verb, cc, sub_eid, file=rel, line=start,
                       detail=f"H3 concept: {name}")
        n += 1

        # Subclass/extends prose in this H3's body
        body = "\n".join(lines[start:end])
        seen_parents: set[str] = set()
        # Form 1: "X subclasses Y" (both CamelCase) — emit both directions
        for cm in _MD_SUBCLASS_BOTH_RE.finditer(body):
            child = cm.group(1)
            parent = cm.group(2)
            if parent in _PSEUDO_BUILTIN_TYPES or parent == child:
                continue
            key = f"{child}<{parent}"
            if key in seen_parents:
                continue
            seen_parents.add(key)
            # If the child matches the H3 name, link to sub_eid; else create child sub-entity
            if child == name:
                target_eid = sub_eid
            else:
                child_qname = f"{rel}::{child}"
                target_eid = s.upsert_entity(
                    kind="doc", name=child_qname, path=str(file_path),
                    meta={"file": rel, "func": child, "kind": "concept",
                          "line": start},
                )
                cc2 = get_concept(child)
                s.link(verb, cc2, target_eid)
                n += 1
            pc = get_concept(parent)
            s.link("is_a", pc, target_eid)
            s.add_evidence("is_a", pc, target_eid, file=rel, line=start,
                           detail=f"{child} subclasses {parent}")
            n += 1
        # Form 2: bare "subclasses Y" / "extends Y" — child is the H3 concept
        for cm in _MD_SUBCLASS_RE.finditer(body):
            parent = cm.group(1)
            if parent in _PSEUDO_BUILTIN_TYPES or parent == name:
                continue
            key = f"{name}<{parent}"
            if key in seen_parents:
                continue
            seen_parents.add(key)
            pc = get_concept(parent)
            s.link("is_a", pc, sub_eid)
            s.add_evidence("is_a", pc, sub_eid, file=rel, line=start,
                           detail=f"{name} subclasses {parent}")
            n += 1
    return n


def _emit_md_fenced_class_specs(
    s: Any,  # Store or RecordingStore (duck-typed)
    lines: list[str],
    rel: str,
    doc_eid: int | str,  # int (direct) or recording handle
    file_path: Path,
    get_concept,
    weight: float,
    verb: str = "defines",
) -> int:
    """Universal: parse fenced code blocks for class specs (Name: + indented
    body). Mirrors the ADR class-spec parser but only handles fenced blocks
    (no indented-pseudocode case — that's too noisy outside ADRs). `verb` is
    "defines" by default; plan/spec files pass "specifies".
    """
    n = 0
    in_fence = False
    cur_class_eid: int | None = None
    cur_class_name: str | None = None

    for lineno, line in enumerate(lines, 1):
        stripped = line.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            cur_class_eid = None
            cur_class_name = None
            continue
        if not in_fence:
            continue
        if not stripped or stripped.startswith("#") or stripped.startswith("//"):
            continue

        indent = len(line) - len(line.lstrip())

        # Subclass tree line e.g. "+-- Child(Parent)"
        tm = _ADR_TREE_CHILD_RE.match(line)
        if tm:
            child = tm.group(1)
            parents_str = tm.group(2) or ""
            child_qname = f"{rel}::{child}"
            child_eid = s.upsert_entity(
                kind="doc", name=child_qname, path=str(file_path),
                meta={"file": rel, "func": child, "kind": "class",
                      "line": lineno},
            )
            cc = get_concept(child)
            s.weighted_link(verb, cc, child_eid, weight=weight)
            s.add_evidence(verb, cc, child_eid, file=rel, line=lineno,
                           detail=f"subclass tree {child}")
            n += 1
            for parent in (p.strip() for p in parents_str.split(",")):
                if not parent or parent in _PSEUDO_BUILTIN_TYPES:
                    continue
                pc = get_concept(parent)
                s.weighted_link("is_a", pc, child_eid, weight=weight)
                n += 1
            cur_class_eid = None
            cur_class_name = None
            continue

        # Class header at col 0
        cm = _ADR_CLASS_RE.match(line) if indent == 0 else None
        if cm:
            name = cm.group(1)
            parents_str = cm.group(2) or ""
            qname = f"{rel}::{name}"
            cur_class_eid = s.upsert_entity(
                kind="doc", name=qname, path=str(file_path),
                meta={"file": rel, "func": name, "kind": "class",
                      "line": lineno},
            )
            cur_class_name = name
            cid = get_concept(name)
            s.weighted_link(verb, cid, cur_class_eid, weight=weight)
            s.add_evidence(verb, cid, cur_class_eid, file=rel, line=lineno,
                           detail=f"fenced class spec {name}")
            n += 1
            for parent in (p.strip() for p in parents_str.split(",")):
                if not parent or parent in _PSEUDO_BUILTIN_TYPES:
                    continue
                pc = get_concept(parent)
                s.weighted_link("is_a", pc, cur_class_eid, weight=weight)
                n += 1
            continue

        # Body: methods + type refs
        if cur_class_eid is not None and indent > 0:
            mm = _ADR_METHOD_RE.match(line)
            if mm:
                method = mm.group(1)
                mc = get_concept(method)
                s.weighted_link("mentions", mc, cur_class_eid, weight=weight)
                n += 1
                for blob in (mm.group(2) or "", mm.group(3) or ""):
                    for tref in _PSEUDO_TYPE_REF_RE.findall(blob):
                        if tref in _PSEUDO_BUILTIN_TYPES or tref == cur_class_name:
                            continue
                        tc = get_concept(tref)
                        s.weighted_link("mentions", tc, cur_class_eid, weight=weight)
                        n += 1
            else:
                for tref in _PSEUDO_TYPE_REF_RE.findall(line):
                    if tref in _PSEUDO_BUILTIN_TYPES or tref == cur_class_name:
                        continue
                    tc = get_concept(tref)
                    s.weighted_link("mentions", tc, cur_class_eid, weight=weight)
                    n += 1
    return n
