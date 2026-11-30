"""refmatrix CLI."""
from __future__ import annotations

import atexit
import contextlib
import time
# When this module began to load: `rmx rules fire` measures its time budget from here, so the
# import of the CLI counts against the one second it keeps inside its hook's `timeout`
# (task-I1.b3 #d8).
_CLI_T0 = time.monotonic()
from typing import Any, Callable, cast
import json
import os
import sys
from pathlib import Path

# ---- phase timing (bug-033) ------------------------------------------------
#
# `build_context` warm is 0.45 s on the LongMemEval store and the full
# daemonless `rmx context` is 9.0 s, of which only 2.8 s is CPU. The ~8.5 s
# between them was never attributed, and the 62.9 s retraction is what happens
# when a mechanism is named before it is measured. So: the splits are
# instrumented behind an env flag, reproducible by anyone, and they go to
# STDERR — stdout is the hook payload, whose bytes plan 9 counts.
#
#   RMX_TIME_PHASES=1 rmx context "<q>"
_PROC_T0 = time.monotonic()
# Wall clock at process entry: R9's `t0`, which a prompt-time reader matches against the input
# hook's pre-prompt snapshot `wall` (task 21.1).
_PROC_WALL_T0 = time.time()
_PHASE_MARKS: "list[tuple[str, float]]" = []


def phases_enabled() -> bool:
    return os.environ.get("RMX_TIME_PHASES") in ("1", "true", "True")


def phase_mark(name: str) -> None:
    """Record that `name` finished now. No-op unless RMX_TIME_PHASES is set, so
    the instrumented path costs one env lookup when it is off."""
    if phases_enabled():
        _PHASE_MARKS.append((name, time.monotonic()))


def render_phase_report(t_end: float) -> str:
    """`name=<seconds>` per phase plus the total, or "" when disabled.

    Each interval is labelled by the phase that ENDS it, because `phase_mark`
    records "this phase finished now". The first version labelled interval `i`
    with the mark BEFORE it, so on a run with 2.0 s inside `build_context` and
    0.5 s after it, the report billed `store-bind` for the 2.0 s and
    `build_context` for the render (ch-bsd plan-12 #b-2) — an attribution tool
    naming the neighbour. The measurement document then told the reader to
    shift the labels, which is the workaround this replaces.

    `import` is the interval before the first mark: module import to the CLI
    entry. Everything before THAT belongs to the interpreter and is measured
    with `-X importtime`, not here. `exit` is the tail after the last mark.
    """
    if not phases_enabled() or not _PHASE_MARKS:
        return ""
    parts = [f"import={_PHASE_MARKS[0][1] - _PROC_T0:.3f}s"]
    prev = _PHASE_MARKS[0][1]
    for name, ts in _PHASE_MARKS[1:]:
        parts.append(f"{name}={ts - prev:.3f}s")
        prev = ts
    parts.append(f"exit={t_end - prev:.3f}s")
    parts.append(f"total={t_end - _PROC_T0:.3f}s")
    return "rmx phases: " + " ".join(parts)


import click
from rich.console import Console
from rich.markup import escape as rich_escape
from rich.table import Table

from refmatrix import __version__
from refmatrix import brief as brief_mod
# Already loaded by `brief`; module-level for `memory brief --scope`'s Choice.
from refmatrix import consolidate as _consolidate_mod
from refmatrix.handoff import (
    _SS_FOCUS_NOISE, _focus_digest, _ss_clean_focus, _ss_sh,
    compose_recall_state, compose_save_state, finalize_save_state,
)
from refmatrix.query import QueryEngine
from refmatrix import store as _store_mod
from refmatrix.store import Store, default_partition_name
from refmatrix.telemetry import log_query
from refmatrix import graphread as _graphread
from refmatrix import workdir as _workdir

console = Console()


def _cwd() -> Path:
    """`workdir.current_dir()`: the cwd, or `WorkingDirectoryGone` when it was deleted.

    Why (bug-212, 2026-11-11): the backgrounded post-commit `rmx sync` outlived
    `git worktree remove`, and `Path.cwd()` raised a raw `FileNotFoundError` traceback on the
    committing terminal. Every cwd read in this module goes through here, and every cwd read
    in the modules it calls (discovery, sync, mcp, cctree) goes through the same
    `workdir.current_dir()` (bug-212 r1, ch-bsd s-1: the first fix guarded cli.py only, and
    `REFMATRIX_ROOT` -- the remedy its own message gave -- led to a raw traceback in
    `discovery.partition_marker`). `_RmxGroup` turns the error into one `Error:` line, exit 1,
    wherever in a command it is raised, so a command that needs a project fails on its first
    cwd read, before it can resolve the wrong store."""
    return _workdir.current_dir()


class _RmxGroup(click.Group):
    """The `rmx` group: a vanished working directory is a clean `Error:` line (exit 1) from
    ANY command, whichever module read the cwd (bug-212 r1, ch-bsd s-1, 2026-11-11).

    `workdir.WorkingDirectoryGone` is deliberately not a `click.ClickException`: `discovery`,
    `sync` and `cctree` raise it and must not depend on click. Click's standalone `main()`
    prints only ClickExceptions cleanly, so the conversion lives here, at the one place every
    subcommand's invocation passes through -- not in each command, where a missed one would be
    a traceback again (the pattern the audit named: loudness is a census of entry points).

    The legacy-catalog refusal (`store.LegacyCatalogError`, task S1 R5, 2026-11-19) is
    converted here for the same reason. The group callback refuses the store `_root()`
    resolves before any command runs (`_refuse_legacy_root`); a command that opens ANOTHER
    root (`rmx init --path <dir>`) meets the refusal in `Store.__init__`, mid-command, and
    still prints one `Error:` line instead of a traceback."""

    def invoke(self, ctx: click.Context):
        try:
            return super().invoke(ctx)
        except (_workdir.WorkingDirectoryGone, _store_mod.LegacyCatalogError) as exc:
            raise click.ClickException(str(exc)) from exc


def _root() -> Path:
    """Resolve the active store root.

    REFMATRIX_ROOT env wins. Else `discovery.resolve_root` from the cwd: a
    `~/.claude/projects/<slug>/` cwd's project store, else the nearest project
    `.refmatrix` at or above it, else the user-level GLOBAL store (`~/.refmatrix`)
    rather than auto-creating a junk `cwd/.refmatrix` — store creation is
    explicit (`rmx init`) only. The walk lives in `discovery` so the instruction
    dispatcher's `where: user-store` judges a call's store with the same resolver
    (bug-389, 2026-11-29: a subagent's `rmx sync` from a clone writes the global
    store); `where: store` does not use it yet (bug-395)."""
    env = os.environ.get("REFMATRIX_ROOT")
    if env:
        return Path(env)
    from refmatrix import discovery
    return discovery.resolve_root(_cwd().resolve())


def _root_without_cwd() -> Path:
    """`_root()` for a process whose working directory is gone: `REFMATRIX_ROOT`, else the
    global store -- `_root()`'s own answer when the walk finds no project. Used ONLY to file
    the telemetry row of such a run (bug-212, 2026-11-11); a command never resolves its store
    this way, because syncing a project's paths into the global store is worse than failing."""
    env = os.environ.get("REFMATRIX_ROOT")
    if env:
        return Path(env)
    from refmatrix.taxonomy import user_home
    return user_home()


def _root_from_projects_slug(cwd: Path) -> "Path | None":
    """`discovery.root_from_projects_slug` (moved there with `_root`'s walk, bug-389)."""
    from refmatrix import discovery
    return discovery.root_from_projects_slug(cwd)


# Set by main()'s --partition flag, consumed by _store() and init. None means
# "use the resolution chain below". A module-level variable keeps subcommand
# signatures untouched; click's group callback always runs before any command.
_partition_override: str | None = None


def _resolve_partition() -> str:
    """Resolution order (overrides first, then the default):
       1. --partition / -p flag on the rmx group
       2. RMX_PARTITION env var
       3. .refmatrix/partition file walked up from cwd (one-line partition
          name — drop one inside a project's existing .refmatrix/ to bind
          that tree to a named partition in a shared store)
       4. The project-scoped default (`default_partition_name`): basename of
          the .refmatrix root's parent dir, e.g. `viascope` for
          /path/to/viascope/.refmatrix/. This is the SAME default Store()
          uses, so lib and CLI always agree on an unconfigured root.

    Steps 1-3 are overrides; step 4 is the default. Note: the .refmatrix/
    that holds the `partition` file does NOT have to be the active store
    root — REFMATRIX_ROOT can still point at a central shared store while a
    per-project .refmatrix/partition file selects which partition this
    project's CLI invocations write into.
    """
    from refmatrix import discovery as _discovery
    return _discovery.resolve_partition(_root(), override=_partition_override)


def _active_slot_path() -> Path | None:
    """Resolve `<root>/catalog.<active>.duckdb` per the `active` marker, or
    None if no rotation has bootstrapped. Reading the marker is cheap and
    avoids opening a stale legacy `catalog.duckdb`."""
    root = _root()
    marker = root / "active"
    if not marker.exists():
        return None
    try:
        slot = marker.read_text().strip()
    except OSError:
        return None
    if slot not in ("A", "B"):
        return None
    p = root / f"catalog.{slot}.duckdb"
    return p if p.exists() else None


def _refuse_tracked_catalog_open(root: Path, target: Path) -> None:
    """The store-level tracked-catalog check (`store.refuse_tracked_catalog_open`) as one
    `Error:` line, exit 1 -- the CLI's ONE wrapper, called by every CLI site that opens or
    replaces a writer catalog in-process: `_store_rw()` and `compact` (bug-212 r4/r5, rulings
    L72 and L95; the catalog conversion command that was the third went with task S1,
    2026-11-19). `verbs.local_write` makes the same refusal a `VerbError` for the verb
    layer."""
    try:
        _store_mod.refuse_tracked_catalog_open(root, target)
    except _store_mod.TrackedCatalogRefused as exc:
        raise click.ClickException(str(exc)) from exc


def _store_rw() -> Store:
    """Open the active rotation-slot catalog read-write (direct). The legacy
    `catalog.duckdb` is no longer touched by the daemon post-0.3.8: that file
    is FROZEN at bootstrap, and any code opening it from there sees stale data.

    Resolution:
      1. `<root>/catalog.<active>.duckdb` per the `active` marker — what
         the daemon writes to (or wrote to last). Source of truth.
      2. Legacy `<root>/catalog.duckdb` for ancient pre-rotation stores.

    With the daemon up, opening the active slot r/w from another process
    will fail (DuckDB exclusive lock). This is the DAEMON-DOWN writer path;
    when the daemon is up, `_store(write=True)` returns a `_DaemonWriter`
    that routes mutations through RPC instead.

    Before the catalog opens it calls the store-level check
    `store.refuse_tracked_catalog_open` and turns its refusal into one `Error:`
    line (bug-212 r2-r4, ruling L72, 2026-11-13). It is one of the TWO checked
    in-process openers; `verbs.local_write` is the other, and every other
    in-process writer routes through one of them (an AST census test holds the
    line). `Store(...)` above it only resolves paths; nothing has touched the
    catalog when the refusal raises. A read with no reader file falls here too,
    which is why the line says "open", not "write"."""
    s = Store(_root(), partition=_resolve_partition())
    slot_path = _active_slot_path()
    if slot_path is not None:
        s.db_path = slot_path
    if not s.db_path.exists():
        raise click.ClickException(
            f"no refmatrix at {s.root}. Run `rmx init` first or set REFMATRIX_ROOT."
        )
    _refuse_tracked_catalog_open(s.root, s.db_path)
    # Register a flush-and-close on normal interpreter exit. CLI commands
    # mutate the in-memory fragment cache and rely on close() to persist;
    # without this, every command would lose its writes.
    atexit.register(s.close)
    return s


class _DaemonWriter:
    """The catalog writer returned by `_store(write=True)` when a daemon
    owns the store.

    Single control point for the lock: every mutation the CLI performs maps
    to a typed daemon RPC op, so the DuckDB write-lock stays single-owner and
    no command needs the daemon stopped. Read methods the CLI mixes in with
    writes (`get_entity_by_id`, `resolve_concept_ids`, `siblings_via_canon`,
    …) fall through `__getattr__` to a lock-free reader Store, so command
    bodies that interleave reads and writes on one object work unchanged.

    Mirrors the subset of the `Store` API the CLI calls. Each explicit method
    here MUTATES (signals write intent); anything not defined is a read and is
    delegated to the replica reader.
    """

    def __init__(self, root: Path, partition: str | None):
        self._root = root
        self._partition = partition
        self._reader: Store | None = None
        self.last_ingest_result: dict = {}

    # -- routing core --------------------------------------------------------
    def _call(self, op: str, args: dict, timeout: float = 60.0):
        from refmatrix import daemon as daemon_mod
        a = dict(args)
        a.setdefault("partition", self._partition)
        resp = daemon_mod.call(self._root, op, a, timeout=timeout)
        if not isinstance(resp, dict) or not resp.get("ok"):
            msg = (resp or {}).get("error", f"daemon {op} failed")
            raise click.ClickException(msg)
        return resp.get("result") or {}

    def _get_reader(self) -> Store:
        if self._reader is None:
            rs = _reader_store()
            if rs is None:
                raise click.ClickException(
                    "daemon is up but no lock-free reader is available yet "
                    "(snapshot not built). Run `rmx replica refresh` and retry."
                )
            self._reader = rs
        return self._reader

    def __getattr__(self, name: str):
        # Only reached for attributes not defined on the class/instance —
        # i.e. read methods. Guard underscored names to avoid recursing on
        # internal attrs before __init__ has set them.
        if name.startswith("_"):
            raise AttributeError(name)
        return getattr(self._get_reader(), name)

    def with_partition(self, partition: str | None):
        """Context manager mirroring Store.with_partition: scope subsequent
        op routing (and reader reads) to `partition`."""
        import contextlib

        @contextlib.contextmanager
        def _ctx():
            prev = self._partition
            self._partition = partition
            prev_reader, self._reader = self._reader, None
            try:
                yield self
            finally:
                self._partition = prev
                try:
                    if self._reader is not None:
                        self._reader.close()
                except Exception:
                    pass
                self._reader = prev_reader

        return _ctx()

    def close(self) -> None:
        if self._reader is not None:
            try:
                self._reader.close()
            except Exception:
                pass
            self._reader = None

    # -- mutations: each maps to a typed op ---------------------------------
    def link(self, linkage, concept_id, entity_id, weight=None, protect=False):
        return self._call("link", {
            "linkage": linkage, "concept_id": concept_id,
            "entity_id": entity_id, "weight": weight, "protect": protect,
        }).get("created", False)

    def add_concept(self, name, description=None, protected=True):
        return self._call("add_concept", {
            "name": name, "description": description, "protected": protected,
        }).get("id")

    def add_linkage_type(self, name, directed=True, description=None):
        return self._call("add_linkage_type", {
            "name": name, "directed": directed, "description": description,
        }).get("id")

    def upsert_entity(self, kind, name, path=None, tldr=None, meta=None,
                      protected=True):
        return self._call("upsert_entity", {
            "kind": kind, "name": name, "path": path, "tldr": tldr,
            "meta": meta, "protected": protected,
        }).get("id")

    def add_memory(self, name, content, mtype="observation", tags=None,
                   metadata=None, protected=False):
        return self._call("memory_add", {
            "name": name, "content": content, "mtype": mtype,
            "tags": tags, "metadata": metadata, "protected": protected,
        }).get("id")

    def forget_memory(self, target):
        key = "id" if isinstance(target, int) else "name"
        return self._call("memory_forget", {key: target}).get("forgotten", False)

    def bulk_forget_memories(self, ids=None, names=None, mtypes=None,
                             dry_run=False):
        return self._call("memory_bulk_forget", {
            "ids": ids, "names": names, "mtypes": mtypes, "dry_run": dry_run,
        })

    def fold_concept_dups(self, *, dry_run=False):
        return self._call("memory_dedup", {"dry_run": dry_run})

    def vacuum(self):
        # Dropping orphaned concepts is a batched bulk-purge that can touch
        # thousands of rows on a big partition — give it the long timeout.
        return self._call("vacuum", {}, timeout=600.0)

    def prune_noise(self, namespaces=("keyword",), min_df=2,
                    max_df_ratio=0.25, drop=False):
        return self._call("prune_noise", {
            "namespaces": list(namespaces), "min_df": min_df,
            "max_df_ratio": max_df_ratio, "drop": drop,
        })

    def untrack_by_path(self, *, like=None, paths=None, dry_run=False):
        # Same long timeout as forget: a mis-ingested subtree can carry
        # thousands of entities across hundreds of files.
        return self._call("untrack",
                          {"like": like, "paths": list(paths) if paths else None,
                           "dry_run": dry_run},
                          timeout=600.0)

    def link_cross_doc_coref(self, *, min_shared=2):
        return self._call("coref_link", {"min_shared": min_shared},
                          timeout=600.0)

    def compile_pairs(self, *, min_df=3):
        return self._call("compile_pairs", {"min_df": min_df}, timeout=600.0)

    def clear_tracked_stamps(self, *, like=None):
        return self._call("clear_tracked_stamps", {"like": like}, timeout=600.0)

    def rebuild_index_from_log(self):
        return self._call("rebuild_index", {}, timeout=600.0).get("result", {})

    def ingest_path(self, path, source="auto", semantic=False) -> int:
        """Whole-path ingest as ONE op (not per-entity), so a big ingest is
        a single RPC, not thousands. Returns the entity count, the same shape
        as `ingest.ingest_path`; the op's whole result -- with the GMD pass's
        failure count `gmd_pass_failed` (ch-bsd r1 #s2) -- is kept on
        `self.last_ingest_result` for `_ingest` to read."""
        from refmatrix.verbs import payload_ingest
        res = self._call("ingest_path",
                         payload_ingest(str(path), source=source, semantic=semantic),
                         timeout=24 * 3600.0)
        self.last_ingest_result = res
        return res.get("entities", 0)



def _say_degraded_read(exc: BaseException, *, op: str, root: Path) -> None:
    """Name WHY a read degrades to the lock-free replica, in the transport
    classifier's words (task 3.6 #2, ch-bsd plan-3 r9 #s-1, 2026-10-19).

    `derive log` / `derive status` said "daemon did not answer" for a refused
    socket too — a dead daemon described as a busy one. The read still
    degrades either way; only the note was wrong."""
    from refmatrix import verbs as _verbs
    c = _verbs.classify_transport_error(exc, op=op, root=root, timeout=5.0)
    click.echo(f"# rmx: {c}; reading the lock-free replica", err=True)


def _blocks_said(result) -> str:
    """The suffix a forget's render line carries for the GMD block nodes it
    purged with the memory (bug-302, 2026-11-24): a removal is said, never
    silent. Empty when there were none."""
    n = (result or {}).get("blocks_purged") if isinstance(result, dict) else None
    return f" and {n} GMD block node(s)" if n else ""


def _say_vector_delete_failures(result, what: str) -> None:
    """Put a failed vector delete on the CALLER's terminal (ch-bsd r8 #s-1).

    On a daemon-managed store the store's own stderr line lands in
    `daemon.stderr.log`; the count rides back in the op's result, and every
    render site calls this so the user who ran the command sees it."""
    n = (result or {}).get("vector_delete_failed") if isinstance(result, dict) else None
    if n:
        click.echo(f"rmx {what}: {n} vector delete(s) FAILED; those vectors are "
                   f"orphaned until `rmx embed --gc` reaps them, which needs a "
                   f"working `import lance` (cause in daemon.stderr.log)",
                   err=True)


def render_sync_error(err: dict) -> str:
    """One line for a sync error the daemon recorded (`ping`'s / the async
    ACK's `sync_errors`): which route stopped, when, and the error -- the
    memory it names included.

    WHY (task 26.2 r1 + ch-bsd r2 #b2-1, user requirement 2026-11-10: "if the
    sync stops in an error, it needs to fail loudly on the commandline or
    console, not just logs"): the watcher and the async flush run on daemon
    threads with no terminal; each failure was one `rmxd.log` line. `rmx daemon
    status` prints every recorded route, and the next `rmx sync --flush-queue
    --async` prints them and exits 1. A route's record stays until that
    route's next clean flush clears it on the daemon."""
    at = err.get("at")
    when = (time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(at))
            if isinstance(at, (int, float)) else "?")
    return (f"sync FAILED on the {err.get('route', '?')} route at {when}: "
            f"{err.get('error')} (cleared by that route's next clean flush; "
            f"trace in rmxd.log)")


def _say_memory_anchors_kept(result) -> None:
    """Put the memory-bridge anchors a sync purge DECLINED on the caller's
    terminal (task 26.2, ch-bsd r1 #b-1, 2026-11-10). `Store.purge_path` keeps
    a memory file's `x#anchor` concepts (the bridge owns them; the bridge's
    gate would never put them back) and counts them; the count rides back in
    the sync result from the daemon or in-process leg, and is printed here so
    a sync that touched a memory file says what it left in place
    (CLAUDE.md #no-silent-failures)."""
    n = (result or {}).get("memory_anchors_kept") if isinstance(result, dict) else None
    if n:
        console.print(f"memory_anchors_kept: {n} (anchor concepts of bridged memory "
                      f"files, owned by the bridge; forgetting the memory releases them)")


@contextlib.contextmanager
def _inproc_daemon(root: Path, store):
    """A bare `Daemon(root)` for running one `_op_*` handler in THIS process when
    no daemon answers, with its model workers closed on the way out.

    WHY (bug-316 root fix, ruling L308, 2026-11-27): an op that reaches a model
    (`_op_embed` and the drains built on it) caches a private `WorkerClient` on
    `d._embed_worker` / `d._rerank_worker`. Nothing closed it, so every
    daemon-down `rmx ingest-gmd --as-memory` (and `rmx embed`) left an
    `embed_worker` child running after the command returned -- the leak the
    sandbox reaper names in the bridge tests. The close is in `finally`, so an
    op that raises closes its workers too. EVERY in-process `Daemon(root)` in
    this module goes through here: the same shape at six sites is one helper
    (CLAUDE.md #development-guidelines). `store` becomes `d.store`; closing the
    store stays the caller's (some sites hand it on)."""
    from refmatrix.daemon import Daemon
    d = Daemon(root)
    d.store = store
    try:
        yield d
    finally:
        d._close_workers()


def _say_anchors_removed(result) -> None:
    """Put the rows a GMD re-derive removed on the caller's terminal (task 31.1
    R6, #r6-removed-how; ruling L305: the count and the names on every route,
    2026-11-27): the anchors an edit deleted and the rows a changed `id:` left
    behind, with their links. Their inbound `rel:` lines are pending now, so a
    reader who cites one learns it here, not from a lookup that finds nothing.
    `anchors_removed_names` rides back in the sync result and in the
    `ingest_path` result, from the daemon or the in-process leg."""
    if not isinstance(result, dict):
        return
    from refmatrix.ingest_gmd import anchors_removed_lines
    names = list(result.get("anchors_removed_names") or [])
    n = int(result.get("anchors_removed") or len(names))
    for line in anchors_removed_lines(n, names):
        console.print(line, markup=False, highlight=False)


def _store(write: bool = True) -> "Store":
    """THE catalog accessor. The `write` flag signals intent at the call site.

    write=False -> a lock-free READER (replica/snapshot). Never opens the
        writer slot, so it can't collide with the daemon's write-lock.
    write=True  -> a WRITER. When a daemon owns the store, a `_DaemonWriter`
        proxy that routes every mutation through RPC; otherwise a direct
        read-write `Store` on the active slot.

    Default is `write=True` for back-compat with un-migrated call sites: with
    the daemon down (the common dev/test case) it returns the same direct
    `Store` as before, so behavior is unchanged until a daemon is present."""
    if not write:
        return _read_store()
    from refmatrix import verbs as _verbs
    root = _root()
    # Busy is not absent (ch-bsd plan-5 #b-1): four bridge runs on
    # 2026-09-14 took the "daemon down" branch while pid 30867 was alive and
    # silent, wrote catalog.B directly, and the daemon fast-exited on a
    # corrupted ART index. A busy daemon REFUSES the writer; only a store
    # with no daemon at all opens the slot in-process.
    try:
        _verbs.require_daemon(root)
    except _verbs.VerbBusyError as e:
        raise click.ClickException(f"{e} — writes go through the daemon")
    except _verbs.VerbAbsentError:
        return _store_rw()
    # Deliberate duck-type: the proxy mirrors Store's mutation surface.
    return cast(Store, _DaemonWriter(root, _resolve_partition()))


@contextlib.contextmanager
def _stream_ingest_progress(root: Path):
    """Surface the daemon's per-pass `ingest-progress` live while a blocking
    ingest RPC runs, so the CLI isn't a black box during the long code+docs
    pass. Tails `rmxd.log` from EOF in a daemon thread; best-effort — if the
    log is unreadable nothing prints and the ingest is unaffected."""
    import threading
    import time as _t
    log_path = root / "rmxd.log"
    stop = threading.Event()

    def _tail():
        try:
            f = log_path.open("r")
        except OSError:
            return
        with f:
            f.seek(0, 2)  # only NEW lines from here
            while not stop.is_set():
                line = f.readline()
                if not line:
                    _t.sleep(0.2)
                    continue
                if "ingest-progress " in line:
                    msg = line.split("ingest-progress ", 1)[1]
                    msg = msg.split(" job=", 1)[0].strip()
                    console.print(f"[dim]  ⋯ {msg}[/]")

    t = threading.Thread(target=_tail, daemon=True)
    t.start()
    try:
        yield
    finally:
        stop.set()
        t.join(timeout=1.0)


def _ingest(writer: "Store | _DaemonWriter", path, *,
            source: str = "auto", semantic: bool = False) -> int:
    """Uniform whole-path ingest through the write control point.

    When `writer` is a `_DaemonWriter` the entire ingest runs as ONE daemon
    op (never per-entity RPC); otherwise it runs in-process against the
    direct Store. Returns the entity count. Lets `ingest` / `tldr-warm` /
    `graphify-warm` share one call shape regardless of daemon state.

    A failed markdown GMD pass is an ERROR here, on both routes (ch-bsd r1 #s2,
    ruling L112, 2026-11-14): the pass registers the files as plain docs and
    the rest of the ingest lands, but the user asked for a GMD parse and did
    not get one. Its stderr line reaches only `daemon.stderr.log` on the daemon
    route, so the count rides back (`gmd_pass_failed`) and becomes one `Error:`
    line and exit 1 -- the `_say_vector_delete_failures` rule, made fatal."""
    if isinstance(writer, _DaemonWriter):
        # Blocking RPC — stream the daemon's per-pass progress so the user sees
        # movement instead of a frozen prompt for minutes.
        with _stream_ingest_progress(writer._root):
            n = writer.ingest_path(path, source=source, semantic=semantic)
        res = writer.last_ingest_result
    else:
        from refmatrix.ingest import ingest_path as _ip
        failed0 = getattr(writer, "gmd_pass_failures", 0)
        writer.gmd_anchors_removed = []      # this ingest's (task 31.1 R6)
        writer.gmd_memory_ownership_refused = []
        writer.gmd_files_skipped = []        # this ingest's (task 31.1 R2)
        writer.gmd_files_covered = 0
        n = _ip(writer, Path(path), source=source, semantic=semantic)
        failed = getattr(writer, "gmd_pass_failures", 0) - failed0
        removed = list(getattr(writer, "gmd_anchors_removed", []))
        res = {"entities": n, "gmd_pass_failed": failed,
               "gmd_pass_error": getattr(writer, "gmd_pass_last_error", None),
               "anchors_removed": len(removed), "anchors_removed_names": removed,
               "memory_ownership_errors":
                   list(getattr(writer, "gmd_memory_ownership_refused", [])),
               # the same fields the daemon's op returns (task 31.1 R2 `#r2-ingest`)
               "gmd_files_skipped": list(getattr(writer, "gmd_files_skipped", [])),
               "gmd_files_covered": int(getattr(writer, "gmd_files_covered", 0))}
    # Before a failure verdict: what the GMD pass removed is said either way.
    _say_anchors_removed(res)
    from refmatrix.ingest import gmd_pass_failure_message
    why = gmd_pass_failure_message(res, path)
    if why:
        raise click.ClickException(why)
    # A GMD doc the removal step refused per path (ruling L322; L325 (3) G1):
    # the rest of the ingest committed; the refusal is one `Error:` line and
    # exit 1 on both routes, as `rmx sync` says it (26.2 r2 #s2-1).
    refused = list((res or {}).get("memory_ownership_errors") or [])
    if refused:
        from refmatrix.sync import refusal_summary
        raise click.ClickException(f"ingest failed: {refusal_summary(refused)}")
    return n


def _replica_reader_path() -> Path:
    """Return the path to the current lock-free reader file.

    Resolution order (snapshot-first, symlink-last):
      1. `<root>/catalog.read.duckdb` — daemon-maintained snapshot
         (atomic tmp+rename file copy of the writer's catalog).
         Preferred — multi-process safe with no symlink indirection
         drift. The writer never holds this file open exclusively, so
         CLI processes can open it READ_ONLY without lock collision.
      2. `<root>/read_only.duckdb` — legacy symlink at the current
         inactive (reader) slot. Used only when the snapshot file is
         missing (pre-snapshot-tier stores, daemon cold-start before
         first write op).
      3. `<root>/active` marker + `catalog.{inactive}.duckdb` —
         fallback for pre-symlink stores that the daemon hasn't
         touched yet this run.
      4. Legacy `catalog.duckdb` for pre-rotation (pre-0.3.8) stores.

    Doesn't query the daemon — pure file-system lookup. Resolving the
    snapshot file directly (rather than the symlink) is what makes
    every read self-correcting: a stale symlink left over from a past
    daemon state can no longer route reads at the writer slot.
    """
    root = _root()
    snap = root / "catalog.read.duckdb"
    if snap.exists():
        return snap
    link = root / "read_only.duckdb"
    if link.exists() or link.is_symlink():
        return link
    marker = root / "active"
    if marker.exists():
        try:
            active = marker.read_text().strip()
            if active in ("A", "B"):
                inactive = "B" if active == "A" else "A"
                return root / f"catalog.{inactive}.duckdb"
        except OSError:
            pass
    return root / "catalog.duckdb"


def _should_via_replica(explicit_flag: bool) -> bool:
    """CLI prioritization: the read replica is the default for every read
    so reads bypass the daemon's `_store_lock` entirely (zero contention
    with bg watch flushes / ingest / writers).

    Resolution:
      1. Explicit `--via-replica` flag wins.
      2. Otherwise use the replica whenever its reader file exists
         (post-rotation-bootstrap stores). Falls back to the daemon /
         direct path only when there is no replica file yet.

    No environment-variable knob: the replica read path is self-healing
    (`_replica_read` relinks + retries on a lock conflict), so there's no
    reason to globally opt out of it."""
    if explicit_flag:
        return True
    try:
        return _replica_reader_path().exists()
    except Exception:
        return False


def _maybe_learn_grep_backstop(root, daemon_mod, ref, bundle, grep_backstop):
    """When the grep backstop fired (index miss → grep hit), fold its hits into
    a protected `query/<ref>` concept via the daemon writer so the next lookup
    is indexed and survives `prune_noise`. The read path (replica) can't write,
    so the CLI brokers the learn through the daemon. Best-effort: a read command
    never fails on a learn miss, and with no daemon up nothing is learned."""
    if not grep_backstop or not ref:
        return
    from refmatrix import learn_switch as _ls
    if not _ls.learning_enabled(root):
        # Checked before the hits are built, not just before the write: with
        # learning off there is no reason to walk the bundle at all.
        return
    grep_entries = bundle.groups.get("grep") or []
    if not grep_entries or not daemon_mod.ping(root):
        return
    hits: list[dict] = []
    for e in grep_entries:
        path = e.entity.path
        if not path:
            continue
        for ln in (e.lines or ([e.line] if e.line is not None else [])):
            hits.append({"file": path, "line": ln})
    if not hits:
        return
    _broker_learn_from_grep(root, ref, hits)


# How long the graph-learning ping may cost a READ that has already answered.
# Small on purpose: this runs AFTER the hits are printed, so every millisecond
# here is pure latency the user pays for nothing they asked for.
LEARN_BROKER_TIMEOUT_S = float(os.environ.get("RMX_LEARN_TIMEOUT_S") or 2.0)


def _broker_learn_from_grep(root: Path, pattern: str, hits: list,
                            *, want_result: bool = False):
    """Teach the graph what a grep found. Best-effort, BOUNDED, and never
    silent. Returns True when the daemon accepted the write.

    bug-049: three call sites each passed a timeout and inherited
    `daemon.call`'s default `retries=2`, so a daemon that could not answer a
    WRITE within the budget cost 3 x budget:

        call(timeout=10.0)            -> 30.16 s   (both grep brokers)
        call(timeout=30.0)            -> 90.15 s   (the context backstop)
        call(timeout=10.0, retries=0) -> 10.00 s

    That is the wall in `query.log`: 104 of 1,165 `grep-replica` calls pinned
    at 30,178-30,222 ms, 17% of them on 2026-09-16 alone, every one AFTER its
    results were already on stdout. Retrying a write three times multiplies
    the cost of precisely the condition that caused the failure -- a busy
    writer -- so the retry is wrong here, not merely expensive.

    The old `except Exception: pass` also made the graph quietly stop learning
    (CLAUDE.md#no-silent-failures). A dropped learn now says so on stderr,
    where it cannot corrupt stdout for a caller parsing grep output.
    """
    if not hits:
        return None if want_result else False
    # The toggle, checked HERE as well as at the call sites: this function is
    # the funnel both the grep fallback and the context backstop reach, so a
    # future caller that forgets to ask cannot teach the graph behind an
    # operator who switched learning off.
    from refmatrix import learn_switch as _ls
    if not _ls.learning_enabled(root):
        return None if want_result else False
    from refmatrix import daemon as _dmod

    if not want_result:
        # The default path: append and go. No socket, no lock, no wait — the
        # daemon's flush tick drains the queue coalesced, so N greps cost ONE
        # write instead of N (bug-049). A caller that needs to REPORT what was
        # learned falls through to the bounded RPC below.
        from refmatrix import learn_queue as _lq
        try:
            _lq.enqueue(root, pattern, hits)
            return True
        except Exception as e:  # noqa: BLE001 — named, never mute
            click.echo(
                f"# rmx: learn not queued ({type(e).__name__}) — the graph did "
                f"not record {len(hits)} hit(s) for {pattern!r}", err=True)
            return False

    try:
        if not _dmod.ping(root):
            return None if want_result else False
        resp = _dmod.call(root, "learn_from_grep", {
            "pattern": pattern, "hits": hits,
            "project_root": str(Path(root).parent),
        }, timeout=LEARN_BROKER_TIMEOUT_S, retries=0)
        if want_result:
            return resp.get("result") if resp.get("ok") else None
        return True
    except Exception as e:  # noqa: BLE001 — named, never mute; never fatal
        click.echo(
            f"# rmx: learn skipped ({type(e).__name__}) — the graph did not "
            f"record {len(hits)} hit(s) for {pattern!r}; the read is unaffected",
            err=True)
        return None if want_result else False


def _replica_store() -> Store:
    """Open the reader-slot catalog in read-only mode.

    Skips migrations / writes / repair. Used by `--via-replica` CLI ops
    so reads bypass the daemon's `_store_lock` entirely. The file is
    a snapshot (`catalog.read.duckdb`) the daemon regenerates shortly
    after each write op (snapshot-tier; writer rotation is dropped)."""
    path = _replica_reader_path()
    if not path.exists():
        raise click.ClickException(
            f"no replica file at {path}. Has the daemon bootstrapped "
            f"rotation? Run `rmx daemon start` and wait one refresh "
            f"cycle, or use `rmx replica refresh`."
        )
    s = Store(_root(), partition=_resolve_partition(), read_only=True)
    s.db_path = path
    atexit.register(s.close)
    return s


def _read_store() -> Store:
    """Snapshot-tier policy fix: return a Store usable for reads — prefers
    the daemon-maintained read-only reader slot (lock-free against the
    daemon's writer), falls back to the primary `_store()` only when the
    replica file isn't there yet (daemon down / fresh install).

    Use this in CLI read paths that previously did `s = _store();
    s._connect().execute(...)` and crashed with `Could not set lock on
    catalog.B.duckdb` when the daemon was up. Callers don't need to
    branch on daemon state — both shapes return a Store that supports
    read SQL through `._connect().execute(...)`."""
    rs = _reader_store()
    if rs is not None:
        return rs
    # No replica yet. A busy daemon holds the writer slot; a READ must not
    # open it and must not die with the WRITE control point's message
    # either (bsd-plan3-r4 #m-6: "reading the replica" followed by "writes
    # go through the daemon"). Absent → in-process; up → the daemon proxy.
    from refmatrix import verbs as _verbs
    try:
        st = _verbs.require_daemon(_root(), retries=0)
    except _verbs.VerbBusyError as e:
        raise click.ClickException(
            f"{e} — and there is no read replica yet (catalog.read.duckdb); a read "
            f"cannot open the writer slot under a busy daemon. Retry after the "
            f"daemon's first snapshot")
    except _verbs.VerbAbsentError:
        return _store()          # no daemon: the in-process store serves the read
    # UP without a replica (a store mid-ingest before its first snapshot):
    # `_store()` here is the daemon WRITE proxy, whose first read raised
    # 'no lock-free reader … snapshot not built' AFTER the caller had said
    # "reading the replica" (bsd-plan3-r5 #s-2, the r4 #m-6 contradiction
    # one simulation over). A read never goes to the proxy: one read-worded
    # error, before anything is printed.
    raise click.ClickException(
        f"daemon up pid={st.get('pid')} for {_root()} — and there is no read replica "
        f"yet (catalog.read.duckdb); a read cannot open the writer slot under a live "
        f"daemon. Retry after the daemon's first snapshot (`rmx replica refresh`)")


def _reader_store() -> Store | None:
    """Return a replica-backed read-only Store, or None when no usable
    replica is available.

    Resolution: replica reader slot only. The earlier fallback that
    attached read-only against the active catalog was incorrect —
    DuckDB's read-only open still acquires a shared file lock that
    conflicts with the daemon's exclusive write lock, raising
    `IOException: Could not set lock on file catalog.A.duckdb`.

    If the replica symlink points at the same file the daemon currently
    holds (a state seen during the bootstrap window or after certain
    swap-failure paths), the read-only attach raises IOException too.
    We catch it and return None so callers fall back to daemon RPC.

    Callers route to the daemon RPC when this returns None. The
    daemon-side read ops (`_op_memory_get/iter/search/recent`) hold
    `_store_lock` to serialize against `_refresh_replica_now`'s swap,
    so even the fallback path is race-free."""
    try:
        s = _replica_store()
    except click.ClickException:
        return None
    try:
        s._connect()  # surface IOException now, not at first query
    except Exception:
        try:
            s.close()
        except Exception:
            pass
        return None
    return s


def _is_lock_conflict(e: BaseException) -> bool:
    """True if `e` is a DuckDB cross-process file-lock conflict — the
    error raised when a read-only attach lands on the slot the daemon
    holds open read-write. Matched on message text (the driver raises a
    bare `IOException` with no dedicated subclass)."""
    msg = str(e)
    return "Conflicting lock" in msg or "set lock on file" in msg


def _replica_read(fn):
    """Run `fn(replica_store)` against the lock-free reader slot, with a
    self-healing bounded retry.

    The daemon's rotation keeps `read_only.duckdb` pointed at a slot it is
    NOT writing, and during a refresh it moves readers onto the freed slot
    BEFORE locking the one it catches up — so in steady state a reader
    never lands on a write-locked file. This wrapper covers the residual
    edges: a transiently drifted symlink, or the sub-millisecond window
    around a swap.

    On a DuckDB lock conflict: ask the daemon to re-point the link
    (`replica_relink`, lock-free on the daemon side) on the first miss,
    then retry on a fresh reader store with a short backoff, re-reading the
    (possibly just-swapped) symlink each attempt.

    No daemon-RPC fallback: a conflict that survives every attempt is a
    genuine fault, surfaced as a clean ClickException rather than the raw
    driver traceback. `fn` must do all work that touches the store (connect
    + query + render) so a retry re-runs cleanly — the lock error always
    fires at first connect, before any output is produced."""
    import time as _time
    from refmatrix import daemon as daemon_mod

    attempts = 5
    last: Exception | None = None
    for i in range(attempts):
        s = _replica_store()
        try:
            return fn(s)
        except Exception as e:
            if not _is_lock_conflict(e):
                raise
            last = e
            try:
                s.close()
            except Exception:
                pass
        if i == 0:
            # First miss → most likely a drifted symlink. Have the daemon
            # re-point it (cheap, no _store_lock on the daemon side).
            root = _root()
            if daemon_mod.ping(root):
                try:
                    daemon_mod.call(root, "replica_relink", {}, timeout=10.0)
                except Exception:
                    pass
        else:
            # Subsequent misses → ride out a swap window (sub-second).
            _time.sleep(0.1 * i)
    raise click.ClickException(
        "replica read hit a lock conflict that persisted after relinking "
        "and retries — the rotation reader slot may be mis-pointed. "
        "Run `rmx replica refresh`."
    ) from last


@click.group(cls=_RmxGroup, context_settings={"help_option_names": ["-h", "--help"]})
@click.version_option(__version__, "-V", "--version", prog_name="refmatrix")
@click.option(
    "--partition", "-p", default=None,
    help="Active partition name (overrides RMX_PARTITION and .refmatrix/partition).",
)
def main(partition: str | None):
    """Roaring-bitmap reference matrix for docs, code, concepts."""
    global _partition_override
    _partition_override = partition
    # Runs before any subcommand body (click invokes the group callback first), so a refused
    # store gets its one line before a command prints, writes or spawns anything (S1 R5).
    if click.get_current_context().invoked_subcommand != "mcp":
        _refuse_legacy_root()


def _refuse_legacy_root() -> None:
    """The legacy-catalog refusal (`store.refuse_legacy_catalog`, task S1 R5, 2026-11-19,
    rulings L182 and L190) for the store this invocation resolves, as one `Error:` line,
    exit 1, no traceback.

    Called from the group callback, i.e. before ANY command runs: `daemon start` exports its
    service binary and prints a note before it reads its root, and forks the daemon after, so
    a check inside the commands would come after output or after a spawn. One exemption:
    `rmx mcp`, whose server resolves a store per tool call (`mcp._resolve_root` refuses there,
    and the server keeps serving other stores).

    A working directory that is gone resolves no store here; the command that needs one fails
    at its own cwd read with its own `Error:` line (bug-212, `_RmxGroup`), and one that needs
    none (`rmx version`) still runs."""
    try:
        root = _root()
    except _workdir.WorkingDirectoryGone:
        return
    try:
        _store_mod.refuse_legacy_catalog(root)
    except _store_mod.LegacyCatalogError as exc:
        raise click.ClickException(str(exc)) from exc


# ---- init / info ----------------------------------------------------------


@main.command()
@click.option("--path", type=click.Path(file_okay=False, path_type=Path), default=None,
              help="Where to create .refmatrix/ (defaults to ./.refmatrix)")
@click.option("--hooks/--no-hooks", default=True,
              help="Install git + Claude Code hooks so the index stays "
                   "fresh on every commit and Edit/Write call.")
@click.option("--memory-hooks/--no-memory-hooks", default=True,
              help="Also install ADR-0001 Phase C memory hooks: "
                   "SessionStart recall, UserPromptSubmit recall, "
                   "PreCompact recent-recall. Templates documented at "
                   "docs/hooks/intuition-style-hooks.md.")
@click.option("--agents/--no-agents", default=True,
              help="In a project with no .claude/rmx-hooks.json, record the roster `all` "
                   "(--no-agents: `none`) and compose: the packaged agents into "
                   ".claude/agents/, slash commands into .claude/commands/, /save-state and "
                   "/recall-state into ~/.claude/commands/ (user level, shared by every "
                   "project). A project that has the file keeps its recorded roster.")
@click.option("--force", is_flag=True,
              help="Overwrite existing hook / agent / briefing / command files. A "
                   "user-level command (~/.claude/commands/save-state.md, recall-state.md) "
                   "is backed up before it is replaced.")
def init(path: Path | None, hooks: bool, memory_hooks: bool, agents: bool,
         force: bool):
    """Initialize a refmatrix in the given directory (default: cwd).

    By default also installs hooks and packaged subagent descriptions so
    the project is fully wired on first run. Pass --no-hooks / --no-agents
    to opt out.
    """
    project_root = (path or _cwd()).resolve()
    target = project_root / ".refmatrix"
    store_root = target.resolve()
    # If a daemon already owns this catalog, skip Store.init() — it would
    # try to acquire the DuckDB write lock and crash. The store is already
    # initialized (the daemon proves it).
    from refmatrix import verbs as _verbs
    # Busy is not absent (bug-212 r5, ch-bsd r4 m-5, L95, 2026-11-14): `daemon.ping` false
    # sent a daemon that is alive but not answering to the in-process route below, which
    # opens the writer slot under it. Only an ABSENT daemon may take that route.
    try:
        _verbs.require_daemon(store_root)
        daemon_up = True
    except _verbs.VerbBusyError as exc:
        raise click.ClickException(
            f"{exc} -- `rmx init` will not open the catalog in-process under it") from exc
    except _verbs.VerbAbsentError:
        daemon_up = False
    if daemon_up:
        console.print(
            f"[yellow]reusing[/] existing {store_root} (daemon pid present; "
            f"skipped catalog reinit)"
        )
    else:
        # Through `verbs.local_write`, the checked opener (bug-212 r4, ruling L72,
        # 2026-11-13): a re-init of a store whose catalog git tracks wrote the committed
        # file. `create=True`: a first init has no catalog yet. `local_write` closes the
        # handle before returning (task 3.7: a writer held for the life of the process
        # makes a later read-only open fail with bug-135's "Unique file handle conflict").
        def _init(st) -> dict:
            st.init()
            return {"partition": st.partition_name}
        try:
            out = _verbs.local_write(target, _init, partition=_resolve_partition(),
                                     create=True)
        except _verbs.VerbError as exc:
            raise click.ClickException(str(exc)) from exc
        console.print(f"[green]initialized[/] {store_root} (partition={out['partition']})")

    # task-H1.c D1/D3 (AC-10): `rmx init` and `install-hooks --apply --roster all` are one
    # engine. In a project with no flags file init records the roster (`all`, or `none` under
    # --no-agents) and the composition writes the agents and commands (the copy loop of
    # init_agents is gone). A project that already has a flags file keeps what it recorded:
    # one with no roster stays uncomposed (a consumer is composed in its H1.f window).
    from refmatrix import compose, instructions, stacks
    from refmatrix.hooks import install, install_composition
    roster = compose.init_roster(project_root, agents=agents)
    plan: list = []
    try:
        uncomposed = bool(agents and roster is None and compose.load(project_root) is None)
        if uncomposed:
            # bsd-h1c1 c-S1 (L334): the cores this branch writes are preflighted BEFORE
            # install() writes the git hooks and settings.json, so a refusal is true to its
            # "nothing was written" (install() preflights its own artifacts the same way)
            # bsd-h1c2 r1 B2 (bug-392): the user-level pair is checked and backed up here too
            compose.preflight_targets(project_root,
                                      compose.uncomposed_init_targets(project_root),
                                      force=force)
        if hooks:
            plan = install(
                project_root=project_root, refmatrix_root=store_root,
                git=True, claude=True, briefing=True, scope="project",
                apply=True, force=force, memory_hooks=memory_hooks, roster=roster,
            )
        elif agents:
            plan = install_composition(project_root, roster=roster, apply=True, force=force)
        if uncomposed:
            # An UNCOMPOSED project (a flags file, no roster: every fleet repo until its H1.f
            # window) keeps what `rmx init` always gave it: the packaged agents and commands,
            # missing files written, a differing copy kept unless --force. Without this the
            # first c1 build copied nothing there (the lead's review, 2026-11-26).
            from refmatrix.init_agents import install_agents, install_commands
            plan.append("rmx init: this project is not composed, so the packaged agents and "
                        "commands are installed as before (missing files; --force overwrites)")
            plan += install_agents(project_root=project_root, force=force)
            plan += install_commands(project_root=project_root, force=force)
    except compose.ComposeAtHome as exc:
        # bsd-h1c1 c-M2 (L334): name `rmx init`, which the user typed, not `--roster`
        raise click.ClickException(
            f"rmx init: {exc.where} is the user's home directory, not a project: rmx init "
            "composes a project's agents and commands and never writes them into "
            "~/.claude/agents or ~/.claude/commands. Run rmx init in a project directory; "
            "`rmx install-hooks --scope user` installs the user-level hooks") from exc
    except compose.ComposeRefused as exc:
        # bsd-h1c2 confirm MEH: the refusal names the command the user typed
        raise click.ClickException(exc.message("rmx init")) from exc
    except (instructions.CompileRefused, stacks.DetectionError) as exc:
        # task-I1.b1 #d3: a refused instruction unit stops the hook install, loudly; so does a
        # refused composition or a stack detection that could not run (task-H1.c).
        raise click.ClickException(str(exc)) from exc
    except ValueError as exc:
        raise click.ClickException(" ".join(str(exc).split())) from exc
    for line in plan:
        console.print(line, soft_wrap=True)


@main.command()
def info():
    """Print the active refmatrix version, root, and partition."""
    from refmatrix import __version__
    console.print(f"version:   {__version__}")
    console.print(f"root:      {_root()}")
    console.print(f"partition: {_resolve_partition()}")


@main.command()
@click.option("--from-dev", type=click.Path(path_type=Path), default=None,
              help="Promote a local dev tree's branch INTO this install instead "
                   "of pulling from GitHub (the dev->deploy ritual). "
                   "Fast-forward only.")
@click.option("--ref", default=None,
              help="Branch or tag to upgrade to (default: the install's current "
                   "branch; 'master' for --from-dev).")
@click.option("--check", is_flag=True,
              help="Dry-run: fetch and report current-vs-available version + "
                   "HEAD, mutating nothing.")
@click.option("--no-restart", is_flag=True,
              help="Skip the daemon restart after installing.")
def upgrade(from_dev, ref, check, no_restart):
    """Self-update this install: fast-forward its git tree, `pip install -e`,
    and restart the daemon, then report the version change.

    Default pulls from `origin/<branch>` (or `--ref`). `--from-dev <path>`
    promotes a local dev tree instead — the dev->deploy ritual, no GitHub
    round-trip. `--check` previews the change read-only. Merges are
    fast-forward only, so a divergent local tree is refused rather than
    rewritten.

    The restart targets the ACTIVE STORE (`_root()`), not the git tree being
    upgraded: handing the repo root to the restart reported `restarted=True`
    having restarted nothing (task 4.6 #b1-root, 2026-10-19)."""
    from refmatrix import upgrade as _up
    store = _root()
    try:
        _up.upgrade(from_dev=from_dev, ref=ref, check=check,
                    restart=not no_restart, log=console.print,
                    store_root=store if store.is_dir() else None)
    except _up.UpgradeError as e:
        raise click.ClickException(str(e))


@main.group()
def pairs():
    """Central df-filtered skip-pair inventory with document postings.

    The persisted form of the phrase-tabulation threshold work: pairs are
    mined with the SAME identity the phrase layer measured
    (`ingest.text_phrases`), filtered to df >= N (82% of raw pairs are hapax
    and can never link anything to anything), and stored with a bitmap of
    the documents containing each survivor. Cross-document coref reads it to
    find which documents share a rare pair."""


@pairs.command("compile")
@click.option("--min-df", type=int, default=3, show_default=True,
              help="Document-frequency floor a pair must reach to be kept. "
                   "3 is where the hapax tabulation put the knee.")
def pairs_compile(min_df):
    """Scan the partition's memories + docs and (re)build the inventory."""
    s = _store(write=True)
    r = s.compile_pairs(min_df=min_df)
    console.print(
        f"[green]compiled[/] scanned={r['scanned_docs']} "
        f"pairs={r['pairs_total']} hapax={r['hapax']} "
        f"kept={r['kept']} (df>={r['min_df']})")


@pairs.command("show")
@click.argument("pair_key")
def pairs_show(pair_key):
    """Documents containing PAIR_KEY (alphabetized `a_b` form)."""
    s = _store(write=False)
    ids = s.pair_docs(pair_key)
    if not ids:
        console.print("[dim]not in the compiled inventory "
                      "(below threshold, or never compiled)[/]")
        return
    con = s._connect()
    ph = ",".join("?" * len(ids))
    for r in con.execute(
        f"SELECT id, kind, name FROM entities WHERE id IN ({ph})", ids):
        console.print(f"  {r[0]}  [{r[1]}]  {r[2]}")


@main.group("coref")
def coref_group():
    """Pronoun dereferencing (coref.py). Within-doc resolution runs at
    ingest under RMX_INGEST_COREF=1; the subcommands here are the offline
    corpus-level passes."""


@coref_group.command("link")
@click.option("--min-shared", type=int, default=2, show_default=True,
              help="df-filtered pairs two documents must share before one "
                   "may serve as the other's antecedent source.")
def coref_link_cmd(min_shared):
    """Cross-document resolution: bind each document's doc-INITIAL
    unresolved pronouns to the dominant referent of its best pair_index
    neighbor. The only coref variant that can grow a candidate set -- it
    injects vocabulary the referring document does not contain. Run
    `rmx pairs compile` first; re-run after the corpus moves."""
    s = _store(write=True)
    r = s.link_cross_doc_coref(min_shared=min_shared)
    if r.get("note"):
        console.print(f"[yellow]{r['note']}[/]")
        return
    console.print(
        f"[green]linked[/] scanned={r['docs_scanned']} "
        f"linked={r['linked']} resolutions={r['resolutions']} "
        f"(min-shared={r['min_shared']}) — re-run `rmx embed` so the "
        f"dense vectors pick up the substitutions")


@main.command("ui")
@click.option("--port", type=int, default=None, help="HTTP port (default 7777).")
@click.option("--host", default="127.0.0.1", show_default=True)
@click.option("--no-browser", is_flag=True, help="Don't open a browser.")
def ui_cmd(port, host, no_browser):
    """Open the web UI (starts the hub if needed)."""
    try:
        import fastapi  # noqa: F401
        import uvicorn  # noqa: F401
    except ImportError:
        raise click.ClickException(
            "the web UI needs extra deps. Install with:\n"
            "    pip install 'refmatrix[ui]'"
        )
    from refmatrix import hub as hub_mod
    port = port or hub_mod.DEFAULT_PORT
    if not hub_mod.is_running():
        console.print("[dim]starting hub…[/]")
        hub_mod.spawn_hub(port=port, host=host)
    if not hub_mod.is_running():
        raise click.ClickException(f"hub failed to start (see {hub_mod.hub_log_path()})")
    url = f"http://{host}:{port}"
    console.print(f"[green]refmatrix hub UI[/] → {url}")
    if not no_browser:
        import webbrowser
        webbrowser.open(url)


@main.group()
def focus():
    """Short-term (working) memory — a per-project, isolated focus graph of
    what you're working on right now. Fixed-size ring + recency-weighted
    co-occurrence graph. Works with the daemon/hub stopped."""


def _resolve_stm_session(explicit: str | None = None, *, prefer_latest: bool = False,
                         purpose: str = "read") -> str:
    """Pick the STM session. `prefer_latest` routes through THE resolver
    (`verbs.resolve_session_source`, task 21.1 D1) with `purpose`: a `read` falls back to
    the newest ring (labelled), a `write` that does not resolve exits 2 with ONE stderr line
    naming the sources tried (D2) — never the newest ring. Without `prefer_latest`: an
    explicit --session, else $RMX_SESSION, else the bare "default"."""
    from refmatrix import stm as stm_mod
    if prefer_latest:
        return _resolve_stm_session_source(explicit, purpose=purpose)[0]
    if explicit:
        return explicit
    env = os.environ.get("RMX_SESSION")
    if env:
        return env
    return stm_mod.session_id()


def _resolve_stm_session_source(explicit: str | None = None, *,
                                purpose: str = "read") -> "tuple[str, str]":
    """`(session, source)` through the ONE resolver; a refused write exits 2 with one
    stderr line (task 21.1 AC-4 (a))."""
    from refmatrix import verbs as _verbs
    try:
        return tuple(_verbs.resolve_session_source(_root(), explicit, purpose=purpose))
    except _verbs.SessionUnresolved as e:
        click.echo(f"rmx: {e}", err=True)
        raise SystemExit(2)


# The label a read surface prints when its ring is the newest one on disk, not a resolved
# session (task 21.1 R9: the `read` tail).
# One string, owned by the recall-state renderer (`handoff.recall_state_blocks`, task 25.1).
from refmatrix.handoff import NEWEST_RING_LABEL as _NEWEST_RING_LABEL  # noqa: E402


def _stm(session: str | None = None, *, prefer_latest: bool = False, purpose: str = "read"):
    from refmatrix import stm as stm_mod
    return stm_mod.Stm(_root(), _resolve_stm_session(session, prefer_latest=prefer_latest,
                                                     purpose=purpose))


@focus.command("record")
@click.option("--kind", type=click.Choice(["input", "tool", "rmx", "result"]),
              default="tool")
@click.option("--terse", required=True, help="Terse one-line event text.")
@click.option("--ref", "refs", multiple=True, help="Explicit ref (repeatable).")
def focus_record(kind, terse, refs):
    """Append an event to short-term memory (used by hooks)."""
    ev = _stm().record(kind, terse, refs=list(refs) or None)
    console.print(f"[dim]stm[/] {ev['kind']}: {', '.join(ev['refs']) or '—'}")


def _focus_verb(**kw) -> dict:
    """Run one `rmx_focus` action for a `focus` subcommand (task 3.7 #fam-focus, C2: the
    command parses options, CALLS the verb, renders its dict). A refused write (task 21.1
    D2) exits 2 with ONE stderr line naming the sources tried; any other verb error is a
    ClickException with the verb's words."""
    from refmatrix import verbs as _verbs
    try:
        return _verbs.focus(_root(), partition=_resolve_partition(), **kw)
    except _verbs.SessionUnresolved as e:
        click.echo(f"rmx: {e}", err=True)
        raise SystemExit(2)
    except _verbs.VerbError as e:
        raise click.ClickException(str(e)) from e


def _session_label(res: dict) -> str:
    """` (newest ring; not resolved)` when the verb fell back to the newest ring (task 21.1
    R9: the `read` tail is labelled, never passed off as the resolved session)."""
    return f" {_NEWEST_RING_LABEL}" if res.get("session_source") == "latest" else ""


@focus.command("tail")
@click.option("-n", type=int, default=20, show_default=True)
@click.option("-s", "--session", default=None,
              help="Session id to read. Default: active Claude session.")
def focus_tail(n, session):
    """Show recent short-term events (defaults to the active session)."""
    res = _focus_verb(action="tail", n=n, session=session)
    label = _session_label(res)
    rows = res.get("events") or []
    if not rows:
        click.echo(f"no focus events (session {res.get('session')}){label}")
        return
    click.echo(f"session {res.get('session')}{label}")
    for ev in rows:
        task = f" [dim]({ev['task']})[/]" if ev.get("task") else ""
        console.print(f"[dim]{ev.get('ts', '')}[/] [cyan]{ev.get('kind', '')}[/]{task}: "
                      f"{ev.get('terse', '')}")


@focus.command("context")
@click.option("--top", type=int, default=20, show_default=True)
@click.option("-s", "--session", default=None,
              help="Session id to read. Default: active Claude session.")
@click.option("--max-bytes", "max_bytes", type=int, default=None,
              help="UTF-8 byte cap of the output, whole lines only in render order, with a "
                   "one-line omitted trailer. Default: refmatrix.hook_budget's "
                   "focus_context entry (the SessionStart resume hook passes no flag).")
def focus_context(top, session, max_bytes):
    """Show the current focus mini-graph (recency-weighted)."""
    from rich.markup import escape as _esc
    from rich.text import Text as _Text
    from refmatrix import hook_budget as _hb, verbs as _verbs
    try:
        cap = _hb.resolve("focus_context", max_bytes)
    except ValueError as e:
        raise click.ClickException(str(e)) from e
    sess = _resolve_stm_session(session, prefer_latest=True)
    s = _stm(sess)
    # Pull a wider slice, then drop shell-token noise at render time so a graph
    # polluted by pre-noise-fix events (the ring isn't retroactively cleaned)
    # still displays the real symbols. _ss_clean_focus is the shared filter.
    # The graph comes from the verb (what rmx_focus returns); the L<n>
    # provenance below is CLI rendering over the same ring.
    fres = _verbs.focus(_root(), top=max(top * 3, 30), session=sess,
                        partition=_resolve_partition())
    g = fres["graph"]
    nodes = _ss_clean_focus(g["nodes"], limit=top)
    if not nodes:
        console.print("[yellow]no focus yet[/]")
        return
    # Task 25.1 R0b (2026-11-11): every line below is one BLOCK of markup, fitted as plain
    # text to `cap` UTF-8 bytes in render order (the resume hook printed 3,300 B uncapped on
    # the fixture's ring, beside the recall and the curator line on the same SessionStart).
    lines: list[str] = [
        f"[bold]focus[/] · {g['events']} events · session {_esc(str(g['session']))}",
        "[dim]L<n> = line in the full log; `rmx focus show <n>` for depth[/]",
    ]
    # Everything below renders the VERB's result (what rmx_focus returns), so
    # an MCP caller and this command see the same dialogue / milestones /
    # L<n> provenance (ch-bsd plan-3 r2 #s-3).
    last_line: dict[str, int] = fres.get("last_line") or {}
    # Intent thread — the dialogue: user inputs (UserPromptSubmit) interleaved
    # with my replies (Stop → `say`). Short prompts ("deploy") extract no refs
    # so they're invisible in the ref-graph below; the dialogue gives the graph
    # its "why" and makes a bare "yes" legible against what I'd just proposed.
    dialogue = fres.get("dialogue") or []
    if dialogue:
        lines.append("[bold]intent[/] [dim](dialogue + reasoning)[/]")
        _marks = {"input": "[magenta]▸[/]", "say": "[green]◂[/]",
                  "reason": "[blue]✎[/]"}
        for d in dialogue[-7:]:
            k = d["kind"]
            mark = _marks.get(k, " ")
            dim = "" if k == "input" else "[dim]"
            undim = "" if k == "input" else "[/]"
            lines.append(f"  {mark} {dim}{_esc(d['terse'][:84])}{undim} [dim]L{d['line']}[/]")
    # Milestones — git ops captured with their output (commit/push/merge/...).
    gits = fres.get("milestones") or []
    if gits:
        lines.append("[bold]milestones[/] [dim](git)[/]")
        for m in gits[-6:]:
            lines.append(f"  [yellow]⎇[/] [dim]{_esc(m['terse'][:84])}[/] [dim]L{m['line']}[/]")
    # Per-row +1 neighbors from the focus edges (co-occurrence within the
    # rolling window) — the graph structure, not just the ranked list. Noise
    # neighbors are dropped so a row points only at real symbols.
    nbr: dict[str, list[tuple[float, str]]] = {}
    for ed in g.get("edges", []):
        a, b, w = ed["source"], ed["target"], ed["weight"]
        if b.lower() not in _SS_FOCUS_NOISE:
            nbr.setdefault(a, []).append((w, b))
        if a.lower() not in _SS_FOCUS_NOISE:
            nbr.setdefault(b, []).append((w, a))
    lines.append("[bold]graph[/]")
    for nd in nodes:
        tops = sorted(nbr.get(nd["name"], []), reverse=True)[:3]
        arrow = ("  [dim]→[/] " + ", ".join(_esc(n) for _, n in tops)) if tops else ""
        ln = last_line.get(nd["name"])
        lref = f"  [dim]L{ln}[/]" if ln else ""
        lines.append(f"  {nd['weight']:>5.2f}  [cyan]{_esc(nd['name'])}[/] "
                     f"[dim]{_esc(str(nd['kind']))} ×{nd['count']}[/]{arrow}{lref}")
    plain = [_Text.from_markup(ln).plain + "\n" for ln in lines]
    # One byte held back for the newline written after a trailer: the cap is on what is
    # PRINTED (2026-11-13).
    f = _hb.fit_blocks(plain, max(1, cap - 1), trailer=lambda n: f"+{n} line(s) omitted to fit {cap} B; "
                                                     f"`rmx focus context --max-bytes N` "
                                                     f"for more")
    if console.is_terminal:
        for ln in lines[:f.kept]:
            console.print(ln, soft_wrap=True)
        if f.dropped:
            console.print(f"[dim]{_esc(f.text.rstrip(chr(10)).splitlines()[-1])}[/]")
        return
    click.echo(f.text, nl=False)
    if not f.text.endswith("\n"):
        click.echo("")


@focus.command("export")
@click.option("-s", "--session", default=None,
              help="Session id to export. Default: active Claude session.")
@click.option("-o", "--out", type=click.Path(path_type=Path), default=None,
              help="Write to a file instead of stdout.")
@click.option("--json", "as_json", is_flag=True, help="Emit raw JSONL events.")
def focus_export(session, out, as_json):
    """Dump the FULL session focus log — every event, untrimmed. The ring file
    is never trimmed, so the complete context is always retrievable here.
    `-o/--out` and `--json` are CLI-only render options: the `rmx_focus` export
    action returns the line-numbered events and never writes a file (task 3.7 r3 M1)."""
    res = _focus_verb(action="export", session=session)
    events = res.get("events") or []
    if as_json:
        text = "\n".join(json.dumps({k: v for k, v in e.items() if k != "line"})
                         for e in events)
    else:
        lines = [f"# focus log · session {res.get('session')} · {len(events)} events", ""]
        # Line-numbered (1-based) so the L<n> refs in `focus context` resolve.
        for e in events:
            task = f" ({e['task']})" if e.get("task") else ""
            lines.append(f"{e['line']:>5}: {e.get('ts', '')} [{e.get('kind', '')}]{task} "
                         f"{e.get('terse', '')}")
        text = "\n".join(lines)
    if out:
        Path(out).write_text(text + "\n")
        console.print(f"[green]exported[/] {len(events)} events → {out}")
    else:
        click.echo(text)


@focus.command("show")
@click.argument("line", type=int)
@click.option("-s", "--session", default=None,
              help="Session id. Default: active Claude session.")
@click.option("-C", "--context", "ctx", type=int, default=0,
              help="Also show ±N surrounding events.")
def focus_show(line, session, ctx):
    """Show the full event(s) at a log line (the L<n> refs in `focus context`)
    — untruncated terse + refs + task. -C N widens the window for depth."""
    res = _focus_verb(action="show", line=line, context=ctx, session=session)
    for e in res.get("events") or []:
        i = e.get("line")
        mark = "[bold]►[/]" if i == res.get("line") else " "
        task = f" [dim]({e['task']})[/]" if e.get("task") else ""
        console.print(f"{mark} [dim]L{i}[/] [dim]{e.get('ts', '')}[/] "
                      f"[cyan]{e.get('kind', '')}[/]{task}")
        console.print(f"    {e.get('terse', '')}")
        if e.get("refs"):
            console.print(f"    [dim]refs: {', '.join(e['refs'])}[/]")


@focus.command("topics")
@click.option("--top", type=int, default=60, show_default=True,
              help="Graph nodes to cluster.")
@click.option("-s", "--session", default=None,
              help="Session id. Default: active Claude session.")
def focus_topics(top, session):
    """Cluster the session into topics — its distinct threads of work — as a
    timeline. Each topic shows its symbols + the L<n> range into the full log,
    so you can follow the session's evolution topically and drill via
    `focus show`."""
    res = _focus_verb(action="topics", top=top, session=session)
    topics = res.get("topics") or []
    if not topics:
        console.print("[yellow]no topics yet[/]")
    else:
        console.print(f"[bold]topics[/] · {res.get('events_total', 0)} events · "
                      f"session {res.get('session')}")
        for t in topics:
            lo, hi = t.get("first_line"), t.get("last_line")
            rng = f"L{lo}–L{hi}" if lo is not None else ""
            console.print(f"[bold]● {t['lead']}[/] [dim]{rng}[/]")
            console.print(f"    [dim]{', '.join((t.get('members') or [])[:8])}[/]")
    _echo_pointer_clauses(res.get("anomalies") or [])


def _echo_pointer_clauses(clauses: "list[str]") -> None:
    """`rmx focus topics`' LAST line: the scoped pointer-error clauses of this root (task 21.1
    D6, round-7 #m-4 (b)) — also when there are no topics, since a session whose pointer
    never resolved is exactly the one with an empty or wrong ring. Raw `click.echo`: the
    clauses carry a path and backticks that rich markup would mangle."""
    if clauses:
        click.echo("pointer errors: " + " | ".join(clauses))


@focus.command("summarize")
@click.option("-s", "--session", default=None,
              help="Session id. Default: active Claude session.")
@click.option("--timeout", type=float, default=60.0, show_default=True,
              help="Seconds to wait for the daemon write when promoting; the "
                   "Stop hook passes 5 so a busy daemon never holds the turn.")
@click.option("--promote", is_flag=True,
              help="Write the digest to durable memory (the STM→LTM bridge).")
@click.option("--global", "is_global", is_flag=True,
              help="Promote to the shared cross-project global store.")
def focus_summarize(session, promote, is_global, timeout):
    """Condense the session's STM (topics + milestones + intent arc) into a
    compact digest. --promote writes it to durable memory so the transient
    focus graduates to LTM. Lighter than `save-state` (STM-only, no git/repo).

    --timeout bounds the daemon write. The Stop hook runs this every turn;
    on 2026-09-14 it took 55 s / 15 s / 6 s while the daemon was busy with a
    bridge ingest and a post-commit sync (bsd-plan2-r2 #s-1). A hook must not
    hold the turn for the store: past the bound it fails loud and the next
    PreCompact / save-state promote catches up.

    A BUSY daemon no longer fails the hook (task-hook-writes-queue, L212, 2026-11-24;
    bug-309: 72 of 136 promotes timed out at 8.04 s on a held writer, each a hook error).
    The project promote goes through `verbs._write_or_local(queue="hook_writes")`: ONE probe
    classifies the daemon; up -> one dial bounded by what is left of --timeout minus
    `ENQUEUE_RESERVE_S`; busy, or a dial that times out -> the digest (with the session's
    active subject) is appended to the store's hook-writes spool, `queued: <name>` and
    `QUEUED_WRITE_MSG` are printed and the exit is 0; the daemon applies it on its next drain.
    Absent still refuses (exit 1, no spool entry); refused, undiallable and an enqueue that
    fails stay loud (exit 1 with the cause)."""
    import time as _time
    # The deadline FIRST, before any probe (R11.4, round 12 m5): the probe's cost comes out
    # of --timeout, so the dial's budget is what is really left.
    deadline = _time.monotonic() + float(timeout)
    s = _stm(session, prefer_latest=True)
    digest = _focus_digest(s)
    if not promote:
        click.echo(digest)
        return
    import re as _re
    slug = _re.sub(r"[^A-Za-z0-9]+", "", s.session)[:12] or "default"
    name = f"focus_summary_{slug}"
    args = {"name": name, "content": digest, "mtype": "session/digest",
            "tags": [f"session:{s.session}", "summary"],
            "metadata": {"title": f"Session summary {s.session[:8]}"},
            "protected": False}
    if is_global:
        # THE global write path, under --timeout (task 3.6 #r11-amend, ch-bsd
        # plan-3 r11 #obs-summarize-global, 2026-10-19): this called
        # `hub.global_call` directly — unbudgeted (60 s x 3) under a hook that
        # promises --timeout, and bypassing `verbs.global_write`'s up / busy /
        # absent classification (an absent global daemon is started inside the
        # budget, a held one is busy, never spawned over). The global legs are
        # outside the hook-writes queue (R11 non-goal).
        from refmatrix import verbs as _verbs
        try:
            res = _verbs.global_write("memory_add", args, timeout=float(timeout))
        except _verbs.VerbError as e:
            raise click.ClickException(
                f"promote --global: {e} — the next PreCompact / save-state promote "
                f"catches up") from e
        eid = res.get("id")
    else:
        from refmatrix import verbs as _verbs
        root = _root()
        # The authoring time, stamped into the ONE payload the dial and the queued entry
        # share (R11.3 item 2): whichever lands second is skipped by `add_memory`'s guard.
        args["updated_at"] = _time.time()
        subj = s.get_subject()
        label = (subj.get("label") or subj.get("subject")) if subj else None
        try:
            res = _verbs._write_or_local(
                root, "memory_add", args, timeout=float(timeout), local=None,
                partition=_resolve_partition(), queue=_verbs.HOOK_WRITES_QUEUE,
                deadline=deadline, subject=label, origin="stop-hook")
        except _verbs.VerbAbsentError as e:
            # Store-through-daemon (constitution VII): the Stop hook runs
            # this every turn; opening the active slot from a CLI process
            # while a daemon may hold it is how the 2026-09-14 lock crashes
            # started. Refuse loudly instead (plan-2 Q4). An absent daemon
            # will not drain a queue either, so nothing is queued.
            raise click.ClickException(
                f"daemon not running for {root} — `focus summarize --promote` "
                f"writes durable memory through the daemon; start it "
                f"(`rmx daemon start`) or run `rmx focus summarize` without "
                f"--promote to print the digest only") from e
        except _verbs.VerbError as e:
            # Refused, undiallable, or a spool that could not take the entry: worded by
            # the verb (the transport classifier / the enqueue), never a queued success.
            raise click.ClickException(
                f"promote: {e} — the next PreCompact / save-state promote "
                f"catches up") from e
        if res.get("queued"):
            # Plain echo, not rich: the name and the message carry no markup to parse.
            # The subject filing rides in the entry; nothing else to do this turn.
            click.echo(f"queued: {res['queued']}")
            click.echo(_verbs.QUEUED_WRITE_MSG.format(name=res["queued"]))
            return
        eid = res.get("id")
    console.print(f"[green]promoted[/] {name} (id={eid}) — recall with "
                  f"`rmx memory recall summary` or `rmx context {name}`")
    if not is_global:
        # ONE deadline covers the whole hook path — the subject filing is two
        # more daemon calls and each gets only what is left of --timeout
        # (bsd-plan2-r3 #b-1: 180 s with a subject set; r4 #m-3: additive
        # per-call budgets were up to 3 x --timeout).
        _file_under_active_subject(s, eid, timeout=float(timeout), retries=0,
                                   daemon_up=True, deadline=deadline)


def _file_under_active_subject(s, leaf_eid: "int | None", *,
                               timeout: float = 60.0, retries: int = 2,
                               daemon_up: "bool | None" = None,
                               deadline: "float | None" = None) -> None:
    """If the session has an active subject, file a just-promoted artifact
    under it (`part-of`) so the subject indexes it. `timeout`/`retries`
    bound BOTH daemon calls; with `deadline` (monotonic) each call gets only
    the time that is left, so the whole command never exceeds the caller's
    budget. A failure is loud (ClickException), never a quiet `pass` — the
    promote already landed and the operator must know the subject index
    does not reach it. A daemon REFUSAL (ok:false) is named as such; only a
    timeout is "not confirmed" (bsd-plan2-r4 #m-4)."""
    import socket as _socket
    import time as _time
    if not leaf_eid:
        return
    subj = s.get_subject()
    if not subj:
        return
    label = subj.get("label") or subj.get("subject")

    def _left() -> float:
        if deadline is None:
            return timeout
        return max(0.05, min(timeout, deadline - _time.monotonic()))
    op = "subject_upsert"
    try:
        sid = _subject_upsert(label, timeout=_left(), retries=retries,
                              daemon_up=daemon_up)
        if sid:
            op = "subject_link"
            _subject_link(int(leaf_eid), int(sid), timeout=_left(), retries=retries,
                          daemon_up=daemon_up)
    except (TimeoutError, _socket.timeout, OSError) as e:
        # Typed and worded by THE classifier, as a WRITE (task 3.6
        # #r11-amend, ch-bsd plan-3 r11 #s-1, 2026-10-19): this said "the
        # daemon may still complete it" for a refused socket too — the claim
        # `write=True` exists to make only for a timeout — 75 lines below the
        # `memory_add` leg r10 fixed, two wrappers deep from the dial.
        from refmatrix import verbs as _verbs
        c = _verbs.classify_transport_error(e, op=op, root=_root(), timeout=timeout,
                                            write=True)
        raise click.ClickException(
            f"promoted id={leaf_eid} but subject filing under {label!r}: {c} — "
            f"`rmx focus subject` / `rmx memory recall --subject {label}` to "
            f"verify") from e
    except json.JSONDecodeError as e:
        # An empty or truncated reply: the daemon died or restarted mid-request.
        # A transport failure, worded by THE classifier — not a refusal (task 3.7
        # R53, ch-bsd plan-3 r12 #m-2: the catch-all below called it "refused").
        from refmatrix import verbs as _verbs
        c = _verbs.classify_transport_error(e, op=op, root=_root(), timeout=timeout,
                                            write=True)
        raise click.ClickException(
            f"promoted id={leaf_eid} but subject filing under {label!r}: {c} — "
            f"`rmx focus subject` / `rmx memory recall --subject {label}` to "
            f"verify") from e
    except RuntimeError as e:
        # Exactly what `_subject_upsert` / `_subject_link` raise for an answered
        # `ok:false` — the one case that IS a refusal (task 3.7 R53).
        raise click.ClickException(
            f"promoted id={leaf_eid} but the daemon refused the subject filing "
            f"under {label!r}: {e} — `rmx focus subject` to inspect") from e
    console.print(f"[dim]  filed under subject {label}[/]")


@focus.command("note")
@click.argument("text")
def focus_note(text):
    """Record a deliberate reasoning note into STM — the WHY behind a decision,
    a hypothesis, or a tradeoff. My extended-thinking blocks are redacted from
    the transcript, so this is the only reliable way the reasoning survives the
    session (see the briefing's 'Capture your reasoning' rule). Refs in the
    note enter the focus graph."""
    from refmatrix import verbs as _verbs
    # bug-109 r2 #s-2: let the verb resolve, so a guessed session is labelled, not "explicit".
    # Task 21.1 D2: an unresolved write is refused — exit 2, ONE stderr line naming the
    # sources tried, nothing written to any ring.
    try:
        ev = _verbs.focus_note(_root(), text, session=None)
    except _verbs.SessionUnresolved as e:
        click.echo(f"rmx: {e}", err=True)
        raise SystemExit(2)
    console.print(f"[blue]✎ noted[/]  [dim]{', '.join(ev['refs'][:6]) or '—'}[/]")


@focus.command("composite")
@click.option("--k", default=3, type=int, show_default=True,
              help="Max topic clusters to render.")
@click.option("--max-tokens", default=1200, type=int, show_default=True,
              help="Floor budget; autoscales up with session depth to a "
                   "ceiling unless --no-autoscale.")
@click.option("--no-expand", is_flag=True,
              help="STM focus only — skip long-term graph expansion.")
@click.option("--no-autoscale", is_flag=True,
              help="Fixed budget (disable session-depth autoscaling).")
@click.option("--session", default=None,
              help="Session id. Default: active Claude session (the one resolver).")
def focus_composite(k, max_tokens, no_expand, no_autoscale, session):
    """Emit a GMD topic-composite subgraph of the current STM focus.

    Splits the session's focus graph — the running aggregate of every
    prompt+result — into its dominant topic threads and fuses each with its
    long-term graph neighborhood. This is the same block `scan-prompt` injects
    each turn; call it to pull the composite on demand."""
    res = _focus_verb(action="composite", k=k, max_tokens=max_tokens, no_expand=no_expand,
                      no_autoscale=no_autoscale, session=session)
    if res.get("composite"):
        click.echo(res["composite"])
    else:
        console.print(
            f"[dim]no STM topic composite for session {res.get('session')} "
            "(empty focus or no multi-node topic yet)[/]")


@focus.command("promote-edges")
@click.option("--min-weight", "min_w", type=float, default=None,
              help="Co-occurrence count a pair must reach to be promoted. "
                   "Default: RMX_PROMOTE_MIN_WEIGHT (3).")
@click.option("--max-edges", type=int, default=200, show_default=True,
              help="Cap per run. A focus graph of N nodes carries O(N^2) "
                   "edges; an unbounded run could bury the structural graph "
                   "in weak associations.")
@click.option("--session", default=None, help="Session id (default: latest).")
@click.option("--dry-run/--apply", "dry_run", default=True, show_default=True,
              help="Preview by default — this writes to the durable graph.")
@click.option("-y", "--yes", is_flag=True, help="Skip the confirm on --apply.")
def focus_promote_edges(min_w, max_edges, session, dry_run, yes):
    """Promote recurring STM co-occurrence into durable `co-occurs` edges.

    Every prompt's refs are already cliqued into the session's focus graph,
    with the pair weight bumped once per co-occurrence — so the working graph
    accumulates "these keep coming up together" and then throws it away when
    the session ends. This moves the pairs that recurred often enough into the
    long-term graph.

    `co-occurs` is deliberately its own verb, never `related-to`: that one is
    authored in GMD documents and carries editorial intent, and folding
    machine-derived co-occurrence into it would make a curated edge
    indistinguishable from an accident of phrasing. It is also purely
    associative, so it never touches the structural edges (`calls`, `defines`,
    `imports`) the symbolic retrieval floor is built on.

    Ranked by LIFT (`w / (freq_a * freq_b)`), not raw weight — raw weight
    crowns whatever file the workflow touches constantly (a version bump
    co-occurs with everything and means nothing).
    """
    args = {"dry_run": dry_run, "max_edges": max_edges, "sample": 20}
    if min_w is not None:
        args["threshold"] = min_w
    # bug-109 r1 #s-3: resolve HERE. The daemon has neither $CLAUDE_PID nor a claude ancestor,
    # so a session it resolves itself is always the newest ring, another session's whenever two
    # run at once; this is a durable write.
    args["session"] = _resolve_stm_session(session, prefer_latest=True)
    if not dry_run and not yes:
        click.confirm(
            "Write co-occurs edges into the durable graph?", abort=True)
    res = _memory_daemon_call("promote_edges", args, timeout=300.0)
    if not res.get("ok"):
        raise click.ClickException(res.get("error", "daemon error"))
    r = res["result"]
    n = r.get("promoted") or r.get("would_promote") or 0
    verb = "promoted" if not dry_run else "would promote"
    console.print(
        f"{verb} [bold]{n}[/] edge(s) "
        f"(threshold {r.get('threshold')}, "
        f"{r.get('skipped_below_threshold', 0)} below, "
        f"{r.get('skipped_ungated', 0)} unresolved/gated)"
    )
    for pair in r.get("pairs", [])[:20]:
        a, b, w = pair
        console.print(f"  [dim]w={w:>5}[/]  {a}  <->  {b}")


@focus.command("rebuild")
@click.option("--all", "all_rings", is_flag=True,
              help="Sweep every ring in the store's STM dir (not just the "
                   "active session).")
@click.option("--session", "session", default=None,
              help="Rebuild one ring by session/partition key (stem of its "
                   ".jsonl). Ignored when --all.")
@click.option("--root", "root_override", default=None,
              help="STM lives under <root>/stm. Defaults to this project's "
                   ".refmatrix. Pure file op — no daemon needed — so this can "
                   "target any store's rings.")
@click.option("--dry-run", is_flag=True,
              help="Report what WOULD be dropped without rewriting any graph.")
@click.option("--keep-ambient", is_flag=True,
              help="Do NOT drop ambient turns (hub/bus channel + notification "
                   "prompts). Default drops them.")
@click.option("--keep-junk", is_flag=True,
              help="Do NOT drop shape-junk refs (ids, hex, deep tmp paths). "
                   "Default drops them.")
def focus_rebuild(all_rings, session, root_override, dry_run,
                  keep_ambient, keep_junk):
    """Recompute focus graph(s) from the event ring, purging machine noise older
    ingests admitted — ambient turns (`<channel …>` hub/bus messages,
    system/task notifications recorded as `input`) and shape-junk refs. The ring
    is left intact (full provenance); only the maintained focus graph is
    rewritten. Use --all to remediate an entire store, --dry-run to preview."""
    from refmatrix import stm as stm_mod
    root = Path(root_override) if root_override else _root()
    d = stm_mod.stm_dir(root)
    if not d.is_dir():
        console.print(f"[dim]no STM at {d}[/]")
        return
    if all_rings:
        stems = sorted(
            p.stem for p in d.glob("*.jsonl") if not p.name.endswith(".tmp"))
    elif session:
        stems = [session]
    else:
        stems = [_resolve_stm_session(None, prefer_latest=True, purpose="write")]
    if not stems:
        console.print("[dim]no rings to rebuild[/]")
        return
    tag = "[yellow]DRY-RUN[/] " if dry_run else ""
    tot_ev = tot_amb = tot_ref = rewritten = 0
    for stem in stems:
        s = stm_mod.Stm(root, session=stem, subject="")
        st = s.rebuild_focus(
            drop_ambient=not keep_ambient, drop_junk=not keep_junk,
            dry_run=dry_run)
        tot_ev += st["events"]
        tot_amb += st["dropped_events"]
        tot_ref += st["dropped_refs"]
        if st["dropped_events"] or st["dropped_refs"]:
            rewritten += 1
            console.print(
                f"{tag}[cyan]{stem[:40]}[/]  events={st['events']} "
                f"[red]−{st['dropped_events']}amb[/] "
                f"[red]−{st['dropped_refs']}junk[/] "
                f"→ nodes={st['nodes']} edges={st['edges']}")
    verb = "would rewrite" if dry_run else "rewrote"
    console.print(
        f"{tag}[bold]{len(stems)} rings scanned[/] · {verb} {rewritten} · "
        f"events={tot_ev} dropped_ambient={tot_amb} dropped_junk={tot_ref}")


@focus.command("detour")
@click.argument("label", required=False)
def focus_detour(label):
    """Soft branch detour — bookmark the current focus before chasing a
    related-but-off-task tangent, so you can rewind to it with `focus return`.
    No git, no stash; just a focus return-point on the L-ref'd log."""
    m = _focus_verb(action="detour", label=label)
    console.print(f"[magenta]⤴ detour[/] [bold]{m['label']}[/]  "
                  f"[dim]return-point at L{m.get('line')} · /return to rewind[/]")


@focus.command("detours")
@click.option("-s", "--session", default=None,
              help="Session id. Default: active Claude session.")
def focus_detours(session):
    """List open soft-detour return-points (most recent first)."""
    marks = _focus_verb(action="detours", session=session).get("detours") or []
    if not marks:
        console.print("[yellow]no open detours[/]")
        return
    for m in marks:
        console.print(f"[bold]{m['index']}[/] {m['label']}  [dim]L{m.get('line')} · "
                      f"{m.get('ts')}[/]")


@focus.command("return")
@click.argument("selector", required=False)
def focus_return(selector):
    """Return from a soft detour — rewind focus to the bookmark. Default = most
    recent; SELECTOR (index from `focus detours` or label substring) returns
    from a specific detour. The tangent stays in the full log."""
    r = _focus_verb(action="return", selector=selector)
    if r.get("returned") is None:
        console.print(f"[yellow]{r.get('error') or 'no open detours'}[/]")
        return
    console.print(f"[green]⤶ returned[/] from [bold]{r['returned']}[/] "
                  f"[dim](L{r.get('line')}, {r.get('remaining', 0)} detour(s) left)[/]")
    if r.get("focus"):
        console.print(f"  [dim]focus: {', '.join(r['focus'][:8])}[/]")


@focus.command("clear")
@click.option("-s", "--session", default=None,
              help="Session id to clear. Default: the resolved active session.")
def focus_clear(session):
    """Clear short-term memory + task stack for this session.

    The session resolves like every STM write (task 3.7 #fam-focus-clear): an
    unresolved one is refused, never the literal `default` ring."""
    res = _focus_verb(action="clear", session=session)
    console.print(f"[green]focus cleared[/] (session {res.get('session')})")


# ---- subjects (ADR-0002): a named STM partition + durable LTM container ----
def _subject_upsert(label: str, *, timeout: float = 60.0, retries: int = 2,
                    daemon_up: "bool | None" = None) -> "int | None":
    """Upsert the durable subject node, daemon-or-inproc. Routes to the same
    partition as promoted digests so `part-of` edges resolve. Raises on a
    daemon that does not answer within the budget. `daemon_up` lets a caller
    that already classified the daemon skip a second full-cost ping."""
    from refmatrix import daemon as daemon_mod
    if daemon_up if daemon_up is not None else daemon_mod.ping(_root()):
        resp = _memory_daemon_call("subject_upsert", {"label": label},
                                   timeout=timeout, retries=retries)
        if not resp.get("ok"):
            raise RuntimeError(resp.get("error", "subject_upsert failed"))
        return resp.get("result", {}).get("id")
    return _store().upsert_subject(label)["id"]


def _subject_link(leaf_id: int, subject_id: int, *, timeout: float = 60.0,
                  retries: int = 2, daemon_up: "bool | None" = None) -> None:
    """File a leaf memory under a subject (part-of), daemon-or-inproc.
    Raises on failure — the caller decides how loud (the Stop hook: a
    ClickException; save-state: `filed_subject_error` in its result)."""
    from refmatrix import daemon as daemon_mod
    if daemon_up if daemon_up is not None else daemon_mod.ping(_root()):
        resp = _memory_daemon_call(
            "subject_link", {"leaf_id": leaf_id, "subject_id": subject_id},
            timeout=timeout, retries=retries)
        if not resp.get("ok"):
            raise RuntimeError(resp.get("error", "subject_link failed"))
    else:
        _store().link_part_of(leaf_id, subject_id)


@focus.command("change-subject")
@click.argument("label")
@click.option("-s", "--session", default=None,
              help="Session id. Default: active Claude session.")
def focus_change_subject(label, session):
    """Set the active SUBJECT — a named STM partition + durable LTM container
    for a thread of work. Focus events accrue to this subject; promoted
    digests / save-state handoffs file under it (`part-of`) so the thread is
    recallable across sessions. Idempotent for the same label."""
    from refmatrix import verbs as _verbs
    try:
        rec = _verbs.change_subject(_root(), label, session=session)
    except _verbs.VerbError as exc:
        # One `Error:` line (bug-212 r4, ruling L82, 2026-11-13): a refused in-process
        # subject write (a catalog git tracks) or a busy daemon, never a traceback.
        raise click.ClickException(str(exc)) from exc
    console.print(
        f"[green]subject[/] {rec['label']} "
        f"[dim](slug={rec['subject']}, id={rec.get('id')})[/] — focus scoped; "
        f"promotes file under it")


@focus.command("subject")
@click.option("-s", "--session", default=None,
              help="Session id. Default: active Claude session.")
def focus_subject(session):
    """Show the active subject for this session (or none)."""
    cur = _focus_verb(action="subject", session=session).get("subject")
    if not cur:
        console.print("[yellow]no active subject[/] (bare session ring) — set one "
                      "with `rmx focus change-subject \"<label>\"`")
        return
    console.print(f"[bold]{cur.get('label')}[/]  [dim](slug={cur.get('subject')}, "
                  f"since {cur.get('ts')})[/]")


@focus.command("subjects")
def focus_subjects():
    """List durable subjects in this project (newest-active first) with leaf
    counts — the cross-session map of pursuits.

    Read from the memory partition `change-subject` writes; a daemon refusal
    fails loudly (task 3.7 #fam-focus-subjects)."""
    rows = _focus_verb(action="subjects").get("rows") or []
    if not rows:
        console.print("[yellow]no subjects yet[/] — `rmx focus change-subject "
                      "\"<label>\"`")
        return
    t = Table("subject", "leaves", "updated", "id")
    for r in rows:
        t.add_row(r.get("label") or r.get("name"), str(r.get("leaves", 0)),
                  str(r.get("updated_at") or ""), str(r.get("id")))
    console.print(t)


@focus.command("clear-subject")
@click.option("-s", "--session", default=None,
              help="Session id. Default: active Claude session.")
def focus_clear_subject(session):
    """Unset the active subject (revert to the bare session ring). The durable
    subject node + its filed leaves are untouched."""
    res = _focus_verb(action="clear_subject", session=session)
    console.print("[green]subject cleared[/]" if res.get("cleared")
                  else "[yellow]no active subject[/]")


@focus.command("size")
@click.option("-s", "--session", default=None,
              help="Session id to read. Default: active Claude session.")
def focus_size(session):
    """Show the STM ring size + current event count."""
    s = _stm(session, prefer_latest=True)
    console.print(f"size={s.size}  events={len(s.all_events())}  "
                  f"session={s.session}  (set RMX_STM_SIZE to change)")


def _last_assistant_text(transcript_path: str) -> str:
    """Extract the most recent assistant message text from a Claude Code
    transcript JSONL. Each line is `{type, message:{role, content:[...]}}`;
    we want the last `type==assistant` with text blocks (tool-only turns are
    skipped). Returns collapsed whitespace, '' on any failure."""
    import re as _re
    try:
        lines = Path(transcript_path).read_text().splitlines()
    except OSError:
        return ""
    for ln in reversed(lines):
        try:
            d = json.loads(ln)
        except json.JSONDecodeError:
            continue
        if d.get("type") != "assistant":
            continue
        msg = d.get("message")
        content = msg.get("content") if isinstance(msg, dict) else None
        if isinstance(content, str):
            text = content
        elif isinstance(content, list):
            text = " ".join(b.get("text", "") for b in content
                            if isinstance(b, dict) and b.get("type") == "text")
        else:
            text = ""
        text = _re.sub(r"\s+", " ", text).strip()
        if text:
            return text
    return ""


import re as _re_mod
# A git MILESTONE (bug-318) is a ref-moving git verb that the command RAN as a command (not a
# `git ...` inside a quoted string, an echo, a grep pattern, a `rmx focus note`) and that moved
# HEAD or a ref (`_git_ref_sig` differs from before the call). Read-only and non-moving verbs
# are not milestones.
_GIT_MILESTONE_VERBS = ("commit", "push", "merge", "rebase", "checkout", "switch", "tag",
                        "reset", "revert", "cherry-pick", "pull")
# The tokenizer and the directory walk live in `shell_calls` (task-I1.b3, 2026-11-26; lead
# ruling on RED's trap 21): the instruction dispatcher judges `where` on the same walk, so it is
# one helper, and only the milestone filter below is this side's.
from refmatrix import shell_calls as _shell_calls  # noqa: E402
_CONTENT_VERBS = ("commit", "merge", "cherry-pick", "revert")


def _git_milestone_calls(cmd: str, cwd: str = "") -> "list[tuple[str, str]]":
    """(verb, repo dir) for EVERY ref-moving git verb `cmd` runs as a command, in order. The
    repo is where that call runs: `cwd`, moved by the `cd`/`pushd` before it in the same chain
    or subshell (a `( ... )` restores it), then by each `-C <path>` of the call (`~` expanded,
    relative to the directory so far): `shell_calls.calls`, filtered to the milestone verbs."""
    return [(c.git_verb, c.repo) for c in _shell_calls.calls(cmd, cwd)
            if c.git_verb in _GIT_MILESTONE_VERBS]


def _git_milestone_subcmd(cmd: str) -> str | None:
    c = _git_milestone_calls(cmd)
    return c[0][0] if c else None


def _git_ref_sig(repo: str) -> str:
    """HEAD plus every ref, as one string: it changes iff a commit, merge, reset, checkout,
    tag, pull or push moved something. RAISES when the state cannot be read (git missing, a
    timeout, not a repo): the caller records that, it never means "nothing moved"."""
    import hashlib
    import subprocess
    h = subprocess.run(["git", "-C", repo, "rev-parse", "HEAD"], capture_output=True,
                       text=True, timeout=5)
    refs = subprocess.run(["git", "-C", repo, "for-each-ref"], capture_output=True,
                          text=True, timeout=5)
    if h.returncode or refs.returncode or not h.stdout.strip():
        raise RuntimeError(f"git exit {h.returncode}/{refs.returncode} in {repo}")
    return f"{h.stdout.strip()}:{hashlib.sha1(refs.stdout.encode()).hexdigest()[:12]}"


def _git_head_line(repo: str) -> str:
    """`<short-sha> <subject>` of HEAD, read from git, never from a command's output.
    RAISES when it cannot be read."""
    import subprocess
    r = subprocess.run(["git", "-C", repo, "log", "-1", "--format=%h %s", "HEAD"],
                       capture_output=True, text=True, timeout=5)
    if r.returncode or not r.stdout.strip():
        raise RuntimeError(f"git log exit {r.returncode} in {repo}")
    return r.stdout.strip()


def _tool_output_text(resp) -> str:
    """Flatten a PostToolUse tool_response to text (Bash → stdout+stderr)."""
    if isinstance(resp, dict):
        return ((resp.get("stdout") or "") + "\n"
                + (resp.get("stderr") or "")).strip()
    if isinstance(resp, str):
        return resp.strip()
    return ""


def _git_diff_summary(repo: str) -> "tuple[str, list[str]]":
    """(diffstat summary, changed files) for the just-created HEAD commit.
    Captured right after a milestone so the event carries WHAT changed; the
    changed files become refs so they enter the focus graph as real signal."""
    import subprocess
    try:
        r = subprocess.run(
            ["git", "-C", repo, "show", "--stat", "--format=", "HEAD"],
            capture_output=True, text=True, timeout=5)
    except Exception:
        return "", []
    lines = [ln for ln in r.stdout.splitlines() if ln.strip()]
    summary = lines[-1].strip() if lines and "changed" in lines[-1] else ""
    files = [ln.split("|")[0].strip() for ln in lines if "|" in ln]
    return summary, files[:10]


# Line comments the codebase actually uses. `--` would collide with diff
# metadata, so SQL comments are matched only with following whitespace.
_COMMENT_RE = _re_mod.compile(r"^\+\s*(#|//|\*|--\s)")
# Comment lines that carry no rationale: directives, noqa pragmas, shebangs,
# and section rules like `# ----------`.
_COMMENT_NOISE_RE = _re_mod.compile(
    r"^(#!|#\s*(type:|noqa|pragma|pylint|ruff|fmt:|isort:|-{3,}|={3,})"
    r"|//\s*(eslint|@ts-|prettier))"
)


def _git_commit_rationale(repo: str) -> str:
    """The commit message BODY (everything after the subject line).

    The densest rationale an agent produces, and structurally mandatory — it
    gets written to finish the task, not because someone asked for memory.
    `_git_diff_summary`'s sibling event kept only the subject (the first line
    of `git commit` output), discarding exactly the part that says WHY."""
    import subprocess
    try:
        r = subprocess.run(
            ["git", "-C", repo, "log", "-1", "--format=%B", "HEAD"],
            capture_output=True, text=True, timeout=5)
    except Exception:
        return ""
    parts = (r.stdout or "").split("\n", 1)
    body = parts[1].strip() if len(parts) > 1 else ""
    # Drop trailers (Co-Authored-By, Signed-off-by, …) — provenance, not why.
    keep = [ln for ln in body.splitlines()
            if not _re_mod.match(r"^[A-Z][A-Za-z-]+-[Bb]y:\s", ln.strip())]
    return "\n".join(keep).strip()


def _git_added_comments(repo: str, limit: int = 12) -> "tuple[list[str], list[str]]":
    """(rendered `file: comment` lines, files that gained them) for HEAD.

    Where the LOCAL why lives: a comment sits next to the code it explains, and
    in this codebase writing one is near-mandatory by style. Mined from the
    diff rather than requested, so it costs no new discipline."""
    import subprocess
    try:
        r = subprocess.run(
            ["git", "-C", repo, "show", "--unified=0", "--no-color",
             "--format=", "HEAD"],
            capture_output=True, text=True, timeout=5)
    except Exception:
        return [], []
    out: list[str] = []
    files: list[str] = []
    cur = ""
    for ln in (r.stdout or "").splitlines():
        if ln.startswith("+++ b/"):
            cur = ln[6:].strip()
            continue
        if not _COMMENT_RE.match(ln):
            continue
        text = ln[1:].strip().lstrip("#/*- ").strip()
        if not text or _COMMENT_NOISE_RE.match(ln[1:].strip()):
            continue
        if len(text) < 12:      # `ok`, `TODO`, closing markers — no rationale
            continue
        out.append(f"{cur}: {text}" if cur else text)
        if cur and cur not in files:
            files.append(cur)
        if len(out) >= limit:
            break
    return out, files[:10]


def _is_ambient_prompt(text: str) -> bool:
    """True for machine-injected turns that are NOT user intent: hub/bus channel
    messages (`<channel …>`) and system/task notifications. Claude Code delivers
    these as 'user' prompts in the UserPromptSubmit envelope, but they carry no
    topical signal — recording them pollutes the STM focus graph (and every
    downstream topic composite), so the input hook skips them."""
    t = (text or "").lstrip()
    return (
        t.startswith("<channel")
        or t.startswith("<task-notification")
        or t.startswith("[SYSTEM NOTIFICATION")
    )


def _tool_call_key(d: dict) -> str:
    """Stable id pairing a PreToolUse with its PostToolUse. Prefers the
    harness-supplied tool_use_id; falls back to a hash of (tool, input) so the
    pairing still works on envelopes that omit it."""
    tid = d.get("tool_use_id") or d.get("toolUseId")
    if isinstance(tid, str) and tid:
        return tid
    import hashlib
    raw = json.dumps(
        [d.get("tool_name"), d.get("tool_input")], sort_keys=True, default=str)
    return "h:" + hashlib.sha1(raw.encode("utf-8", "replace")).hexdigest()[:16]


_TEXTLESS_TOOLS = ("Agent", "Task", "SendMessage")


def _tool_event_fields(d: dict) -> tuple[str, list[str], str | None]:
    """(terse, refs, detail) for one tool envelope — shared by the pre and post
    hooks so a parked call and its completion describe themselves identically.

    `refs` is the graph-facing token set (file paths only, explicitly passed so
    `record()` never ref-extracts a whole command line). `detail` is the
    verbatim action — the command string, the grep pattern — which `terse`
    drops as soon as any path ref is extractable."""
    tool = d.get("tool_name") or "tool"
    if tool in _TEXTLESS_TOOLS or str(tool).startswith("mcp__"):
        # Task U1 D2c (bug-326): a spawn's prompt, a message's text and an MCP call's input
        # never reach the ring (nor the in-flight sidecar): the tool name only.
        return str(tool), [], None
    ti = d.get("tool_input") or {}
    refs: list[str] = []
    fp = ti.get("file_path")
    if isinstance(fp, str):
        refs.append(fp)
    for e in (ti.get("edits") or []):
        if isinstance(e, dict) and isinstance(e.get("file_path"), str):
            refs.append(e["file_path"])
    cmd = ti.get("command")
    if not refs and isinstance(cmd, str):
        from refmatrix import stm as _stm_mod
        refs = [m for m in _stm_mod._PATH_RE.findall(cmd)
                if ("/" in m or "." in m)][:8]
    if isinstance(cmd, str) and cmd.strip():
        detail = cmd.strip()
    elif isinstance(ti, dict) and ti:
        # Grep/Read/Glob and friends: keep the structured input, minus bulk
        # payloads that would swamp the ring.
        slim = {k: v for k, v in ti.items()
                if k not in ("content", "new_string", "old_string", "edits")}
        detail = json.dumps(slim, default=str) if slim else None
    else:
        detail = None
    terse = f"{tool} {' '.join(refs) or (cmd or '')}".strip()[:300]
    return terse, refs, detail


def _hook_write_pointer(stm_mod, root: Path, session: str, *, hook: str) -> "int | None":
    """bug-109 / task 21.1 D3-D4: name `session` for the Claude process that owns this hook,
    so the long-lived MCP server (spawned before any /clear) and Bash-tool CLI runs resolve
    the CURRENT session. Every focus hook ends in `2>/dev/null || true`, so a failure is
    recorded in the user-level pointer-error log, never only printed (r1 #b-1). Returns the
    owner pid (None when none was found)."""
    owner = None
    try:
        owner, status = stm_mod.owner_lookup()
        if owner:
            stm_mod.write_pid_pointer(owner, session, root=root, hook=hook)
        else:
            reason = "owner-lookup-failed" if status == "failed" else "no-owner"
            if not stm_mod.record_pointer_error(reason, root=root, owner=None,
                                                session=session, hook=hook):
                stm_mod.say_unrecorded(reason, who="rmx focus hook")
    except OSError as e:
        click.echo(f"rmx focus hook: session pointer not written: {e}", err=True)
        # D8, 21.1 r1 #s2: every site consumes the False and says it, in one wording.
        if not stm_mod.record_pointer_error("write-failed", root=root, owner=owner,
                                            error=str(e), session=session, hook=hook):
            stm_mod.say_unrecorded("write-failed", who="rmx focus hook")
    return owner


def _hook_stdin_text(what: str) -> str:
    """The hook envelope on stdin as text, decoded here as strict UTF-8 so bytes that are not
    UTF-8 are ONE `Error: <what>: ...` line and exit 1, not a `UnicodeDecodeError` traceback
    from `sys.stdin.read()` under a UTF-8 locale (SELF_AUDIT q-loud, L178: a failure outside
    the class the handler names). Used by task-I1.b2's two hook commands."""
    data = sys.stdin.buffer.read()
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError as e:
        raise click.ClickException(f"{what}: the hook envelope is not UTF-8 ({e})") from None


def _focus_hook_compact_marker(stm_mod, root: Path) -> None:
    """`rmx focus hook --event compact-marker` (task 10.3 R1/R4, task-I1.b2 D1-D3, ADR 0007
    #once). Its own entry on PreCompact and on SessionStart(`compact|clear`); the dispatch
    inside `--event session-start` that 10.3 f1 named is NOT built (D1): 10.3 R4 exits non-zero
    on a failed write, a SessionStart command that fails loses its stdout, and that entry's
    stdout is the pointer-error surfacing.

    The event comes from the envelope (RED's trap 7): `PreCompact` writes `precompact`;
    `SessionStart` writes its `source` when that is `compact` or `clear`; anything else
    (`resume`, `startup`, another event) writes nothing and exits 0 (10.3 f4). An `agent_id`
    in the envelope (a subagent or teammate: the lead's `session_id` plus its own id,
    bug-307) writes that context's own marker (D3).

    Silent on stdout (D2). Loud on failure: an envelope with no session, or a write that
    fails, is ONE stderr line and exit 1, never 2 (bug-308), never a traceback. A store root
    that does not exist writes nothing (no store is created; no reader exists there). No
    daemon call: one file write."""
    raw = _hook_stdin_text("compaction marker not written")
    env = stm_mod.read_hook_envelope(raw, root=root, hook="focus hook compact-marker",
                                     require_session=True, prose_ok=False)
    d = env.envelope
    if d is None:
        raise SystemExit(1)             # read_hook_envelope said why, in one line
    ev = d.get("hook_event_name")
    if ev == "PreCompact":
        source = "precompact"
    elif ev == "SessionStart" and d.get("source") in ("compact", "clear"):
        source = str(d["source"])
    else:
        return
    if not root.is_dir():
        return
    agent_id = d.get("agent_id") or None
    try:
        stm_mod.mark_compaction(root, str(d["session_id"]), source=source,
                                agent_id=str(agent_id) if agent_id else None)
    except (OSError, ValueError) as e:
        click.echo(" ".join(f"Error: compaction marker not written: "
                            f"{type(e).__name__}: {e}".split()), err=True)
        raise SystemExit(1) from None


@focus.command("hook")
@click.option("--event",
              type=click.Choice(["input", "tool", "tool-pre", "say", "session-start",
                                 "compact-marker"]),
              required=True, help="Which Claude Code hook is firing.")
def focus_hook(event):
    """Record a short-term event from a Claude Code hook envelope on stdin.

    UserPromptSubmit → --event input; PreToolUse → --event tool-pre;
    PostToolUse → --event tool; Stop → --event say (records my last assistant
    message so STM holds the full dialogue, not just the user's half);
    SessionStart → --event session-start (task 21.1 D4: re-points this Claude
    process's session pointer on startup/resume/clear/compact, BEFORE the first
    prompt, migrates this root's bug-109 files once, surfaces the pointer-error
    rows of this owner and of this root's ended sessions on stdout, and prunes
    dead processes' files).

    `compact-marker` (task 10.3 R1 with task-I1.b2 D1-D3; PreCompact, and SessionStart with
    matcher `compact|clear`, each its OWN generated entry): writes this context's compaction
    marker (`stm.mark_compaction`) and prints nothing on stdout (every PreCompact stdout byte
    is a summary instruction, C1). A failed write is one `Error:` line and exit 1.

    `tool-pre` parks the call in a sidecar instead of appending to the ring —
    the matching `tool` clears it, and anything still parked at the next
    `input` is folded in as an `abandoned` event. That is the only way a tool
    call which hung, was denied, or killed the session reaches the timeline. The session id from the envelope
    groups STM per Claude session. The envelope is read by `stm.read_hook_envelope`
    (D9): an unreadable envelope or one with no session id is ONE stderr line plus a
    recorded row (the generated entries end `2>/dev/null || true`, so the row is the
    durable channel), then exit 0 so the hook never blocks."""
    from refmatrix import stm as stm_mod
    root = _root()
    if event == "compact-marker":
        _focus_hook_compact_marker(stm_mod, root)
        return
    env = stm_mod.read_hook_envelope(sys.stdin.read(), root=root, hook=f"focus hook {event}",
                                     require_session=True, prose_ok=False)
    d = env.envelope
    if d is None:
        return
    session = str(d["session_id"])
    if event == "session-start":
        owner = _hook_write_pointer(stm_mod, root, session,
                                    hook=f"session-start:{d.get('source') or 'unknown'}")
        if d.get("source") in ("compact", "clear") and not d.get("agent_id"):
            # Task U1 L291 (7) S2: the context boundary goes in the ring, one event per
            # compaction, so `rmx telemetry --use` bounds EVERY context of the session (the
            # marker file keeps only the newest). A subagent's compaction bounds its own
            # context, not the lead's ring. `t` is the sub-second epoch (`ts` is cut to the
            # second).
            stm_mod.Stm(root, session).record(
                "mark", f"compaction: {d['source']}", refs=[],
                extra={"compaction": str(d["source"]), "t": time.time()})
        out, err = stm_mod.session_start_surfacing(root, owner)
        for line in out:
            click.echo(line)
        for line in err:
            click.echo(line, err=True)
        return
    # task-I1.b3 #d9 (C13): a capture write that fails (an unwritable `stm/`) is ONE
    # `Error:` line and exit 1, never a traceback and never swallowed: with the
    # `instructions` option on, the generated entry counts it in `hook_failures.jsonl`.
    try:
        s = stm_mod.Stm(root, session)
        if event == "tool-pre":
            terse, refs, detail = _tool_event_fields(d)
            cmd = (d.get("tool_input") or {}).get("command")
            # bug-318: the ref state BEFORE a command that runs a ref-moving git verb, so the
            # post hook can tell a milestone (something moved) from a failed or no-op verb.
            sig = None
            if isinstance(cmd, str):
                sig = {}
                for _verb, prepo in _git_milestone_calls(cmd, d.get("cwd") or str(_root().parent)):
                    if prepo.startswith("?"):
                        continue
                    try:
                        sig[prepo] = _git_ref_sig(prepo)
                    except Exception as e:  # noqa: BLE001 -- the post hook records it, visibly
                        sig[prepo] = f"!{type(e).__name__}"
                sig = sig or None
            s.inflight_begin(_tool_call_key(d), terse=terse, refs=refs,
                             detail=detail, sig=sig)
            return
        if event == "input":
            # Task 21.1 R9, in THIS order: (1) bug-109's pointer write, (2) the pre-prompt
            # snapshot — the FIRST state change, for every non-empty prompt, ambient included,
            # because the parallel recall / scan hooks read the ring and the graph this hook
            # changes; (3) the sweep of parked calls; (4) the input record (non-ambient only).
            _hook_write_pointer(stm_mod, root, session, hook="input")
            prompt = env.prompt
            if prompt:
                s.snapshot_pre_prompt(prompt)
            # Top of a turn: anything still parked from the previous one never
            # completed. Fold it in before recording the new prompt so the
            # abandoned call sits in front of it on the timeline. A failure is said and
            # recorded (`sweep-failed`), never swallowed.
            try:
                s.inflight_sweep()
            except Exception as e:  # noqa: BLE001 — reported and recorded below
                click.echo(f"rmx focus hook: in-flight sweep failed: {type(e).__name__}: {e}",
                           err=True)
                owner, _ = stm_mod.owner_lookup()
                if not stm_mod.record_pointer_error("sweep-failed", root=root, owner=owner,
                                                    error=f"{type(e).__name__}: {e}",
                                                    session=session):
                    stm_mod.say_unrecorded("sweep-failed", who="rmx focus hook")
            if prompt and not _is_ambient_prompt(prompt):
                s.record("input", prompt[:300], extra={"prompt_sha": stm_mod.prompt_sha(prompt)})
        elif event == "say":
            # Stop hook: capture my reply from the transcript. refs=[] keeps it
            # text-only (visible in the intent thread) without admitting prose
            # tokens into the focus graph.
            text = _last_assistant_text(d.get("transcript_path") or "")
            if text:
                s.record("say", text[:300], refs=[])
        else:
            parked = s.inflight_end(_tool_call_key(d)) or {}
            terse, refs, detail = _tool_event_fields(d)
            tool = d.get("tool_name") or "tool"
            ti = d.get("tool_input") or {}
            cmd = ti.get("command")
            # Git milestones (bug-318): EVERY ref-moving git call the command ran, each judged in
            # the repo it ran in; recorded as `<verb> <short-sha> <subject>` read from git, never
            # from the output. Nothing is guessed (L221: STM capture is a memory path): a state that
            # cannot be read, before or after, is recorded as such; only a read that shows no
            # movement drops the event.
            calls = (_git_milestone_calls(cmd, d.get("cwd") or str(_root().parent))
                     if isinstance(cmd, str) else [])
            per_repo: "dict[str, str]" = {}
            for verb, repo in calls:       # one event per repo: the verb that carries content
                if repo not in per_repo or (per_repo[repo] not in _CONTENT_VERBS
                                            and verb in _CONTENT_VERBS):
                    per_repo[repo] = verb
            parked_sig = parked.get("sig")
            if not isinstance(parked_sig, dict):   # parked by an older build: a str
                parked_sig = {}
            recorded = False
            for repo, sub in per_repo.items():
                if repo.startswith("?"):
                    s.record("git", f"{sub} (repo unknown: {repo[1:]})"[:300], refs=[], detail=detail)
                    recorded = True
                    continue
                before = parked_sig.get(repo)
                try:
                    after = _git_ref_sig(repo)
                except Exception as e:  # noqa: BLE001
                    s.record("git", f"{sub} (ref state unreadable: {type(e).__name__})"[:300],
                             refs=[], detail=detail)
                    recorded = True
                    continue
                if before is None:
                    s.record("git", f"{sub} (ref state before unknown: no PreToolUse record)"[:300],
                             refs=[], detail=detail)
                    recorded = True
                    continue
                if before.startswith("!"):
                    s.record("git", f"{sub} (ref state before unreadable: {before[1:]})"[:300],
                             refs=[], detail=detail)
                    recorded = True
                    continue
                if after == before:
                    continue
                try:
                    terse = f"{sub} {_git_head_line(repo)}"
                except Exception as e:  # noqa: BLE001
                    terse = f"{sub} (head unreadable: {type(e).__name__})"
                diff_refs: list[str] = []
                if sub in ("commit", "merge", "cherry-pick", "revert"):
                    diff_refs = _git_diff_summary(repo)[1]
                s.record("git", terse[:300], refs=diff_refs, detail=detail)
                recorded = True
                # Harvest the WHY from the two channels that are already mandatory,
                # rather than asking the agent to volunteer it (a `focus note` the
                # agent must remember to call is, empirically, not called). A merge
                # is skipped: its body is generated, not authored.
                if sub in ("commit", "cherry-pick", "revert"):
                    body = _git_commit_rationale(repo)
                    if body:
                        head = body.splitlines()[0].strip()
                        s.record("reason", f"why {sub}: {head}"[:300],
                                 refs=diff_refs, detail=body)
                    comments, cfiles = _git_added_comments(repo)
                    if comments:
                        s.record(
                            "reason",
                            f"comments added ({len(comments)}): "
                            f"{comments[0]}"[:300],
                            refs=cfiles or diff_refs,
                            detail="\n".join(comments),
                        )
            if recorded:
                return
            s.record("tool", terse, refs=refs, detail=detail)
    except OSError as e:
        raise click.ClickException(" ".join(f"focus hook {event}: STM not written: "
                                            f"{type(e).__name__}: {e}".split())) from None


@main.group()
def task():
    """Pushdown task stack — track interrupted work when tangents get
    explored. Push snapshots the current focus; pop restores it."""


def _task_verb(action: str, *, session: "str | None" = None, **kw) -> dict:
    """Every `rmx task` subcommand is a render over verbs.task — the same
    ring (`verbs.resolve_session_source`, purpose by action) reads and writes."""
    from refmatrix import verbs as _verbs
    try:
        return _verbs.task(_root(), action=action,
                           session=session, **kw)
    except _verbs.VerbError as e:
        raise click.ClickException(str(e))


@task.command("push")
@click.argument("desc")
def task_push(desc):
    """Push a task (snapshots current focus)."""
    # prefer_latest so a plain-shell push lands in the SAME session ring the
    # readers (`list`/`current`) resolve to — otherwise push writes the bare
    # "default" session while list reads the active Claude session and the
    # stack looks empty across invocations.
    r = _task_verb("push", desc=desc)
    console.print(f"[green]▸[/] {r['current']}  [dim]depth={r['depth']}[/]")


@task.command("pop")
@click.argument("selector", required=False)
def task_pop(selector):
    """Pop a stash and restore ITS focus (git-stash semantics). Default = top;
    SELECTOR (a 1-based index from `task list`, or a desc substring) pops out
    of order."""
    r = _task_verb("pop", selector=selector)
    if r["popped"] is None:
        msg = r.get("error") or "task stack empty"
        console.print(f"[yellow]{msg}[/]")
        return
    console.print(f"[green]✓[/] resumed: {r['popped']}  [dim]depth={r['depth']}[/]")
    if r.get("restored_focus"):
        console.print(f"  [dim]focus: {', '.join(r['restored_focus'][:8])}[/]")


@task.command("list")
@click.option("-s", "--session", default=None,
              help="Session id to read. Default: active Claude session.")
def task_list(session):
    """Show the stash stack with 1-based indices (top = 1 = most recent)."""
    stack = _task_verb("list", session=session)["tasks"]
    if not stack:
        console.print("[yellow]no tasks[/]")
        return
    for i, t in enumerate(reversed(stack), 1):
        marker = "[green]▸[/]" if i == 1 else " "
        console.print(f"{marker} [bold]{i}[/] {t['desc']}  [dim]{t['ts']}[/]")


@task.command("current")
@click.option("-s", "--session", default=None,
              help="Session id to read. Default: active Claude session.")
def task_current(session):
    """Show the current (top) task."""
    t = _task_verb("current", session=session)["current"]
    console.print(t["desc"] if t else "[yellow](none)[/]")


@task.command("swap")
def task_swap():
    """Swap the top two tasks."""
    r = _task_verb("swap")
    console.print(f"[green]current:[/] {r['current']}" if r["swapped"]
                  else "[yellow]need ≥2 tasks to swap[/]")


@main.group()
def bus():
    """Agent message bus (hub-hosted). Intra-project (proj:<name>:<topic>) +
    inter-project (global:<topic>) pub/sub for live agent coordination."""


def _require_hub():
    from refmatrix import hub as hub_mod
    if not hub_mod.is_running():
        raise click.ClickException("hub not running — start it with `rmx hub start`")
    return hub_mod


@main.group("refine")
def refine_grp():
    """Review promotion candidates queued from the bus + the GMD curator.

    Candidates accumulate in the hub's refinement queue and are what the
    `global:queues` alert counts as `refinement_pending`. Accepting one writes
    the suggested memory into its scope's store (daemon-routed); rejecting
    drops it. Both are terminal — a candidate leaves `pending` either way.
    """


def _refine_rows(status: str) -> list[dict]:
    """The hub's refinement queue through `verbs.refine_rows` (THE hub boundary): a hub
    refusal is a ClickException, never an empty list (task 3.7 #fam-refine)."""
    from refmatrix import verbs as _verbs
    try:
        return _verbs.refine_rows(status)
    except _verbs.VerbError as e:
        raise click.ClickException(str(e)) from e


def _refine_pick(cand_id: str, rows: list[dict]) -> dict:
    """An id or unambiguous id prefix → one candidate (`verbs.refine_pick`)."""
    from refmatrix import verbs as _verbs
    try:
        return _verbs.refine_pick(cand_id, rows)
    except _verbs.VerbError as e:
        raise click.ClickException(str(e)) from e


def _refine_verb(**kw) -> dict:
    """One `rmx_refine` call (task 3.7 #fam-refine, C2)."""
    from refmatrix import verbs as _verbs
    try:
        return _verbs.refine(_root(), **kw)
    except _verbs.VerbError as e:
        raise click.ClickException(str(e)) from e


@refine_grp.command("list")
@click.option("--status", default="pending", show_default=True,
              type=click.Choice(["pending", "accepted", "rejected", "all"]))
@click.option("--scope", type=click.Choice(["global", "project"]), default=None,
              help="Only candidates targeting this scope.")
@click.option("--project", default=None, help="Only candidates for this project.")
@click.option("-n", "limit", type=int, default=20, show_default=True)
@click.option("--full", is_flag=True, help="Show the whole suggested body.")
@click.option("--json", "as_json", is_flag=True)
def refine_list(status, scope, project, limit, full, as_json):
    """List promotion candidates, oldest first."""
    res = _refine_verb(action="list", status=status, scope=scope, project_filter=project,
                       limit=limit)
    shown, total = res.get("candidates") or [], res.get("total", 0)
    if as_json:
        console.print_json(json.dumps(res))
        return
    if not total:
        console.print(f"[dim]no {status} candidates[/]")
        return
    from rich.table import Column
    # The id must never be truncated — it is the argument you paste into
    # `refine accept`. Let the suggested-body column absorb the squeeze.
    t = Table(
        Column("id", no_wrap=True), Column("when", no_wrap=True),
        Column("scope", no_wrap=True), Column("mtype", no_wrap=True),
        Column("suggested"),
    )
    for c in shown:
        sug = c.get("suggested") or {}
        body = (sug.get("content") or "").replace("\n", " ")
        if not full:
            body = body[:70] + ("…" if len(body) > 70 else "")
        t.add_row(
            c["id"], (c.get("ts") or "")[:16],
            c.get("project") or c.get("scope") or "?",
            sug.get("mtype") or "",
            f"{sug.get('name', '?')} — {body}",
        )
    console.print(t)
    if len(shown) < total:
        # Never let a -n cap read as "that is all there is".
        console.print(f"[dim]showing {len(shown)} of {total}; -n 0 for all[/]")


@refine_grp.command("show")
@click.argument("cand_id")
def refine_show(cand_id):
    """Show one candidate in full, including the body that would be written."""
    c = _refine_verb(action="show", cand_id=cand_id)["candidate"]
    sug = c.get("suggested") or {}
    console.print(f"[bold]{c['id']}[/]  [dim]{c.get('ts', '')}[/]  "
                  f"status=[magenta]{c.get('status')}[/]")
    console.print(f"  scope={c.get('scope')} project={c.get('project')} "
                  f"channel={c.get('channel')} origin={c.get('origin')}")
    console.print(f"  → memory [bold]{sug.get('name')}[/] "
                  f"mtype={sug.get('mtype')} tags={sug.get('tags') or []}")
    if c.get("memory_id"):
        console.print(f"  written as entity {c['memory_id']}")
    console.print()
    click.echo(sug.get("content") or "(no body)")


@refine_grp.command("accept")
@click.argument("cand_ids", nargs=-1, required=True)
def refine_accept(cand_ids):
    """Promote candidates into memories. Writes are daemon-routed."""
    rows = _refine_rows("all")
    ok = 0
    for raw in cand_ids:
        c = _refine_pick(raw, rows)
        hub_mod = _require_hub()
        resp = hub_mod.rpc("refine_accept", {"id": c["id"]})
        r = resp.get("result") or {}
        if r.get("ok"):
            ok += 1
            sug = c.get("suggested") or {}
            console.print(f"[green]accepted[/] {c['id']} → "
                          f"{sug.get('name')} (entity {r.get('memory_id')})")
        else:
            # Report per-candidate and keep going: a batch that dies on the
            # first already-accepted id would strand the rest.
            console.print(f"[red]failed[/] {c['id']}: "
                          f"{r.get('error', 'unknown error')}")
    console.print(f"[dim]{ok}/{len(cand_ids)} accepted[/]")


@refine_grp.command("reject")
@click.argument("cand_ids", nargs=-1, required=True)
def refine_reject(cand_ids):
    """Drop candidates without writing a memory."""
    rows = _refine_rows("all")
    ok = 0
    for raw in cand_ids:
        c = _refine_pick(raw, rows)
        hub_mod = _require_hub()
        resp = hub_mod.rpc("refine_reject", {"id": c["id"]})
        r = resp.get("result") or {}
        if r.get("ok"):
            ok += 1
            console.print(f"[yellow]rejected[/] {c['id']}")
        else:
            console.print(f"[red]failed[/] {c['id']}: "
                          f"{r.get('error', 'unknown error')}")
    console.print(f"[dim]{ok}/{len(cand_ids)} rejected[/]")


@bus.command("pub")
@click.argument("channel")
@click.argument("message")
@click.option("--type", "mtype", default="announce",
              type=click.Choice(["announce", "decision", "request", "reply", "note"]),
              help="Message type. announce/decision feed the refinement queue.")
@click.option("--from", "sender", default=None, help="Agent id (default: $RMX_AGENT or host).")
@click.option("--reply-to", default=None, help="Message id this replies to.")
@click.option("--about", default=None,
              help="Tag the message with the project it concerns (default: the <name> of a "
                   "proj:<name>: channel). A tag, never a store lookup.")
def bus_pub(channel, message, mtype, sender, reply_to, about):
    """Publish a message to a channel."""
    r = _bus_verb("bus_pub", channel, message, type=mtype, sender=sender,
                  reply_to=reply_to, about=about)
    console.print(f"[green]published[/] {r['message']['id']} → {channel}")


@bus.command("sub")
@click.argument("channels", nargs=-1, required=True)
@click.option("--history", "-H", type=int, default=0,
              help="Replay the last N messages before streaming (single exact channel).")
def bus_sub(channels, history):
    """Subscribe and stream messages (Ctrl-C to stop). Patterns: exact,
    `prefix:` or `prefix*`, or `*` for everything."""
    hub_mod = _require_hub()
    console.print(f"[dim]subscribed to {', '.join(channels)} — Ctrl-C to stop[/]")
    try:
        for m in hub_mod.subscribe_stream(list(channels), history=history):
            who = m.get("from", "?")
            proj = f" [{m['project']}]" if m.get("project") else ""
            console.print(f"[dim]{m['ts']}[/] [cyan]{m['channel']}[/] "
                          f"[bold]{who}[/]{proj} [magenta]{m['type']}[/]: {m['body']}")
    except KeyboardInterrupt:
        console.print("\n[dim]unsubscribed[/]")
    except (ConnectionError, OSError) as e:
        raise click.ClickException(f"bus connection lost: {e}")


@bus.command("channels")
@click.option("--glob", default=None, help="Filter channels by glob (proj:*, proj:cliquedb:*).")
def bus_channels(glob):
    """List channels with message counts."""
    chans = _bus_verb("bus_channels", glob=glob).get("channels", [])
    if not chans:
        console.print("[yellow]no channels yet[/]")
        return
    t = Table("channel", "messages")
    for c in chans:
        t.add_row(c["channel"], str(c["messages"]))
    console.print(t)


@bus.command("history")
@click.argument("channel")
@click.option("-n", type=int, default=20, show_default=True)
@click.option("--status", default="active", show_default=True,
              type=click.Choice(["active", "archived", "deleted", "all"]),
              help="Which lifecycle state to show.")
def bus_history(channel, n, status):
    """Show the last N messages on a channel."""
    for m in _bus_verb("bus_history", channel, n=n, status=status).get("messages", []):
        who = m.get("from", "?")
        console.print(f"[dim]{m['ts']}[/] [bold]{who}[/] [magenta]{m['type']}[/] "
                      f"[dim]#{m['id']}[/]: {m['body']}")


def _bus_verb(name: str, *args, **kw) -> dict:
    """Every `rmx bus` subcommand renders over its verb (sender resolution
    lives in verbs._bus_sender: explicit → $RMX_AGENT → project → host)."""
    from refmatrix import verbs as _verbs
    try:
        return getattr(_verbs, name)(_root(), *args, **kw)
    except _verbs.VerbError as e:
        raise click.ClickException(str(e))


@bus.command("read")
@click.argument("channels", nargs=-1)
@click.option("--from", "agent", default=None,
              help="Agent whose read-cursor to use (default: $RMX_AGENT or host).")
@click.option("--peek", is_flag=True, help="Show unread WITHOUT advancing the cursor.")
@click.option("-n", type=int, default=None, help="Cap messages returned (oldest-first).")
def bus_read(channels, agent, peek, n):
    """Show messages you haven't read yet across matching channels, advancing
    your cursor (unless --peek). Default pattern: * (all channels)."""
    msgs = _bus_verb("bus_read", channels=list(channels) or None, agent=agent,
                     peek=peek, n=n).get("messages", [])
    if not msgs:
        console.print("[dim]no unread messages[/]")
        return
    for m in msgs:
        who = m.get("from", "?")
        proj = f" [{m['project']}]" if m.get("project") else ""
        console.print(f"[dim]{m['ts']}[/] [cyan]{m['channel']}[/] [bold]{who}[/]{proj} "
                      f"[magenta]{m['type']}[/] [dim]#{m['id']}[/]: {m['body']}")
    tail = " (peek — cursor unchanged)" if peek else ""
    console.print(f"[dim]{len(msgs)} message(s){tail}[/]")


@bus.command("mark-read")
@click.argument("channel")
@click.option("--from", "agent", default=None, help="Agent whose cursor to set.")
@click.option("--upto-seq", type=int, default=None,
              help="Cursor position; default = channel max (mark everything read).")
def bus_mark_read(channel, agent, upto_seq):
    """Mark a channel read up to a point (default: everything)."""
    r = _bus_verb("bus_mark_read", channel, agent=agent, upto_seq=upto_seq)
    console.print(f"[green]marked read[/] {channel} → seq {r.get('last_seq')}")


@bus.command("delete")
@click.argument("msg_id")
def bus_delete(msg_id):
    """Soft-delete a message by id (hidden from history/read, recoverable until purge)."""
    r = _bus_verb("bus_delete", msg_id)
    if r.get("deleted"):
        console.print(f"[green]deleted[/] {msg_id}")
    else:
        console.print(f"[yellow]not found or already deleted[/] {msg_id}")


@bus.command("archive")
@click.option("--id", "msg_id", default=None, help="Archive a single message by id.")
@click.option("--channel", default=None, help="Archive a whole channel.")
@click.option("--before", default=None,
              help="With --channel: only messages with ts < this ISO stamp.")
def bus_archive(msg_id, channel, before):
    """Move messages to the archive (still readable via `history --status archived`)."""
    r = _bus_verb("bus_archive", id=msg_id, channel=channel, before_ts=before)
    if not r.get("ok"):
        raise click.ClickException(r.get("error", "archive error"))
    console.print(f"[green]archived[/] {r.get('archived', 0)} message(s)")


@bus.command("unarchive")
@click.argument("msg_id")
def bus_unarchive(msg_id):
    """Restore an archived message to active."""
    r = _bus_verb("bus_unarchive", msg_id)
    console.print(f"[green]restored[/] {msg_id}" if r.get("restored")
                  else f"[yellow]not archived[/] {msg_id}")


@bus.command("purge")
@click.option("--status", default="deleted", show_default=True,
              type=click.Choice(["deleted", "archived", "all"]),
              help="Which rows to hard-remove.")
@click.option("--channel", default=None)
@click.option("--before", default=None, help="Only rows with ts < this ISO stamp.")
@click.option("-y", "--yes", is_flag=True, help="Skip confirmation.")
def bus_purge(status, channel, before, yes):
    """Hard-remove messages — the only destructive path. Default reaps soft-deleted."""
    if not yes:
        scope = f"status={status}"
        if channel:
            scope += f" channel={channel}"
        if before:
            scope += f" before={before}"
        click.confirm(f"purge {scope}?", abort=True)
    r = _bus_verb("bus_purge", status=status, channel=channel, before_ts=before)
    console.print(f"[green]purged[/] {r.get('purged', 0)} row(s)")


@bus.command("stats")
@click.option("--from", "agent", default=None,
              help="Include unread counts for this agent (default: $RMX_AGENT or host).")
def bus_stats(agent):
    """Per-status totals + per-channel breakdown (+ unread counts)."""
    r = _bus_verb("bus_stats", agent=agent)
    totals = r.get("totals", {})
    console.print("[bold]totals[/] " +
                  (", ".join(f"{k}={v}" for k, v in totals.items()) or "empty"))
    unread = r.get("unread", {})
    t = Table("channel", "active", "archived", "deleted", "unread")
    for c in r.get("channels", []):
        t.add_row(c["channel"], str(c["messages"]), str(c.get("archived", 0)),
                  str(c.get("deleted", 0)), str(unread.get(c["channel"], 0)))
    console.print(t)


@main.command("mcp")
def mcp_cmd():
    """Run the refmatrix MCP server over stdio. Configure in Claude Code as an
    MCP server with command `rmx mcp` — Claude then calls where/context/
    memory_recall/query/bus/queues/focus as native tools."""
    from refmatrix.mcp import serve_stdio
    serve_stdio()


@main.group()
def schedule():
    """Per-project scheduled maintenance, run by the hub (sync/embed/vacuum/
    checkpoint/ingest on an interval). Config: ~/.refmatrix/schedule.json."""


@schedule.command("add")
@click.argument("op", type=click.Choice(["sync", "embed", "vacuum", "checkpoint", "ingest", "curator-scan"]))
@click.option("--every", "every", required=True,
              help="Interval, e.g. 30m / 2h / 1d.")
def schedule_add(op, every):
    """Schedule OP for the current project every <interval>."""
    from refmatrix import scheduler as sch
    secs = _parse_duration(every)
    if not secs:
        raise click.ClickException(f"bad interval: {every}")
    sch.add_job(_root(), op, int(secs))
    console.print(f"[green]scheduled[/] {op} every {every} for {_root().parent.name}")


@schedule.command("list")
def schedule_list():
    """Show all scheduled jobs across projects."""
    from refmatrix import scheduler as sch
    data = sch.load_schedule()
    if not data:
        console.print("[yellow]no scheduled jobs[/]")
        return
    t = Table("project", "op", "every (s)")
    for root, ops in data.items():
        for op, interval in ops.items():
            t.add_row(Path(root).parent.name, op, str(interval))
    console.print(t)


@schedule.command("remove")
@click.argument("op")
def schedule_remove(op):
    """Remove a scheduled OP for the current project."""
    from refmatrix import scheduler as sch
    if sch.remove_job(_root(), op):
        console.print(f"[green]removed[/] {op}")
    else:
        console.print(f"[yellow]no such job:[/] {op}")


@main.group()
def hub():
    """User-level control plane: supervises every per-project daemon
    (watchdog/restart), aggregates status + usage, owns the global memory
    store, and serves the web UI. One hub per machine."""


@hub.command("start")
@click.option("--port", type=int, default=None, help="HTTP port (default 7777).")
@click.option("--host", default="127.0.0.1", show_default=True)
@click.option("--no-detach", is_flag=True,
              help="Run in the foreground (for launchd / debugging).")
@click.option("--no-http", is_flag=True,
              help="Supervise headless; don't serve the web UI.")
def hub_start(port, host, no_detach, no_http):
    """Start the hub (idempotent)."""
    from refmatrix import hub as hub_mod
    from refmatrix import launchctl as _lc
    # FIRST: every child this hub spawns (the UI's `-m refmatrix.cli daemon
    # launchctl install`, the scheduler, the detached fork) inherits the
    # binary the hub runs (ch-bsd plan-4 r6 #b-1; task 4.6 R6-1).
    _lc.export_service_binary(log=lambda m: click.echo(m, err=True))
    port = port or hub_mod.DEFAULT_PORT
    if no_detach:
        hub_mod.Hub(port=port).run(host=host, serve_http=not no_http)
        return
    if hub_mod.is_running():
        console.print(f"[yellow]hub already running[/] pid={hub_mod.hub_pid()}")
        return
    # A foreign process on the port (orphaned uvicorn from a hub whose control
    # socket died) blocks startup — uvicorn can't bind, the hub self-stops, and
    # the user sees a confusing "started then gone". Catch it before spawning.
    orphan = hub_mod._pid_on_port(port)
    if orphan:
        console.print(f"[red]port {port} is held by pid {orphan}[/] but no live "
                      f"hub answers — run `rmx hub stop` to reap it, then retry")
        return
    pid = hub_mod.spawn_hub(port=port, host=host)
    if hub_mod.is_running():
        console.print(f"[green]hub started[/] pid={pid} http://{host}:{port}")
    else:
        console.print(f"[red]hub failed to start[/] (see {hub_mod.hub_log_path()})")


@hub.command("stop")
def hub_stop():
    """Stop the hub."""
    from refmatrix import hub as hub_mod
    if hub_mod.stop_hub():
        console.print("[green]hub stopped[/]")
    else:
        console.print("[yellow]hub did not stop cleanly[/]")


def _hub_resolve_root(target: "str | None") -> Path:
    """Resolve a pause/resume TARGET to a store root. Accepts a project name
    (matched against discovered stores), a path, or nothing (cwd project)."""
    from refmatrix import discovery
    if not target:
        return _root()
    p = Path(target).expanduser()
    if (p / ".refmatrix").is_dir():
        return (p / ".refmatrix").resolve()
    if p.is_dir() and p.name == ".refmatrix":
        return p.resolve()
    for root in discovery.discover_roots():
        if discovery.store_name(root) == target:
            return root
    raise click.ClickException(
        f"no store found for {target!r} (project name or path)")


@hub.command("pause")
@click.argument("target", required=False)
@click.option("--minutes", "-m", type=float, default=30.0, show_default=True,
              help="Auto-resume after this long. Guards against a forgotten "
                   "pause leaving a store unsupervised.")
@click.option("--forever", is_flag=True,
              help="No auto-resume; supervision stays off until "
                   "`rmx hub resume`.")
def hub_pause(target: "str | None", minutes: float, forever: bool):
    """Maintenance pause: the hub watchdog observes TARGET's daemon but will
    not restart it, so bootout / direct-store merges / repairs don't race a
    respawn. TARGET is a project name or path; default is the cwd project."""
    import time as _time
    from refmatrix import hub as hub_mod
    root = _hub_resolve_root(target)
    args: dict = {"root": str(root)}
    if not forever:
        args["seconds"] = minutes * 60.0
    resp = hub_mod.rpc("pause", args)
    if not resp.get("ok"):
        raise click.ClickException(resp.get("error", "hub error"))
    until = resp["result"].get("until")
    when = "until `rmx hub resume`" if until is None else \
        _time.strftime("until %H:%M:%S", _time.localtime(until))
    console.print(f"[green]watchdog paused[/] {root} {when}")


@hub.command("resume")
@click.argument("target", required=False)
def hub_resume(target: "str | None"):
    """Lift a maintenance pause set by `rmx hub pause`."""
    from refmatrix import hub as hub_mod
    root = _hub_resolve_root(target)
    resp = hub_mod.rpc("resume", {"root": str(root)})
    if not resp.get("ok"):
        raise click.ClickException(resp.get("error", "hub error"))
    was = resp["result"].get("resumed")
    console.print(f"[green]watchdog resumed[/] {root}"
                  if was else f"[yellow]no pause was active[/] {root}")


@hub.group("launchctl")
def hub_launchctl():
    """Supervise the hub itself via macOS launchd (com.refmatrix.hub).
    RunAtLoad + KeepAlive: auto-start at login, restart on crash."""


@hub_launchctl.command("install")
@click.option("--port", type=int, default=7777, show_default=True)
@click.option("--host", default="127.0.0.1", show_default=True)
@click.option("--force", is_flag=True)
@click.option("--allow-dev", is_flag=True,
              help="Install against a dev-tree binary anyway (deliberate, "
                   "and said out loud).")
@click.option("--check", "do_check", is_flag=True,
              help="Report whether the installed plist equals its render, "
                   "and change nothing.")
def hub_launchctl_install(port, host, force, allow_dev, do_check):
    """Install + load the hub LaunchAgent."""
    from refmatrix import launchctl
    # THE resolver (`$RMX_BIN`, else the binary this invocation ran — never
    # `which rmx`), the same one every plist command uses (bug-028; r5 #s-1).
    rmx = _plist_rmx()
    if do_check:
        ok, why = launchctl.check_hub(rmx=rmx, port=port, host=host)
        if ok:
            console.print("[green]hub plist in sync[/]")
            return
        if launchctl.reason_kind(why) == "identity":
            console.print(f"[red]binary not verified[/] — {why}")
            raise SystemExit(1)
        raise click.ClickException(why)
    try:
        p = launchctl.install_hub(port=port, host=host, force=force,
                                  rmx=rmx, allow_dev=allow_dev)
    except Exception as e:
        raise click.ClickException(str(e))
    console.print(f"[green]hub supervised[/] {launchctl.HUB_LABEL}\n[dim]{p}[/]")


@hub_launchctl.command("uninstall")
def hub_launchctl_uninstall():
    """Unload + remove the hub LaunchAgent."""
    from refmatrix import launchctl
    if launchctl.uninstall_hub():
        console.print("[green]hub LaunchAgent removed[/]")
    else:
        console.print("[yellow]no hub LaunchAgent to remove[/]")


@hub_launchctl.command("status")
def hub_launchctl_status():
    """Show hub LaunchAgent status."""
    from refmatrix import launchctl
    st = launchctl.hub_status()
    dot = "[green]●[/]" if st["loaded"] else "[red]●[/]"
    console.print(f"{dot} {st['label']}  installed={st['installed']} "
                  f"loaded={st['loaded']}")
    console.print(f"[dim]{st['plist_path']}[/]")
    # A check nobody runs is a check that does not exist: the daemon plists
    # are compared on every relaunch-fleet and the hub's was compared by
    # nothing at all (bug-028). Drift is LOUD here, never a silent pass.
    # An identity objection is NOT drift (r5 #m-1): the binary cannot be
    # verified, so the plist was not compared at all.
    if st["installed"]:
        try:
            rmx = launchctl._rmx_path()
        except FileNotFoundError as e:
            console.print(f"[yellow]plist not checked[/] — {e}")
            return
        ok, why = launchctl.check_hub(rmx=rmx)
        if ok:
            console.print("[green]plist in sync with its render[/]")
        elif launchctl.reason_kind(why) == "identity":
            console.print(f"[yellow]binary not verified[/] — {why}")
        else:
            console.print(f"[yellow]plist drift[/] — {why}")


@hub.command("status")
def hub_status():
    """Show hub + supervised-store health."""
    from refmatrix import hub as hub_mod
    st = hub_mod.status()
    if not st["running"]:
        console.print("[yellow]hub not running[/]")
        console.print(f"[dim]start with `rmx hub start` ({st['sock']})[/]")
        return
    console.print(f"[green]hub running[/] pid={st.get('pid')} "
                  f"port={st.get('port')} registry={st.get('registry_size')}")
    if st.get("identity_error"):
        # the hub's own fallback identity is a guess, not a verification
        console.print(
            f"code: {st.get('code_path')}  [yellow][UNVERIFIED][/] — hub could "
            f"not compute its identity: {st['identity_error']}")
    elif st.get("code_path"):
        _print_code_identity(st["code_path"], bool(st.get("dev_tree")), st)
    resp = hub_mod.rpc("health")
    if resp.get("ok"):
        health = resp["result"]["health"]
        if not health:
            console.print("[dim]no health samples yet[/]")
        for root, h in health.items():
            last = h["history"][-1] if h["history"] else {}
            dot = "[green]●[/]" if last.get("up") else "[red]●[/]"
            paused = " [yellow]PAUSED[/]" if h.get("paused") else ""
            ident = hub_mod._daemon_identity(Path(root)) if last.get("up") else {}
            # three states, never "unknown looks clean" (bsd-plan1 #s-3)
            if not last.get("up"):
                idflag = ""
            elif ident.get("unknown"):
                ver = f" v{ident['version']}" if ident.get("version") else ""
                err = f" ({ident['error']})" if ident.get("error") else ""
                idflag = f"  [yellow][UNVERIFIED{ver}][/]{err}"
            elif ident.get("dev_tree"):
                idflag = "  [bold red][DEV TREE][/]"
            else:
                idflag = ""
            # Each daemon's VERSION next to the hub's: a half-relaunched fleet
            # used to render eight clean rows (ch-bsd plan-4 r1 #b-6).
            dver = ident.get("version")
            vflag = ""
            if last.get("up") and dver:
                vflag = f"  [dim]v{dver}[/]"
                if st.get("version") and dver != st.get("version"):
                    vflag = f"  [bold yellow]v{dver} STALE (hub v{st.get('version')})[/]"
            console.print(f"  {dot} {root}  policy={h['policy']} "
                          f"restarts={h['restart_count']}{paused}{vflag}{idflag}",
                          soft_wrap=True)


@hub.command("relaunch-fleet")
@click.option("--rmx", "rmx_bin", default=None,
              help="The rmx to relaunch with (default: the one running this command).")
def hub_relaunch_fleet(rmx_bin):
    """Relaunch EVERY launchd-supervised store's daemon on the installed
    code (`rmx daemon restart --relaunch` per root, each verified: new pid,
    installed version, deploy code path). The deploy step that was missing
    (ch-bsd plan-4 r1 #b-6): a plain relaunch restarts one store and the
    hub's version handshake does not restart the rest.

    The binary is asked ONCE, before any store is touched: an unverified
    (dev or unreadable) binary read as per-store "drift", was handed to
    `reinstall` (which refused it, relaying an `--allow-dev` this command does
    not have) and then restarted every daemon on it (r5 #m-1). Session-
    indexer plists are re-rendered on drift too, supervised daemon or not —
    nothing else ever did (r5 #s-3; task 4.6, 2026-10-19).

    Store paths print unwrapped (`soft_wrap=True`): rich split a long path
    mid-word in a narrow tty (bug-294, 2026-11-23)."""
    import subprocess
    from refmatrix import discovery, launchctl as lc
    from refmatrix import session_launchctl as slc
    rmx = rmx_bin or _plist_rmx()
    objection = lc._identity_objection(rmx)
    if objection is not None:
        console.print(f"[red]binary not verified[/] — {objection}")
        console.print("fix: rerun with `--rmx <the deployed rmx>` (e.g. `--rmx ~/bin/rmx`); "
                      "no store was touched")
        raise SystemExit(1)
    failed = 0
    for root in discovery.discover_roots():
        root = Path(root)
        if slc.is_installed(root):
            ok, why = slc.check(root, rmx=rmx)
            if not ok:
                try:
                    slc.reinstall(root, rmx=rmx)
                    console.print(f"[yellow]reinstalled[/] {root} session-indexer plist ({why})", soft_wrap=True)
                except Exception as e:  # noqa: BLE001 — named per store, then counted
                    failed += 1
                    console.print(f"[red]FAILED[/] {root}  session-indexer plist reinstall: {e}", soft_wrap=True)
        if not lc.is_loaded(root):
            console.print(f"[dim]skip[/] {root} (not supervised)", soft_wrap=True)
            continue
        # A plist rendered before a setting existed keeps the old behaviour
        # across every relaunch (r2 #b-1: two stores without RMX_SUPERVISED
        # looped on exit 1). Re-install on drift, verified loaded, THEN
        # restart the process on it.
        ok, why = lc.check(root, rmx=rmx)
        if not ok:
            try:
                lc.reinstall(root, rmx=rmx)
                console.print(f"[yellow]reinstalled[/] {root} plist ({why})", soft_wrap=True)
            except Exception as e:  # noqa: BLE001 — named per store, then counted
                failed += 1
                console.print(f"[red]FAILED[/] {root}  plist reinstall: {e}", soft_wrap=True)
                continue
        env = {**os.environ, "REFMATRIX_ROOT": str(root)}
        r = subprocess.run([rmx, "daemon", "restart", "--relaunch"], env=env,
                           capture_output=True, text=True)
        tail = (r.stdout or r.stderr or "").strip().splitlines()
        line = tail[-1] if tail else "(no output)"
        if r.returncode == 0:
            console.print(f"[green]relaunched[/] {root}  {line}", soft_wrap=True)
        else:
            failed += 1
            console.print(f"[red]FAILED[/] {root}  {line}", soft_wrap=True)
    if failed:
        raise click.ClickException(f"{failed} store(s) failed to relaunch")


@hub.command("queues")
@click.option("--json", "as_json", is_flag=True, help="Raw rows (what rmx_queues returns).")
def hub_queues(as_json):
    """Change-queue visibility: pending sync/stale work per project + the
    refinement-queue depth (the CLI twin of the rmx_queues tool)."""
    from refmatrix import verbs as _verbs
    try:
        res = _verbs.queues(_root())
    except _verbs.VerbError as e:
        raise click.ClickException(str(e))   # _hub_rpc names a busy/wedged hub
    rows = res.get("queues", [])
    if as_json:
        import json as _json
        click.echo(_json.dumps(res, indent=2, default=str))
        return
    if not rows:
        console.print("[dim]no projects reported[/]")
        return
    t = Table("project", "daemon", "stale", "flags")
    for q in rows:
        flags = [k for k in ("serving_legacy_catalog", "dev_tree") if q.get(k)]
        if q.get("identity") == "unknown":
            flags.append("UNVERIFIED")
        if q.get("memory_read_ok") is False:
            flags.append("memory-read-failed")
        if q.get("private_workers"):
            flags.append(render_worker_split(q["private_workers"]))
        if q.get("derive_stale"):
            flags.append(f"derive-stale@{q['derive_stale']}")
        if q.get("derive_unstamped"):
            flags.append("derive-unstamped")
        if q.get("derive_version_drift"):
            flags.append(f"derive-drift@{q['derive_version_drift']}")
        if q.get("derive_error"):
            # ch-bsd r1 #s-1: `_store_health` catches a failing
            # `derive_status` into `derive_error` and DROPS the `derive` key,
            # so a store whose derive detector is broken produced a row
            # indistinguishable from a clean one. bug-072 put the field on the
            # row; until this line it reached `--json` and no human surface.
            # Not hot — a probe timeout must not page anyone — but said.
            flags.append("derive-UNKNOWN")
        t.add_row(str(q.get("project")),
                  "up" if q.get("daemon_up") else ("busy" if q.get("daemon_busy") else "down"),
                  str(q.get("stale_files") if q.get("stale_files") is not None else "?"),
                  ", ".join(flags))
    console.print(t)
    if res.get("refinement_pending"):
        console.print(f"[dim]refinement pending: {res['refinement_pending']}[/]")


@main.command("version")
@click.option("-v", "--verbose", is_flag=True,
              help="Also print which tree this interpreter imports "
                   "(code path, venv tree, editable target) and flag a "
                   "dev-tree mismatch.")
@click.option("--json", "as_json", is_flag=True,
              help="The identity as one JSON line (what `launchctl.binary_identity` "
                   "asks a binary before rendering a plist against it).")
def version_cmd(verbose: bool, as_json: bool):
    """Print the installed version; with -v, the runtime identity.

    `rmx --version` is click's eager option and says only the number. The
    number lied on 2026-09-14: the deploy venv imported the dev tree. `-v`
    shows the import path and shouts `[DEV TREE]` when the venv belongs to
    one tree and the code comes from another."""
    from refmatrix import upgrade as _up
    ident = _up.runtime_identity()
    if as_json:
        import json as _json
        click.echo(_json.dumps({k: (str(v) if isinstance(v, Path) else v)
                                for k, v in ident.items()}))
        return
    console.print(f"refmatrix {ident['version']}")
    if not verbose:
        return
    _print_code_identity(ident["import_path"], ident["dev_tree"], ident)
    if ident.get("dev_tree"):
        console.print(f"dev reason: {ident.get('dev_reason')}")
    console.print(f"venv tree: {ident['venv_tree'] or '(none — system interpreter)'}")
    console.print(f"deploy root: {ident.get('deploy_root') or '(none — RMX_DEPLOY_ROOT unset and no ~/refmatrix)'}")
    console.print(f"editable target: {ident['editable_target'] or '(none)'}")


def _plist_rmx() -> str:
    """`launchctl._rmx_path()` for a CLI command: the binary every plist
    command renders, checks or restarts with (r5 #s-1). Its refusal is a
    ClickException naming `RMX_BIN`, never a traceback."""
    from refmatrix import launchctl as _lc
    try:
        return _lc._rmx_path()
    except FileNotFoundError as e:
        raise click.ClickException(str(e))


def _print_code_identity(code_path, dev_tree: bool, ident: "dict | None" = None) -> None:
    """One line every status surface shares: what tree the code came from.

    The `[DEV TREE]` explanation is `upgrade.dev_tree_message` — the ONE
    wording of the dev-tree rule — given whatever identity the surface has
    (`rmx version -v`: the full one; `daemon status` / `hub status`: the
    ping's code path + `dev_reason`). It said "this venv belongs to another
    tree" for every case, rule (a)'s words for a venv whose editable install
    is correct (ch-bsd plan-4 r6 #m-2; task 4.6 R6-4)."""
    if not dev_tree:
        console.print(f"code: {code_path}")
        return
    from refmatrix import upgrade as _up
    ident = {"import_path": code_path, **(ident or {})}
    ident["import_path"] = ident.get("import_path") or code_path
    console.print(f"code: {code_path}  [bold red][DEV TREE][/]", highlight=False)
    console.print(f"  {_up.dev_tree_message(ident)}", markup=False, highlight=False)


@main.group()
def daemon():
    """Per-store background process that holds the catalog open and
    serializes writes — bypasses DuckDB's single-writer lock contention
    when many hooks fire concurrently."""


@daemon.command("start")
@click.option(
    "--watch/--no-watch", default=True,
    help="Spawn a watchdog thread that debounces fs events and syncs "
         "changed files automatically. Default on when watchdog is installed.",
)
@click.option(
    "--watch-root", "watch_roots",
    type=click.Path(path_type=Path), default=(), multiple=True,
    help="Directory to watch. Repeat for multiple paths (e.g. project "
         "tree plus the auto-memory dir). Defaults to the parent of the "
         "active `.refmatrix/` (the project root) when omitted.",
)
@click.option(
    "--debounce-ms", type=int, default=500,
    help="Quiet period before flushing a batch of fs events (ms).",
)
@click.option(
    "--semantic/--no-semantic", default=True, show_default=True,
    help="Extract Python imports + docstring keywords. ON by default: without it code entities carry NO searchable terms, and measured across the live fleet 44-83% of code entities had none because no daemon ran with the old opt-in flag. The 0.7.5 bulk-gate made it cheap -- measured warm no-op delta 0.0-0.6s, single-file watcher sync +0.8s.",
)
@click.option(
    "--no-detach", is_flag=True,
    help="Run the daemon in the foreground (do not fork). Use this when "
         "launching under a supervisor like launchd / systemd that owns "
         "the process lifecycle. Required by `rmx daemon launchctl install`.",
)
@click.option(
    "--standalone", is_flag=True,
    help="Always fork a standalone daemon, even if a launchd LaunchAgent "
         "supervises this store. By default a supervised store defers to "
         "launchd (kickstart) so it doesn't spawn an unsupervised orphan.",
)
def daemon_start(watch: bool, watch_roots: tuple[Path, ...], debounce_ms: int,
                 semantic: bool, no_detach: bool, standalone: bool):
    """Start the rmx daemon for the active store. Idempotent: re-running
    while a daemon is already up is a fast no-op (returns its pid).

    Supervision-aware: if a launchd LaunchAgent is loaded for this store,
    a detached start defers to launchd (`launchctl kickstart`) instead of
    forking a standalone daemon, so it never spawns an unsupervised orphan
    that races the supervisor during a crash window. Pass --standalone to
    force a standalone fork anyway, or --no-detach for the foreground
    entrypoint launchd itself invokes."""
    import sys as _sys
    from refmatrix import daemon as daemon_mod
    from refmatrix import launchctl as _lc
    # FIRST: the daemon's children inherit the binary it runs (r6 #b-1).
    _lc.export_service_binary(log=lambda m: click.echo(m, err=True))
    root = _root()
    if not root.is_dir():
        raise click.ClickException(
            f"no refmatrix at {root}. Run `rmx init` first."
        )
    resolved_watch_roots: list[Path] = []
    if watch:
        if watch_roots:
            resolved_watch_roots = [Path(r).resolve() for r in watch_roots]
        else:
            resolved_watch_roots = [root.parent.resolve()]
    if no_detach:
        # Foreground mode for launchd / systemd. Blocks until SIGTERM.
        try:
            daemon_mod.serve_foreground(
                root,
                partition=_resolve_partition(),
                watch_root=resolved_watch_roots or None,
                watch_debounce_ms=debounce_ms,
                watch_semantic=semantic,
            )
        except RuntimeError as e:
            raise click.ClickException(str(e))
        return

    # Detached start. If launchd actively supervises this store, hand the
    # lifecycle to it rather than forking an orphan it doesn't own. macOS
    # only; --standalone forces the fork regardless.
    if not standalone and _sys.platform == "darwin":
        from refmatrix import launchctl as lc
        try:
            loaded = lc.is_loaded(root)
            installed = lc.is_installed(root)
        except Exception:  # noqa: BLE001 — supervision probe is best-effort
            loaded = installed = False
        if loaded:
            # A supervised daemon's watch config lives in the plist; flag
            # start-time watch options that would be silently ignored.
            if watch_roots or semantic or debounce_ms != 500 or not watch:
                console.print(
                    "[yellow]note:[/] store is launchd-supervised; "
                    "--watch/--watch-root/--debounce-ms/--semantic here are "
                    "ignored (the plist governs). Use `rmx daemon launchctl "
                    "install --force ...` to change supervised watch config."
                )
            try:
                label = lc.kickstart(root)
            except Exception as e:  # noqa: BLE001 — fall back to a fork
                console.print(
                    f"[yellow]kickstart failed ({e}); starting standalone[/]"
                )
            else:
                pid = daemon_mod.read_pid(root)
                pid_part = f" pid={pid}" if pid else ""
                console.print(
                    f"[green]daemon supervised[/] (launchd kickstart "
                    f"label={label}){pid_part} root={root}"
                )
                return
        elif installed:
            # Plist present but not loaded → half-configured supervision.
            # Fork standalone this run, but surface the gap.
            console.print(
                "[yellow]note:[/] a LaunchAgent plist exists for this store "
                "but isn't loaded; forking standalone. Run `rmx daemon "
                "launchctl install --force` to supervise it."
            )

    pid = daemon_mod.spawn_daemon(
        root,
        partition=_resolve_partition(),
        watch_root=resolved_watch_roots or None,
        watch_debounce_ms=debounce_ms,
        watch_semantic=semantic,
    )
    if resolved_watch_roots:
        roots_repr = (
            str(resolved_watch_roots[0])
            if len(resolved_watch_roots) == 1
            else "[" + ", ".join(str(r) for r in resolved_watch_roots) + "]"
        )
        extra = f" watching={roots_repr} (debounce={debounce_ms}ms)"
    else:
        extra = ""
    console.print(f"[green]daemon running[/] pid={pid} root={root}{extra}")


@daemon.command("stop")
def daemon_stop():
    """Stop the daemon for the active store, if any. Idempotent."""
    from refmatrix import daemon as daemon_mod
    root = _root()
    if daemon_mod.stop_daemon(root):
        console.print("[green]daemon stopped[/]")
    else:
        raise click.ClickException("daemon did not stop within timeout")


@daemon.command("restart")
@click.option(
    "--watch/--no-watch", "watch", default=True,
    help="Watch the filesystem and auto-sync on change (standalone "
         "respawn only; ignored when launchd-supervised).",
)
@click.option(
    "--watch-root", "watch_roots",
    type=click.Path(path_type=Path), default=(), multiple=True,
    help="Directory to watch on the standalone respawn. Repeat for "
         "multiple. Defaults to the parent of the active `.refmatrix/`.",
)
@click.option(
    "--debounce-ms", type=int, default=500,
    help="Quiet period before flushing a batch of fs events (ms).",
)
@click.option(
    "--semantic/--no-semantic", default=True, show_default=True,
    help="Extract Python imports + docstring keywords. ON by default: without it code entities carry NO searchable terms, and measured across the live fleet 44-83% of code entities had none because no daemon ran with the old opt-in flag. The 0.7.5 bulk-gate made it cheap -- measured warm no-op delta 0.0-0.6s, single-file watcher sync +0.8s.",
)
@click.option(
    "--standalone", is_flag=True,
    help="Force a standalone stop+respawn even if a launchd LaunchAgent "
         "supervises this store (by default a supervised store is "
         "force-restarted via `launchctl kickstart -k`).",
)
@click.option(
    "--relaunch", is_flag=True,
    help="Verify the restart actually swapped the process: poll the new "
         "daemon until it reports a DIFFERENT pid AND the installed version, "
         "SIGKILLing a lingering predecessor and re-kickstarting once if it "
         "clings to the socket. `kickstart -k` only SCHEDULES a spawn -- a "
         "daemon busy in a lock-holding op keeps serving OLD code (and old "
         "op registry) meanwhile, so a plain restart after a deploy can leave "
         "`unknown op` errors. Use this after an upgrade to guarantee the new "
         "code is live before you depend on it.",
)
def daemon_restart(watch: bool, watch_roots: tuple[Path, ...],
                   debounce_ms: int, semantic: bool, standalone: bool,
                   relaunch: bool):
    """Restart the daemon for the active store.

    Supervision-aware: if a launchd LaunchAgent is loaded for this store,
    the running instance is force-restarted in place via
    `launchctl kickstart -k` (launchd keeps owning the lifecycle). Otherwise
    the standalone daemon is stopped and a fresh one is forked. Pass
    --standalone to force the stop+respawn path even under launchd."""
    import sys as _sys
    from refmatrix import daemon as daemon_mod
    root = _root()
    if not root.is_dir():
        raise click.ClickException(
            f"no refmatrix at {root}. Run `rmx init` first."
        )

    import time as _time
    from refmatrix import __version__ as _installed_version
    _old = daemon_mod.served_identity(root, timeout=1.0)
    _old_pid = _old[0] if _old else None

    def _verify_relaunch(kick) -> None:
        """Block until the daemon reports a NEW pid on the installed version.

        `kick` re-issues the restart (used once to clear a clinging
        predecessor). Raises ClickException if it cannot converge -- a loud
        failure is the point: the caller ran --relaunch precisely because a
        silent stale daemon is the hazard."""
        deadline = 40.0
        killed_once = False
        waited = 0.0
        while waited < deadline:
            cur = daemon_mod.served_identity(root, timeout=1.5)
            if cur is not None:
                pid, ver = cur
                new_pid = _old_pid is None or pid != _old_pid
                if new_pid and ver == _installed_version:
                    # ff + relaunch IS the documented deploy path and never
                    # enters `rmx upgrade`, so the code-path check lives
                    # here: the new daemon must import the same tree this
                    # CLI does (bsd-plan1 #b-2).
                    from refmatrix import upgrade as _up
                    mine_ident = _up.runtime_identity()
                    mine = str(mine_ident["import_path"])
                    # Three checks, because in the incident state the CLI and
                    # the daemon share the venv (every plist runs ~/bin/rmx)
                    # and BOTH import the dev tree — the paths MATCH
                    # (bsd-plan1-r2 #b-1): (1) neither side may be a dev tree,
                    # (2) the daemon's code path must be readable, (3) it must
                    # equal this CLI's.
                    try:
                        r = daemon_mod.call(root, "ping", {}, timeout=2.0, retries=1)
                    except Exception as e:  # noqa: BLE001 — reported, not skipped
                        raise click.ClickException(
                            f"relaunched daemon pid={pid} answered version={ver} "
                            f"but its code path cannot be read ({e}); not verified")
                    res = ((r or {}).get("result") or {}) if (r or {}).get("ok") else {}
                    theirs = res.get("code_path")
                    if not theirs:
                        raise click.ClickException(
                            f"relaunched daemon pid={pid} answered version={ver} "
                            f"but reports no code path (pre-0.66.3 daemon?); "
                            f"not verified — `rmx daemon status`")
                    if res.get("identity_error"):
                        raise click.ClickException(
                            f"relaunched daemon pid={pid} answered version={ver} "
                            f"but could not compute its identity "
                            f"({res['identity_error']}); its code_path {theirs} is a "
                            f"fallback guess, not verified — `rmx version -v` inside "
                            f"the daemon's venv")
                    if mine_ident.get("dev_tree") or res.get("dev_tree"):
                        # The ONE wording of the dev-tree rule, per side
                        # (ch-bsd plan-4 r6 #m-2; task 4.6 R6-4).
                        why = []
                        if res.get("dev_tree"):
                            why.append("the daemon: " + _up.dev_tree_message(
                                {"import_path": theirs,
                                 "dev_reason": res.get("dev_reason")}))
                        if mine_ident.get("dev_tree"):
                            why.append("this CLI: " + _up.dev_tree_message(mine_ident))
                        raise click.ClickException(
                            f"[DEV TREE] relaunched daemon pid={pid} imports {theirs} "
                            f"(dev_tree={bool(res.get('dev_tree'))}); this CLI imports "
                            f"{mine} (dev_tree={bool(mine_ident.get('dev_tree'))}) — "
                            + "; ".join(why))
                    if str(theirs) != mine:
                        raise click.ClickException(
                            f"relaunched daemon pid={pid} imports {theirs} but "
                            f"this CLI imports {mine} — code path mismatch; "
                            f"the deploy venv and the daemon must run the "
                            f"same tree (`rmx version -v`)")
                    console.print(
                        f"[green]relaunch verified[/] pid "
                        f"{_old_pid or '-'}→{pid} version={ver} code={theirs}")
                    return
                # A predecessor still answering on the OLD pid past a short
                # grace is the kickstart-scheduled-but-not-swapped case: kill
                # it once and re-issue the restart so launchd rebinds clean.
                if (not new_pid and _old_pid and waited > 5.0
                        and not killed_once):
                    # A predecessor that still ANSWERS is working; SIGKILL is
                    # for a wedge (stale heartbeat) only — constitution XII;
                    # this `kill -9` had no gate (ch-bsd plan-4 r3 #b-1).
                    hb_age = daemon_mod.heartbeat_age(root)
                    if hb_age <= daemon_mod.HEARTBEAT_STALE_S:
                        raise click.ClickException(
                            f"predecessor pid={_old_pid} still serving v{ver} with a fresh "
                            f"heartbeat ({hb_age:.0f}s): it is working, not wedged, so it is "
                            f"not SIGKILLed. The kick did not take (launchd ThrottleInterval, "
                            f"or a drain still running) — retry `rmx daemon restart "
                            f"--relaunch` in a minute, or `rmx daemon status`")
                    console.print(
                        f"[yellow]predecessor pid={_old_pid} still serving "
                        f"(v{ver}) with a stale heartbeat ({hb_age:.0f}s); killing and "
                        f"re-issuing restart[/]")
                    try:
                        os.kill(_old_pid, 9)
                    except (ProcessLookupError, PermissionError):
                        pass
                    killed_once = True
                    _time.sleep(1.0)
                    kick()
            _time.sleep(1.5)
            waited += 1.5
        got = daemon_mod.served_identity(root, timeout=1.5)
        raise click.ClickException(
            f"relaunch did not converge in {deadline:.0f}s: installed "
            f"{_installed_version}, daemon now {got} (old pid {_old_pid}). "
            f"The process did not swap — check `rmx daemon status` and the "
            f"launchd job.")

    # launchd-supervised store → force-restart in place, unless overridden.
    if not standalone and _sys.platform == "darwin":
        from refmatrix import launchctl as lc
        try:
            loaded = lc.is_loaded(root)
        except Exception as e:  # noqa: BLE001 — reported; never guessed unsupervised
            # Guessing "unsupervised" here stopped a supervised daemon (exit
            # 0, no KeepAlive respawn) and spawned one beside the label —
            # bug-013, the shape r5 #b-1 found in `upgrade` (task 4.6).
            raise click.ClickException(
                f"could not probe launchd for {root} ({type(e).__name__}: {e}); not "
                f"restarting a daemon that may be supervised. `rmx daemon restart "
                f"--standalone` restarts it outside launchd deliberately")
        if not loaded and lc.is_installed(root):
            # A plist on disk with no loaded label is the bug-013 state (a
            # forced reinstall whose bootstrap failed): the store IS
            # supervised, so bootstrap it — a standalone spawn here would
            # run an unsupervised daemon that launchd will later fight.
            # Through `reinstall` with THE resolver's binary: `install(root)`
            # re-rendered default flags (dropping --no-watch, --debounce-ms,
            # --watch-root, RMX_PARTITION) against `which rmx` (r5 #s-1).
            try:
                lc.reinstall(root, rmx=_plist_rmx())
            except (RuntimeError, FileNotFoundError) as e:
                raise click.ClickException(
                    f"plist installed but label not loaded, and bootstrap failed: {e}")
            console.print(f"[green]bootstrapped[/] {lc.label_for_root(root)} "
                          f"(plist was installed but not loaded) root={root}")
            if relaunch:
                _verify_relaunch(lambda: lc.kickstart(root, restart=True))
            return
        if loaded:
            if watch_roots or semantic or debounce_ms != 500 or not watch:
                console.print(
                    "[yellow]note:[/] store is launchd-supervised; "
                    "--watch/--watch-root/--debounce-ms/--semantic here are "
                    "ignored (the plist governs). Use `rmx daemon launchctl "
                    "install --force ...` to change supervised watch config."
                )
            # launchd is a supervisor too (ch-bsd plan-4 r3 #b-1): ONE helper
            # owns the sequence (watchdog pause, graceful stop with the grace,
            # kick without -k when it stopped, resume) — `rmx upgrade` uses it
            # too (r5 #b-1). A kick that fails is an error, never a fallback
            # to the standalone stop+spawn: that stops the already stopped
            # supervised daemon and forks an unsupervised one beside the
            # loaded label — bug-013 (task 4.6 B1.3, 2026-10-19).
            # --relaunch verifies INSIDE the watchdog pause (r6 #s-1): the
            # verify and its clinging-predecessor kick are the relaunch window.
            kw: dict = {}
            if relaunch:
                kw["after_kick"] = lambda: _verify_relaunch(
                    lambda: lc.kickstart(root, restart=True))
            try:
                label, stopped = lc.supervised_restart(root, log=console.print, **kw)
            except click.ClickException:
                raise                      # the verify's own, already worded
            except Exception as e:  # noqa: BLE001 — reported, exit != 0
                raise click.ClickException(
                    f"launchd restart of {root} failed ({type(e).__name__}: {e}); "
                    f"nothing was spawned beside the label. Check `launchctl print "
                    f"{lc._domain()}/{lc.label_for_root(root)}`, or pass --standalone "
                    f"to restart it outside launchd deliberately")
            pid = daemon_mod.read_pid(root)
            pid_part = f" pid={pid}" if pid else ""
            console.print(
                f"[green]daemon restarted[/] (launchd kickstart"
                f"{'' if stopped else ' -k'} label={label}){pid_part} root={root}")
            return

    # Standalone path: stop the current daemon with the grace every
    # supervisor uses, and REFUSE to spawn beside one that is still alive —
    # the old 5 s stop withheld its SIGKILL on a fresh heartbeat (right),
    # ignored the False and forked a second daemon onto the same store
    # (ch-bsd plan-4 r3 #b-1).
    _grace = daemon_mod.stop_grace_s()
    _rep: dict = {}
    if not daemon_mod.stop_daemon(root, timeout=_grace, report=_rep):
        raise click.ClickException(
            f"predecessor pid={_rep.get('pid') or daemon_mod.read_pid(root)} still alive "
            f"after the {_grace:g}s grace ({_rep.get('kill') or _rep.get('signal') or 'no signal delivered'}); "
            f"not spawning a second daemon beside it — `rmx daemon status`")
    resolved_watch_roots: list[Path] = []
    if watch:
        if watch_roots:
            resolved_watch_roots = [Path(r).resolve() for r in watch_roots]
        else:
            resolved_watch_roots = [root.parent.resolve()]
    pid = daemon_mod.spawn_daemon(
        root,
        partition=_resolve_partition(),
        watch_root=resolved_watch_roots or None,
        watch_debounce_ms=debounce_ms,
        watch_semantic=semantic,
    )
    if resolved_watch_roots:
        roots_repr = (
            str(resolved_watch_roots[0])
            if len(resolved_watch_roots) == 1
            else "[" + ", ".join(str(r) for r in resolved_watch_roots) + "]"
        )
        extra = f" watching={roots_repr} (debounce={debounce_ms}ms)"
    else:
        extra = ""
    console.print(f"[green]daemon restarted[/] pid={pid} root={root}{extra}")
    if relaunch:
        def _respawn():
            # The kick stops with the same grace and the same refusal as the
            # standalone stop above: it used `stop_daemon(root)` (the old 5 s),
            # discarded the False and spawned a second daemon beside a live
            # predecessor (ch-bsd plan-4 r4 #s-3; task 4.5 R2, 2026-10-19).
            _kgrace = daemon_mod.stop_grace_s()
            _krep: dict = {}
            if not daemon_mod.stop_daemon(root, timeout=_kgrace, report=_krep):
                raise click.ClickException(
                    f"predecessor pid={_krep.get('pid') or daemon_mod.read_pid(root)} "
                    f"still alive after the {_kgrace:g}s grace "
                    f"({_krep.get('kill') or _krep.get('signal') or 'no signal delivered'}); "
                    f"the relaunch kick is not spawning a second daemon beside it — "
                    f"`rmx daemon status`")
            daemon_mod.spawn_daemon(
                root, partition=_resolve_partition(),
                watch_root=resolved_watch_roots or None,
                watch_debounce_ms=debounce_ms, watch_semantic=semantic)
        _verify_relaunch(_respawn)
def render_worker_split(kinds: "dict | None") -> str:
    """One line when a daemon holds a PRIVATE model worker, and nothing when
    the whole fleet is sharing (bug-024).

    The split is otherwise invisible: every surface says `daemon_up` while N
    torch processes oversubscribe one CPU and the shared reranker takes 16-25 s
    for a pool it scores in 0.7 s alone.
    """
    if not kinds:
        return ""
    # "in-process" is a split too, and the heaviest one: the daemon is
    # carrying the model itself (ch-bsd plan-12 #s-4).
    if not any(v in ("private", "in-process") for v in kinds.values()):
        return ""
    parts = " ".join(f"{role}={kind}" for role, kind in sorted(kinds.items()))
    return f"workers: {parts}"


def render_derive_coverage(status: "dict | None", *,
                           partition: "str | None" = None,
                           skipped: "tuple | list" = ()) -> str:
    """One line naming the expected passes that have NO stamp, and nothing
    when every expected pass has one (task 15.4).

    Separate from `render_derive_warning` on purpose: a missing pass is not an
    alert. It is not `behind_code`, it does not set `stale`, and it never
    reaches the hub's hot gate — on the release that ships stamping for
    `sessions`, `embed` and `pagerank`, EVERY store in the fleet is missing
    four of five, and a gate that fired on that would alert all eight rows once
    and then be switched off (ch-bsd plan-12 #b-3). Reported, not hot.

    `skipped` is the set of passes THIS RUN deliberately did not run
    (`--no-embed`, `--no-sessions`, `--no-semantic`). They are labelled rather
    than listed as missing: a report that cannot tell "the operator said no"
    from "nobody has ever run this" trains the reader to skip the line, which
    is the failure mode the whole task is about.
    """
    if not status:
        return ""
    missing = [p for p in (status.get("missing_passes") or [])
               if p not in set(skipped)]
    skipped_present = [p for p in (status.get("expected_passes") or [])
                       if p in set(skipped)]
    if not missing and not skipped_present:
        return ""
    label = f"derive coverage[{partition}]" if partition else "derive coverage"
    bits = []
    if missing:
        bits.append(f"never stamped: {', '.join(missing)}")
    if skipped_present:
        bits.append(f"skipped this run: {', '.join(skipped_present)}")
    return f"{label}: " + "; ".join(bits)


def render_derive_warning(status: "dict | None", *,
                          partition: "str | None" = None) -> str:
    """One line when a store's graph was derived by code that is not running,
    and NOTHING when it was (bug-039).

    A green surface stays quiet on purpose. The incident this closes hid in a
    status screen where every line already read fine — adding a cheerful
    `derive: current` line to that screen would bury the one case worth seeing
    among seven that are not.
    """
    if not status:
        return ""
    label = f"derive[{partition}]" if partition else "derive"
    running = status.get("running_version") or "?"
    reason = status.get("reason") or ""
    # ATTRIBUTED (task 15.3). The old line led with the version comparison,
    # which moves on every bump — 34 in ten days — named no pass, and did not
    # say whether the deriving CODE had changed. It read as noise, which is how
    # bug-039's condition hid in a screen where every line already looked fine.
    # Three axes now, in descending order of what a reader should do about it.
    passes = status.get("passes") or []
    behind = sorted(r["pass_name"] for r in passes if r.get("behind_code"))
    if behind:
        return (f"{label}: {', '.join(behind)} derived by code that has since "
                f"CHANGED — re-derive with `rmx reingest --force`"
                + (f"\n  {reason}" if reason else ""))
    if status.get("never_stamped"):
        return (f"{label}: never stamped — whether the graph matches the "
                f"running code is UNKNOWN; `rmx reingest --force` to know"
                + (f"\n  {reason}" if reason else ""))
    if status.get("code_unknown"):
        unknown = sorted(r["pass_name"] for r in passes if r.get("code_unknown"))
        return (f"{label}: {', '.join(unknown)} stamped under an older identity "
                f"scheme — code drift UNKNOWN; `rmx derive status` for detail")
    if status.get("stale"):
        oldest = status.get("oldest_version") or "?"
        # "Version drift only, code unchanged" is a CLAIM, and it needs the
        # per-pass evidence to make it. A status dict with no `passes` is
        # pre-15.1 shaped (or came from a daemon that is), so the only axis
        # available is the version — and the honest line there is the old one.
        # Saying "no re-derive needed" without having compared any code would
        # be the reassuring half of a verdict we did not reach.
        comparable = [r for r in passes if not r.get("code_unknown")]
        if comparable and len(comparable) == len(passes):
            return (f"{label}: derived at {oldest}, running {running} — "
                    f"version drift only, deriving code unchanged "
                    f"(no re-derive needed)")
        return (f"{label}: {oldest} (running {running}) — stale; "
                f"re-derive with `rmx reingest --force`"
                + (f"\n  {reason}" if reason else ""))
    return ""




def render_memory_compile_warning(status: "dict | None", *,
                                  partition: "str | None" = None) -> str:
    """One line PER compile scope whose compiled subjects were derived by an
    older consolidate.py, or exist with NO stamp for that scope; NOTHING when
    every scope is current (task 26.6 R-C, 2026-11-09).

    Separate from `render_derive_warning` on purpose: the compile is excluded
    from the partition verdict (`store._DERIVE_VERDICT_EXCLUDED`), and its
    remedy is `rmx memory compile --apply`, not `rmx reingest --force`. The
    live junk labels were compiled on 2026-07-31, before any stamp existed, and
    no surface said so — hence the unstamped case prints too.

    Per scope (26.6 r1 remedy #rm-stamp-per-scope, ch-bsd r1 #s-1,
    2026-11-10): one shared line let a pattern apply silence a stale memory
    scope. Each stale scope prints its own line naming its own remedy."""
    mc = (status or {}).get("memory_compile") or {}
    scopes = mc.get("scopes")
    if not isinstance(scopes, dict):
        # A daemon from before per-scope stamps answers the memory scope only.
        scopes = {"memory": mc} if mc else {}
    where = f" (partition {partition})" if partition else ""
    lines = []
    for scope in sorted(scopes, key=lambda sc: (sc != "memory", sc)):
        st = scopes[scope] or {}
        if not st.get("needs_compile"):
            continue
        if st.get("unknown"):
            # bug-197 (2026-11-10): a `compiled_scope` this rmx has no pass for
            # — a rollback from a release that writes a new scope, or a
            # hand-edited row. It cannot be judged, so it is said, by name;
            # there is no `--scope <name>` remedy to print for it here.
            lines.append(
                f"memory-compile: scope {scope}: unknown to this rmx{where}; "
                f"{st.get('compiled_subjects', 0)} compiled subject(s) carry it — "
                f"run the rmx that wrote them, or recompile")
            continue
        fix = ("rmx memory compile --apply" if scope == "memory"
               else f"rmx memory compile --apply --scope {scope}")
        if st.get("behind_code"):
            why = "consolidate.py changed since the last compile"
        else:
            why = (f"{st.get('compiled_subjects', 0)} compiled subject(s) and no "
                   f"compile stamp")
        lines.append(f"memory-compile: behind code — {fix}{where}; scope {scope}: {why}")
    return "\n".join(lines)


@daemon.command("status")
def daemon_status():
    """Report whether the daemon is running for the active store, plus its
    launchd supervision state (one view over both the process and
    supervision layers)."""
    import sys as _sys
    from refmatrix import daemon as daemon_mod
    root = _root()
    pending = daemon_mod.read_repair_marker(root)
    if pending:
        # Written by a read surface that hit index drift (plan-4 4.1); boot
        # repairs it, or `rmx repair-index --entities` does it in-band.
        console.print(
            f"[yellow]repair pending: {pending.get('table')}[/] "
            f"(queued by {pending.get('op', '?')}; a daemon restart runs it, "
            f"or `rmx repair-index --entities`)")
    pid = daemon_mod.read_pid(root)
    healthy = daemon_mod.ping(root) if pid else False
    if pid and healthy:
        console.print(f"[green]running[/] pid={pid} root={root}")
        # What the DAEMON imported (its ping), not what this CLI imported —
        # separate processes, separate venvs, and on 2026-09-14 separate trees.
        try:
            resp = daemon_mod.call(root, "ping", {}, timeout=2.0, retries=1)
            r = (resp or {}).get("result") or {}
            if r.get("identity_error"):
                # fallback guess from the daemon, not a verification
                console.print(
                    f"code: {r.get('code_path')}  [yellow][UNVERIFIED][/] — "
                    f"daemon could not compute its identity: {r['identity_error']}")
            elif r.get("code_path"):
                _print_code_identity(r["code_path"], bool(r.get("dev_tree")), r)
            else:
                console.print("code: [yellow]unknown[/] (ping carries no code path; "
                              "pre-0.66.3 daemon?)  [yellow][UNVERIFIED][/]")
            for err in r.get("sync_errors") or []:
                console.print(f"[red]{rich_escape(render_sync_error(err))}[/]",
                              soft_wrap=True)
        except Exception as e:  # noqa: BLE001 — diagnostic line, must not raise
            console.print(f"code: [dim]unknown ({e})[/]  [yellow][UNVERIFIED][/]")
        # Is the GRAPH as current as the code? `stale_files` cannot answer that
        # (bug-039), and a store whose derive predates the running version is
        # the failure that hid behind ten days of green surfaces.
        try:
            resp = daemon_mod.call(root, "derive_status", {"all": True},
                                   timeout=5.0, retries=1)
            if not (resp or {}).get("ok"):
                # The op ANSWERED with an error. Before bug-197's fix this
                # fell through to an empty result and printed nothing at all —
                # a status screen silent about the one thing it was asked
                # (found by the bug-197 RED author, 2026-11-10).
                err = (resp or {}).get("error") or "derive_status returned no result"
                console.print(
                    f"derive: [red]error[/] — {rich_escape(str(err))}  "
                    f"[yellow][UNVERIFIED][/]", soft_wrap=True)
                resp = None
            result = (resp or {}).get("result") or {}
            parts = result.get("partitions")
            if parts:
                # Per partition: the memory partition is the product, and it
                # carries its own `gmd` stamp (ch-bsd plan-12 #m-3).
                for name in sorted(parts):
                    warn = render_derive_warning(parts[name], partition=name)
                    if warn:
                        # ESCAPED: rich parses `[memory-p]` as markup and ate
                        # the partition name outright — the same renderer class
                        # that deleted every wikilink from `--gmd` output
                        # (bsd-plan7-10 r3). Caught here by a test, not live.
                        console.print(f"[yellow]{rich_escape(warn)}[/]")
                    # Task 26.6 R-C: the compile's own line, never folded
                    # into the partition's derive verdict above.
                    mwarn = render_memory_compile_warning(parts[name], partition=name)
                    if mwarn:
                        console.print(f"[yellow]{rich_escape(mwarn)}[/]", soft_wrap=True)
            else:
                warn = render_derive_warning(result)
                if warn:
                    console.print(f"[yellow]{rich_escape(warn)}[/]")
                mwarn = render_memory_compile_warning(result)
                if mwarn:
                    console.print(f"[yellow]{rich_escape(mwarn)}[/]", soft_wrap=True)
        except Exception as e:  # noqa: BLE001 — diagnostic line, must not raise
            # Unknown is NOT clean on this screen (bsd-plan1 #s-3): the
            # condition that makes a store stale — an ingest under new code —
            # is the condition that makes this probe time out (plan-12 #s-2).
            console.print(
                f"derive: [dim]unknown ({e})[/]  [yellow][UNVERIFIED][/]")
    elif pid:
        # A live rmx process is BUSY, not stale — socket or no socket: booting
        # (pid written, socket not bound yet), rebuilding an index, or holding
        # the store lock for a write. Saying "stale" invites a kill, which is
        # the wrong move (bsd-plan5-r2 #b-1-r2: the boot window was "stale").
        from refmatrix import discovery as _disc
        if _disc.pid_is_rmx(pid):
            phase = ("starting — socket not bound yet"
                     if not daemon_mod.socket_path(root).exists()
                     else "startup or a long write")
            console.print(
                f"[yellow]busy[/] pid={pid} root={root} "
                f"(alive, not answering yet — {phase})")
        else:
            console.print(f"[yellow]stale pid[/] {pid} (process gone or reused)")
    else:
        console.print("[dim]not running[/]")

    # The hook-writes spool (task-hook-writes-queue D4, 2026-11-24): read from the store
    # directory with the same `hook_writes.counts` `_store_health` reports, so the line
    # shows whether the daemon is up, busy or down -- a spool that is not draining matters
    # most when it is not. Printed only when something waits or was set aside.
    try:
        from refmatrix import hook_writes as _hw
        hwc = _hw.counts(root)
        if hwc["pending"] or hwc["bad"]:
            console.print(
                f"[yellow]hook_writes:[/] {hwc['pending']} pending, {hwc['bad']} bad "
                f"(unreadable, moved to {rich_escape(str(_hw.bad_dir(root)))})",
                soft_wrap=True)
    except Exception as e:  # noqa: BLE001 — diagnostic line, must not raise
        console.print(f"hook_writes: [dim]unknown ({rich_escape(str(e))})[/]  "
                      f"[yellow][UNVERIFIED][/]")

    # Supervision layer — best-effort; never let it break process status.
    if _sys.platform != "darwin":
        console.print("supervised: [dim]n/a (macOS only)[/]")
        return
    try:
        from refmatrix import launchctl as lc
        st = lc.status(root)
    except Exception as e:  # noqa: BLE001 — diagnostic line, must not raise
        console.print(f"supervised: [dim]unknown ({e})[/]")
        return
    if not st["installed"]:
        console.print("supervised: [dim]no[/]")
    elif st["loaded"]:
        console.print(f"supervised: [green]yes[/] (loaded, label={st['label']})")
    else:
        console.print(
            f"supervised: [yellow]installed, not loaded[/] (label={st['label']})"
        )


@daemon.group("launchctl")
def daemon_launchctl():
    """Generate + manage a macOS launchd LaunchAgent for the active store.

    Installs a per-store plist in `~/Library/LaunchAgents/` that runs
    `rmx daemon start --no-detach` at login and restarts on crash.
    User-domain only — no sudo required.
    """


@daemon_launchctl.command("install")
@click.option("--watch/--no-watch", default=True,
              help="Embed --no-watch in the plist's ProgramArguments. "
                   "Default on.")
@click.option("--watch-root", "watch_roots",
              type=click.Path(path_type=Path), default=(), multiple=True,
              help="Directory the supervised daemon should watch. "
                   "Repeat for multiple. Defaults to the parent of the "
                   "active `.refmatrix/`.")
@click.option("--debounce-ms", type=int, default=500,
              help="Watcher debounce window passed to `daemon start`.")
@click.option("--semantic", is_flag=True,
              help="Pass --semantic to `daemon start` for Python "
                   "semantic extraction on watcher syncs.")
@click.option("--force", is_flag=True,
              help="Rewrite the plist and reload even if already "
                   "installed and loaded.")
@click.option("--check", "check_only", is_flag=True,
              help="Compare the installed plist with its render (exit 1 on "
                   "drift); write nothing. Run with the deployed rmx.")
@click.option("--allow-dev", is_flag=True,
              help="Install against a dev-tree binary anyway (deliberate, "
                   "and said out loud).")
def daemon_launchctl_install(watch: bool, watch_roots: tuple[Path, ...],
                             debounce_ms: int, semantic: bool, force: bool,
                             check_only: bool, allow_dev: bool):
    """Install + bootstrap the LaunchAgent plist for the active store.

    `--allow-dev` is the daemon twin of `rmx hub launchctl install
    --allow-dev` (bug-028): the dev-tree refusal has told operators to use
    the override since plan-4 r3, and until task 4.5 (r4 #m-5, 2026-10-19)
    no command exposed it."""
    from refmatrix import launchctl as lc
    root = _root()
    if not root.is_dir():
        raise click.ClickException(
            f"no refmatrix at {root}. Run `rmx init` first."
        )
    # THE resolver: the binary this invocation ran (or $RMX_BIN), never
    # `which rmx` — from a dev shell that refused the deployed binary the
    # operator typed (r5 #s-1, probe P1).
    rmx = _plist_rmx()
    if check_only:
        # The plist carries settings the daemon needs (RMX_SUPERVISED, the
        # rmx path, watch roots); nothing re-rendered it on deploy until
        # ch-bsd plan-4 r2 #b-1. Same shape as `install-hooks --check`.
        ok, why = lc.check(root, rmx=rmx)
        if ok:
            console.print(f"[green]plist in sync[/] {lc.plist_path(root)}")
            return
        if lc.reason_kind(why) == "identity":
            # Not drift: both drift fixes refuse this binary (r5 #m-1).
            console.print(f"[red]binary not verified[/] — {why}")
            raise SystemExit(1)
        console.print(f"[red]plist DRIFT[/] {why}")
        console.print("fix: `rmx daemon launchctl install --force` (or `rmx hub relaunch-fleet`)")
        raise SystemExit(1)
    roots_list = [Path(r).resolve() for r in watch_roots] or None
    try:
        p = lc.install(
            root, partition=_resolve_partition(),
            watch=watch, debounce_ms=debounce_ms,
            semantic=semantic, force=force,
            watch_roots=roots_list, rmx=rmx, allow_dev=allow_dev,
        )
    except (RuntimeError, FileNotFoundError) as e:
        raise click.ClickException(str(e))
    console.print(f"[green]installed[/] {p}")
    console.print(f"label: {lc.label_for_root(root)}")
    console.print(
        "logs:  "
        f"{root / 'daemon.stdout.log'} / {root / 'daemon.stderr.log'}"
    )


@daemon_launchctl.command("kickstart")
@click.option("-k", "--restart", is_flag=True,
              help="Force-restart the daemon if already running "
                   "(launchctl kickstart -k).")
def daemon_launchctl_kickstart(restart: bool):
    """Ensure the supervised daemon for the active store is running.

    Resolves the store's LaunchAgent label and `launchctl kickstart`s it —
    starts it if down, no-ops if already up, or restarts with -k. Intended
    for SessionStart hooks so a session always begins with a live,
    supervised daemon under the current label naming."""
    from refmatrix import launchctl as lc
    root = _root()
    try:
        label = lc.kickstart(root, restart=restart)
    except (RuntimeError, FileNotFoundError) as e:
        raise click.ClickException(str(e))
    console.print(f"[green]kickstarted[/] {label}")


@daemon_launchctl.command("uninstall")
def daemon_launchctl_uninstall():
    """Bootout the LaunchAgent and remove its plist file."""
    from refmatrix import launchctl as lc
    root = _root()
    try:
        removed = lc.uninstall(root)
    except RuntimeError as e:
        raise click.ClickException(str(e))
    if removed:
        console.print(f"[green]uninstalled[/] {lc.plist_path(root)}")
    else:
        console.print("[dim]no plist to remove[/]")


@daemon_launchctl.command("status")
def daemon_launchctl_status():
    """Show plist path, label, and whether it is installed + loaded."""
    from refmatrix import launchctl as lc
    root = _root()
    st = lc.status(root)
    console.print(f"label:     {st['label']}")
    console.print(f"plist:     {st['plist_path']}")
    console.print(
        "installed: "
        f"{'[green]yes[/]' if st['installed'] else '[dim]no[/]'}"
    )
    console.print(
        "loaded:    "
        f"{'[green]yes[/]' if st['loaded'] else '[dim]no[/]'}"
    )


@daemon_launchctl.command("print")
@click.option("--watch/--no-watch", default=True)
@click.option("--watch-root", "watch_roots",
              type=click.Path(path_type=Path), default=(), multiple=True)
@click.option("--debounce-ms", type=int, default=500)
@click.option("--semantic", is_flag=True)
def daemon_launchctl_print(watch: bool, watch_roots: tuple[Path, ...],
                           debounce_ms: int, semantic: bool):
    """Render the plist to stdout without installing. Useful for review
    or piping into a different LaunchAgents directory."""
    from refmatrix import launchctl as lc
    root = _root()
    roots_list = [Path(r).resolve() for r in watch_roots] or None
    try:
        data = lc.render_plist(
            root, partition=_resolve_partition(),
            watch=watch, debounce_ms=debounce_ms,
            semantic=semantic, watch_roots=roots_list,
        )
    except FileNotFoundError as e:
        raise click.ClickException(str(e))
    click.echo(data.decode())


@main.command("merge-verb-aliases")
def merge_verb_aliases():
    """Fold legacy snake_case linkage verbs into their kebab canonical.

    One-shot, idempotent maintenance: where the same relation accreted under
    two `linkage_types` ids (e.g. `related_to` from seeded defaults / code
    emitters vs `related-to` from GMD `rel:` edges), this re-points the
    relational forward index + per-partition bitmaps onto the canonical verb
    and drops the orphan type. Go-forward writes already canonicalize; this
    cleans up edges written before that landed.

    Routes through the daemon when one is running (no stop, no service
    interruption — safe on supervised stores); otherwise opens the writer
    directly. Either way refreshes the read snapshot so queries reflect the
    merge immediately.
    """
    import shutil
    from refmatrix import daemon as daemon_mod
    from refmatrix.store import _VERB_ALIASES

    root = _root()
    if daemon_mod.ping(root):
        # Daemon owns the writer — route the merge through it (no stop, no
        # service interruption; works on supervised stores). The op refreshes
        # the read snapshot itself.
        resp = daemon_mod.call(root, "merge_verb_aliases", {})
        if not resp.get("ok"):
            raise click.ClickException(
                f"daemon merge failed: {resp.get('error')}")
        results = resp["result"]["results"]
    else:
        # Daemon down: open the writer slot directly.
        s = _store_rw()
        results = []
        active = s.db_path
        try:
            for legacy, canon in _VERB_ALIASES.items():
                results.append(s.merge_verb_alias(legacy, canon))
            if any(r["merged"] for r in results):
                # merge_verb_alias emits no log events; snapshot the log from
                # the post-merge catalog so replay stays faithful.
                try:
                    s.dump_catalog_to_log()
                except Exception as e:
                    console.print(f"[yellow]warn:[/] post-merge log snapshot "
                                  f"failed: {e}")
            # Flush the WAL into the main file so the snapshot copy is
            # self-contained.
            s._connect().execute("CHECKPOINT")
        finally:
            s.close()
        # Snapshot-tier refresh (mirrors the daemon's _snapshot_catalog) so
        # lock-free readers see the merged graph immediately.
        snap = root / "catalog.read.duckdb"
        if active.exists():
            tmp = snap.with_name(snap.name + ".merge.tmp")
            shutil.copy2(active, tmp)
            os.replace(tmp, snap)

    table = Table(show_header=True)
    table.add_column("legacy")
    table.add_column("canonical")
    table.add_column("merged", justify="right")
    table.add_column("edges", justify="right")
    table.add_column("evidence", justify="right")
    table.add_column("fragments", justify="right")
    for r in results:
        table.add_row(
            r["legacy"], r["canon"], "yes" if r["merged"] else "no",
            str(r["edges"]), str(r["evidence"]), str(r["fragments"]),
        )
    console.print(table)
    any_merged = any(r["merged"] for r in results)
    console.print(
        "[green]merged[/] — read snapshot refreshed"
        if any_merged else "[dim]nothing to merge (already canonical)[/]"
    )


@main.command("audit-same-as")
@click.option("--json", "as_json", is_flag=True, help="Machine-readable output.")
def audit_same_as(as_json: bool):
    """Health check on `same_as` identifier variant-unification.

    Reports edge count, the variants-per-canonical distribution (should stay
    ~2/concept — space + dash forms), and the over-merge tripwire: edges whose
    two endpoints have DIFFERENT canonical_names, meaning `canonicalize_name`
    fused distinct symbols. A clean store has zero. Read-only (lock-free via
    the replica). Exits non-zero when the tripwire fires, so it can gate a
    periodic/CI run.
    """
    out = _replica_read(lambda st: st.same_as_audit())
    if as_json:
        console.print_json(data=out)
    else:
        console.print(f"[bold]same_as edges:[/] {out['edges']}")
        dist = ", ".join(f"{k}→{v}" for k, v in sorted(out["distribution"].items()))
        console.print(f"variants-per-canonical (size→#canonicals): {dist or '(none)'}")
        if out["divergent_count"]:
            console.print(
                f"[red]⚠ over-merge tripwire: {out['divergent_count']} edge(s) "
                f"fuse different canonical_names[/]"
            )
            t = Table("variant", "variant_canon", "canonical", "canonical_canon")
            for d in out["divergent"]:
                t.add_row(d["variant"], d["variant_canon"],
                          d["canonical"], d["canonical_canon"])
            console.print(t)
            if out["divergent_count"] > len(out["divergent"]):
                console.print(
                    f"[dim]… {out['divergent_count'] - len(out['divergent'])} "
                    f"more not shown[/]"
                )
        else:
            console.print("[green]✓ no over-merge — every same_as edge unifies "
                          "one identifier[/]")
    if out["divergent_count"]:
        raise SystemExit(1)


@main.command("fingerprint")
@click.option("--json", "as_json", is_flag=True, help="Machine-readable.")
@click.option("--corpus-encoding", default="project", show_default=True,
              help="How this store's corpus is encoded — an axis of comparability.")
def fingerprint_cmd(as_json: bool, corpus_encoding: str):
    """The conditions a measurement here would be taken under (READ-ONLY).

    A number without a fingerprint is not comparable to another number. On
    2026-09-20 a stale [UNVERIFIED] daemon moved a benchmark 0.433 -> 0.444 with
    no code change (bug-055), and a recorded 0.511 turned out to be a different
    question set. `key` is the comparability key: two runs may share a table
    only if their keys match.

    Exits 1 when the conditions are not trustworthy, so an eval can gate on it.
    """
    import json as _json

    from refmatrix import fingerprint as fp_mod

    out = fp_mod.gather(_root(), corpus_encoding=corpus_encoding)
    if as_json:
        click.echo(_json.dumps(out, indent=2))
    else:
        mark = "[green]trustworthy[/]" if out["trustworthy"] else "[red]NOT trustworthy[/]"
        console.print(f"[bold]fingerprint[/] {out['key']}  {mark}")
        console.print(f"  store:    {out['store_root']}")
        console.print(f"  cli:      {out['cli_version']}   "
                      f"daemon:   {out['daemon_version'] or '[red]UNVERIFIED[/]'}")
        console.print(f"  code:     {out['daemon_code'] or '[red]unknown[/]'}")
        console.print(f"  shape:    {out['partition_shape']}   "
                      f"vectors: {', '.join(out['vector_partitions']) or '[red]none[/]'}")
        console.print(f"  derive:   {'[yellow]stale[/]' if out['derive_stale'] else 'current'}"
                      f"   workers: {out['worker_topology']}"
                      f"   corpus: {out['corpus_encoding']}")
        for reason in out["reasons"]:
            console.print(f"  [red]![/] {reason}")
    if not out["trustworthy"]:
        raise SystemExit(1)


@main.group()
def partition():
    """Inspect and manage named partitions inside the active refmatrix."""


@partition.command("drop")
@click.argument("name")
@click.option("-y", "--yes", is_flag=True, help="Skip the confirmation.")
def partition_drop(name: str, yes: bool):
    """Drop an EMPTY partition registration (ADR-0003 remediation).

    Refuses a partition that holds rows (merge it instead), the active
    partition, and one with a Lance dataset still on disk.
    """
    from refmatrix import daemon as daemon_mod

    root = _root()
    if not yes:
        click.confirm(f"drop partition registration {name!r} in {root}?", abort=True)

    # Busy is not absent (bug-212 r5, ch-bsd r4 m-5, L95): only an ABSENT daemon may send
    # this to the in-process route; a daemon alive but not answering is refused.
    from refmatrix import verbs as _verbs
    try:
        _verbs.require_daemon(root)
        daemon_up = True
    except _verbs.VerbBusyError as exc:
        raise click.ClickException(
            f"{exc} -- `rmx partition drop` will not open the catalog in-process under it"
        ) from exc
    except _verbs.VerbAbsentError:
        daemon_up = False
    if daemon_up:
        resp = daemon_mod.call(root, "partition_drop", {"name": name},
                               timeout=30.0, retries=0)
        if not resp.get("ok"):
            raise click.ClickException(resp.get("error", "daemon error"))
        out = resp["result"]
    else:
        # Through `verbs.local_write`, the checked opener (bug-212 r4, ruling L82,
        # 2026-11-13): a hand-rolled `Store(root)` here (imported as `_Store`, the fifth
        # bypass red-212r2's census found) DELETEd from a catalog git tracks.
        # `partition=None` keeps the store's own default as the ACTIVE partition this
        # refuses to drop, exactly as the hand-rolled open had it.
        from refmatrix import verbs as _verbs

        def _drop(s) -> dict:
            con = s._connect()
            if name == s.partition_name:
                return {"dropped": False, "reason": "refused: that is the ACTIVE partition"}
            row = con.execute("SELECT id FROM partitions WHERE name = ?", [name]).fetchone()
            if row is None:
                return {"dropped": False, "reason": f"no partition named {name!r}"}
            n = con.execute("SELECT COUNT(*) AS n FROM entities "
                            "WHERE partition_id = ?", [row["id"]]).fetchone()["n"]
            if n:
                return {"dropped": False,
                        "reason": f"refused: holds {n} rows — merge it, do not drop it"}
            if (root / "vectors" / name).is_dir():
                return {"dropped": False,
                        "reason": f"refused: vectors/{name} exists on disk; remove "
                                  "the Lance dataset first or the drop creates an orphan"}
            con.execute("DELETE FROM partitions WHERE id = ?", [row["id"]])
            return {"dropped": True, "name": name}
        try:
            out = _verbs.local_write(root, _drop, partition=None)
        except _verbs.VerbError as exc:
            raise click.ClickException(str(exc)) from exc

    if out.get("dropped"):
        console.print(f"[green]dropped partition registration {name!r}[/]")
        return
    console.print(f"[yellow]{out.get('reason', 'not dropped')}[/]")
    raise SystemExit(1)


@partition.command("audit")
@click.option("--json", "as_json", is_flag=True, help="Machine-readable findings.")
@click.option("--fleet", is_flag=True,
              help="Audit every live store the hub knows about, not just this one.")
def partition_audit(as_json: bool, fleet: bool):
    """Check this store's partition layout against ADR-0003 (READ-ONLY).

    A 2026-09-20 survey found four layouts across nine stores, six zero-row
    orphan registrations, and ~143MB of vectors for partitions that no longer
    exist — none of it from a decision, all of it invisible because nothing
    reported SHAPE. This is that survey as a command.

    Exits 1 when any store is drifted, so it can gate.
    """
    import json as _json

    from refmatrix import daemon as daemon_mod
    from refmatrix import discovery
    from refmatrix.partitions import audit as _audit

    roots: list = []
    skipped: list = []
    if fleet:
        from refmatrix.search import _live_roots
        # `(roots, skipped)` — a store whose daemon is busy is SKIPPED, and a
        # fan-out that drops it silently is a filed finding (plan-3 r2 #b-2).
        # An audit that quietly examines six of eight stores and prints a clean
        # verdict is worse than no audit, so the skips are results too.
        live, skipped = _live_roots()
        roots = [Path(r) for r in live]
    if not roots and not skipped:
        roots = [_root()]

    results = []
    for entry in skipped:
        results.append({"root": entry.get("root"), "store": entry.get("project"),
                        "skipped": entry.get("reason", "unknown")})
    for root in roots:
        if daemon_mod.ping(root):
            # A daemon busy with an ingest holds `_store_lock` and this op waits
            # on it. One unreachable store must not kill the fan-out — it is an
            # error ROW, and the remaining stores are still audited.
            try:
                resp = daemon_mod.call(root, "partition_audit", {},
                                       timeout=30.0, retries=0)
            except Exception as exc:                   # noqa: BLE001
                results.append({"root": str(root),
                                "store": discovery.store_name(root),
                                "error": f"{type(exc).__name__}: {exc}"})
                continue
            if not resp.get("ok"):
                results.append({"root": str(root),
                                "store": discovery.store_name(root),
                                "error": resp.get("error", "daemon error")})
                continue
            results.append(resp["result"])
            continue
        # Daemon down: read the catalog directly. This is a READ, and the
        # daemon holding the writer is exactly when we must not.
        try:
            # The loop's root, NOT `_store()` — that resolves the ambient root
            # and made `--fleet` audit one store N times. Read-only: this
            # branch runs only when no daemon answers, and the audit must never
            # be the thing that takes a writer lock.
            from refmatrix.store import Store as _Store
            s = _Store(root, read_only=True)
            conn = s._connect()
            parts = [{"id": r["id"], "name": r["name"], "kind": r["kind"]}
                     for r in conn.execute(
                         "SELECT id, name, kind FROM partitions ORDER BY id").fetchall()]
            by_id = {p["id"]: p["name"] for p in parts}
            counts: dict = {p["name"]: {} for p in parts}
            for row in conn.execute(
                    "SELECT partition_id, kind, COUNT(*) AS n FROM entities "
                    "GROUP BY partition_id, kind").fetchall():
                name = by_id.get(row["partition_id"])
                counts.setdefault(name or f"<unregistered:{row['partition_id']}>",
                                  {})[row["kind"]] = row["n"]
            vec = root / "vectors"
            vector_dirs = sorted(d.name for d in vec.iterdir() if d.is_dir()) \
                if vec.is_dir() else []
            is_global = discovery.is_global_root(root)
            out = _audit(
                store_name=s.partition_name if is_global else discovery.store_name(root),
                partitions=parts, active=s.partition_name, row_counts=counts,
                vector_dirs=vector_dirs, is_global=is_global)
            out["root"] = str(root)
            results.append(out)
        except Exception as exc:                       # noqa: BLE001
            results.append({"root": str(root), "error": f"{type(exc).__name__}: {exc}"})

    if as_json:
        click.echo(_json.dumps(results if fleet else results[0], indent=2))
    else:
        for out in results:
            if out.get("skipped"):
                console.print(f"[yellow]… {out.get('store') or out['root']}: "
                              f"NOT audited — {out['skipped']}[/]")
                continue
            if out.get("error"):
                console.print(f"[red]✗ {out['root']}: {out['error']}[/]")
                continue
            mark = "[green]✓ canonical[/]" if out["shape"] == "canonical" else "[yellow]drift[/]"
            console.print(f"\n[bold]{out['store']}[/] {mark}  [dim]{out['root']}[/]")
            console.print(f"  expected: {', '.join(out['expected'])}")
            console.print(f"  found:    {', '.join(out['found']) or '(none)'}")
            for f in out["findings"]:
                colour = {"drift": "yellow", "warn": "red", "info": "dim"}[f["severity"]]
                console.print(f"  [{colour}]{f['severity']:5}[/] {f['kind']}: "
                              f"{f['name']} — {f['detail']}")
                console.print(f"        [dim]remedy: {f['remedy']}[/]")

    if any(o.get("error") or o.get("skipped") or o.get("shape") == "drift"
           for o in results):
        raise SystemExit(1)


@partition.command("list")
def partition_list():
    """List all partitions in the active refmatrix, marking the active one."""
    from refmatrix import daemon as daemon_mod
    root = _root()
    active = _resolve_partition()
    if daemon_mod.ping(root):
        resp = daemon_mod.call(root, "partition_list", {})
        if not resp.get("ok"):
            raise click.ClickException(resp.get("error", "daemon error"))
        rows = resp["result"]["rows"]
    else:
        s = _store()
        active = s.partition_name
        rows = [
            {
                "id": r["id"], "name": r["name"], "kind": r["kind"],
                "root_path": r["root_path"], "created_at": r["created_at"],
            }
            for r in s._connect().execute(
                "SELECT id, name, kind, root_path, created_at "
                "FROM partitions ORDER BY id"
            ).fetchall()
        ]
    table = Table(show_header=True)
    table.add_column("active")
    table.add_column("id", justify="right")
    table.add_column("name")
    table.add_column("kind")
    table.add_column("root_path")
    for r in rows:
        table.add_row(
            "*" if r["name"] == active else "",
            str(r["id"]), r["name"], r["kind"], r["root_path"] or "",
        )
    console.print(table)


@partition.command("add")
@click.argument("name")
@click.option("--kind", type=click.Choice(["repo", "canon", "agent-scratch"]),
              default="repo")
@click.option("--root-path", default=None, help="Optional source repo path.")
def partition_add(name: str, kind: str, root_path: str | None):
    """Register a partition explicitly. (Writes auto-create a partition by
    name too, so this is mostly for the 'canon' or 'agent-scratch' kinds.)"""
    from refmatrix import daemon as daemon_mod
    root = _root()
    if daemon_mod.ping(root):
        resp = daemon_mod.call(root, "partition_add", {
            "name": name, "kind": kind, "root_path": root_path,
        }, timeout=30.0)
        if not resp.get("ok"):
            raise click.ClickException(resp.get("error", "daemon error"))
    else:
        import time as _time
        s = _store()
        con = s._connect()
        con.execute(
            "INSERT OR IGNORE INTO partitions(name, kind, root_path, created_at) "
            "VALUES (?, ?, ?, ?)",
            (name, kind, root_path, _time.time()),
        )
        con.commit()
    console.print(f"[green]registered[/] partition={name} kind={kind}")


@partition.command("rename")
@click.argument("old")
@click.argument("new")
def partition_rename(old: str, new: str):
    """Rename partition OLD to NEW.

    Updates the catalog row and moves the partition's fragment + vector
    directories. Entity rows reference the partition by id, so their data is
    untouched. Restart any daemon bound to OLD afterwards."""
    from refmatrix import daemon as daemon_mod
    root = _root()
    if daemon_mod.ping(root):
        resp = daemon_mod.call(root, "partition_rename", {
            "old": old, "new": new,
        }, timeout=60.0)
        if not resp.get("ok"):
            raise click.ClickException(resp.get("error", "daemon error"))
    else:
        s = _store()
        try:
            s.rename_partition(old, new)
        except ValueError as e:
            raise click.ClickException(str(e))
        s.close()
    console.print(f"[green]renamed[/] partition {old} -> {new}")
    console.print(
        "[dim]restart the daemon if it was bound to the old name "
        "(`rmx daemon launchctl kickstart -k`).[/]"
    )


@partition.command("merge")
@click.argument("src")
@click.argument("dst")
@click.option("--dry-run", is_flag=True,
              help="Resolve the entity / saved-query / tracked-file "
                   "counts without mutating. Prints what would be "
                   "reparented + merged.")
@click.option("--yes", "-y", is_flag=True,
              help="Skip the confirmation prompt. Use after a --dry-run.")
def partition_merge(src: str, dst: str, dry_run: bool, yes: bool):
    """Merge SRC partition into DST. Drops SRC on success.

    Built for the `memory-<project>` → `<project>` consolidation: the
    memory partition split made cross-partition wikilinks fail to
    resolve and produced orphan rows. Collisions remap child rows to
    DST and prefer the longer memory_content body. Lance vectors +
    bitmap fragments move filesystem-side.

    Always run --dry-run first to see the impact. A real merge runs OFFLINE only: with
    the daemon up it is refused (bug-105 r4, d9ae: a live merge's rebind and SRC drop sit in
    separate writer-lock holds, so queued ops run bound to the dropped partition; the helix
    plan redesigns it). `rmx hub pause`, `rmx daemon stop`, merge, then `rmx hub resume`.
    """
    from refmatrix import daemon as daemon_mod
    root = _root()
    args = {"src": src, "dst": dst, "dry_run": True}

    if daemon_mod.ping(root):
        preview = daemon_mod.call(
            root, "partition_merge", args, timeout=300.0,
        )
        if not preview.get("ok"):
            raise click.ClickException(
                preview.get("error", "daemon error")
            )
        result = preview["result"]
    else:
        s = _store()
        try:
            result = s.merge_partition(src, dst, dry_run=True)
        except ValueError as e:
            raise click.ClickException(str(e))

    console.print(
        f"[bold]partition merge preview:[/] {src} -> {dst}"
    )
    console.print(f"  entities to reparent: {result['entities_reparented']}")
    console.print(f"  entities to merge:    {result['entities_merged']}")
    console.print(f"  saved queries:        {result['saved_queries']}")
    console.print(f"  tracked files:        {result['tracked_files']}")
    if dry_run:
        return
    # r5 #m5-1: `ping` cannot tell busy from absent; a busy daemon is still a live writer.
    from refmatrix import verbs as _verbs
    try:
        _verbs.require_daemon(root)
        live = "running"
    except _verbs.VerbBusyError:
        live = "busy (alive, not answering)"
    except _verbs.VerbAbsentError:
        live = None
    if live:
        raise click.ClickException(
            f"live partition merge is disabled (bug-105 #b4-1/#s4-1) and the daemon is {live}: "
            f"`rmx hub pause` (so the hub does not respawn it), `rmx daemon stop`, run "
            f"`rmx partition merge {src} {dst}` offline, then `rmx hub resume`; the live merge "
            "is redesigned in the helix plan")
    total = (
        result["entities_reparented"] + result["entities_merged"]
        + result["saved_queries"] + result["tracked_files"]
    )
    if total == 0:
        console.print(f"[yellow]nothing to merge[/]")
        return
    if not yes and not click.confirm(
        f"Merge {src} into {dst} and drop {src}?", default=False,
    ):
        console.print("[yellow]aborted[/]")
        return

    s = _store()
    try:
        result = s.merge_partition(src, dst, dry_run=False)
    except ValueError as e:
        raise click.ClickException(str(e))
    # Offline merge: merge_partition emits no log events; snapshot the log from the
    # post-merge catalog so replay stays faithful.
    try:
        s.dump_catalog_to_log()
    except Exception as e:
        console.print(f"[yellow]warn:[/] post-merge log snapshot failed: {e}")
    console.print(
        f"[green]merged[/] reparented={result['entities_reparented']} "
        f"merged={result['entities_merged']} "
        f"saved_queries={result['saved_queries']} "
        f"tracked_files={result['tracked_files']}"
    )
    # bug-105 r2 #s2-1: the merge re-homes fragment bits; its repair report reaches the operator.
    fr = result.get("fragments_repair")
    if fr:
        console.print(
            f"fragments repair: moved={fr['moved']} added_from_links={fr['added_from_links']} "
            f"dropped_dead={fr['dropped_dead']} "
            f"dropped_dead_concept={fr['dropped_dead_concept']} "
            f"links_skipped={fr['links_skipped']} "
            f"links_dead_concept={fr.get('links_dead_concept', 0)} "
            f"links_dead_entity={fr.get('links_dead_entity', 0)} "
            f"remapped={fr.get('remapped', 0)}")
        for d in fr.get("unread_dirs") or []:
            console.print(f"  [yellow]unread, left in place:[/] {d}")
        if fr.get("manifest"):
            console.print(f"  manifest: {fr['manifest']}")
    console.print(
        "[dim]offline merge done: start the daemon again (`rmx hub resume`, or "
        "`rmx daemon start`).[/]"
    )


# ---- canon (cross-codebase concept matching) -----------------------------


@main.group()
def canon():
    """Wire concepts across partitions through a canonical hub.

    Each partition stores its own `parser` (or whatever) concept independently.
    Use `rmx canon link parser` to wire your active partition's concept to a
    canonical concept in a separate partition (default: 'canon'). Other
    partitions doing the same become siblings — `rmx canon siblings parser`
    surfaces them, so you can see which repos talk about the same thing.
    """


@canon.command("link")
@click.argument("concept")
@click.option(
    "--canon-name", default=None,
    help="Name for the canon concept (default: same as <concept>).",
)
@click.option(
    "--canon-partition", default="canon",
    help="Partition where the canon concept lives (default: 'canon').",
)
def canon_link(concept: str, canon_name: str | None, canon_partition: str):
    """Wire the active partition's CONCEPT to a canonical concept.

    Auto-creates the canon concept if it doesn't exist yet. Re-running is
    idempotent — a second invocation re-asserts the same_as edge."""
    part = _resolve_partition()
    res = _canon_verb(action="link", concept=concept, canon_name=canon_name,
                      canon_partition=canon_partition, partition=part)
    console.print(
        f"[green]linked[/] {part}/{concept} "
        f"-> {canon_partition}/{canon_name or concept} (canon_id={res.get('canon_id')})"
    )


def _echo_skipped(skipped: list) -> str:
    """Say which stores could not be searched, on STDERR, and return the "(N
    stores skipped — see stderr)" suffix for the empty-result line.

    ONE renderer. Round 7 fixed `canon find` by PASTING `locate_cmd`'s six
    lines, which is the duplication trap that had just been removed from
    `_grep_run` in the same session — and ch-bsd plan-3 r7 #s-3 counted a third
    copy owed to the omnibox. A busy or unreadable store must never read as
    "no matches" / "no live project hosts X" (r3 #b-2, r6 #s-3)."""
    for sk in skipped:
        click.echo(f"# rmx: skipped {sk.get('project')} — {sk.get('reason')}",
                   err=True)
    if not skipped:
        return ""
    return (f" ({len(skipped)} store{'s' if len(skipped) != 1 else ''} "
            f"skipped — see stderr)")


@canon.command("find")
@click.argument("concept")
def canon_find(concept: str):
    """Find which projects host CONCEPT (cross-project canon view)."""
    res = _canon_verb(action="find", concept=concept)
    projs = res.get("projects") or []
    # A store that could not be searched is said so (ch-bsd plan-3 r6 #s-3): a busy
    # daemon must never read as "no live project hosts X".
    suffix = _echo_skipped(res.get("skipped") or [])
    if not projs:
        console.print(f"[yellow]no live project hosts[/] {concept}{suffix}")
        return
    t = Table("project", "kind", "neighbors")
    for p in projs:
        t.add_row(p["project"], p.get("kind") or "", str(p.get("neighbors", 0)))
    console.print(t)
    if len(projs) > 1:
        console.print(f"[dim]{concept} spans {len(projs)} projects — "
                      f"`rmx canon link {concept}` in each to unify[/]")


@canon.command("siblings")
@click.argument("concept")
def canon_siblings(concept: str):
    """List concepts in other partitions that share a canon hub with CONCEPT."""
    part = _resolve_partition()
    rows = _canon_verb(action="siblings", concept=concept, partition=part).get("rows") or []
    if not rows:
        console.print(
            f"[yellow]no siblings[/] for {part}/{concept} "
            f"(run `rmx canon link {concept}` here and in the other partition first)"
        )
        return
    table = Table(show_header=True, title=f"siblings of {part}/{concept}")
    table.add_column("partition")
    table.add_column("concept")
    table.add_column("via canon")
    for r in rows:
        table.add_row(r.get("partition_name", ""), r.get("name", ""),
                      f"{r.get('canon_partition')}/{r.get('canon_name')}")
    console.print(table)


# ---- entities & concepts --------------------------------------------------


# ---- add / list subgroups -------------------------------------------------
#
# Flat hyphenated verbs (`rmx add-concept`, `rmx list-entities`, …) were
# adoption-blocking: no `rmx add <TAB>` discovery, history-search noise, and
# the hyphen forces composing the full verb. Subgroups give discoverability
# without breaking existing callers — the old hyphenated names stay as
# hidden aliases.


def _alias(src_cmd: click.Command, name: str) -> click.Command:
    """Return a hidden copy of `src_cmd` to register under `name` on the
    main group so old call sites (`rmx add-concept …`) keep working without
    cluttering `rmx --help` with both forms."""
    import copy
    cmd = copy.copy(src_cmd)
    cmd.hidden = True
    cmd.name = name
    return cmd


@main.group()
def add():
    """Add concepts, entities, and linkage types."""


@main.group("list")
def list_grp():
    """List entities, linkages, saved queries."""


def _matrix_verb(**kw) -> dict:
    """One `rmx_matrix` call for a matrix-edit command (task 3.7 #fam-matrix-edit, C2),
    with the CLI's `-p` partition."""
    from refmatrix import verbs as _verbs
    try:
        return _verbs.matrix(_root(), partition=_resolve_partition(), **kw)
    except _verbs.VerbError as e:
        raise click.ClickException(str(e)) from e


@add.command("entity")
@click.option("--kind", required=True, type=click.Choice(["doc", "code", "concept"]))
@click.argument("name")
@click.option("--path", default=None, help="Optional filesystem path.")
@click.option("--tldr", default=None, help="Hyper-tldr summary blob.")
@click.option("--meta", default=None, help="JSON metadata.")
@click.option("--no-protect", is_flag=True,
              help="Don't pin this entity. By default manual adds are protected "
                   "from vacuum and prune-noise.")
def add_entity(kind, name, path, tldr, meta, no_protect):
    """Insert or update an entity. Manual adds are protected by default."""
    res = _matrix_verb(action="add_entity", kind=kind, name=name, path=path, tldr=tldr,
                       meta=meta, no_protect=no_protect)
    pinned = "" if no_protect else " (pinned)"
    console.print(f"[green]upserted[/] {kind}:{name} (id={res.get('id')}){pinned}")


main.add_command(_alias(add_entity, "add-entity"))


@add.command("concept")
@click.argument("name")
@click.option("--description", "-d", default=None)
@click.option("--no-protect", is_flag=True,
              help="Don't pin this concept. By default manual adds are protected.")
def add_concept(name, description, no_protect):
    """Add a concept (= entity of kind 'concept'). Pinned by default."""
    res = _matrix_verb(action="add_concept", name=name, description=description,
                       no_protect=no_protect)
    pinned = "" if no_protect else " (pinned)"
    console.print(f"[green]added concept[/] {name} (id={res.get('id')}){pinned}")


main.add_command(_alias(add_concept, "add-concept"))


# ---- protected / noise flag CRUD + forget ---------------------------------


def _selector_opts(f):
    f = click.option("--kind", type=click.Choice(["doc", "code", "concept"]),
                     default=None, help="Restrict to this entity kind.")(f)
    f = click.option("--namespace", default=None,
                     help="Match a `NS/...` namespace (e.g. query, keyword).")(f)
    f = click.option("--like", default=None,
                     help="SQL LIKE glob over the entity name, e.g. 'query/%'.")(f)
    return f


def _report_flag(action, r):
    n = r.get("count", 0)
    console.print(f"[green]{action}[/] {n} entit{'y' if n == 1 else 'ies'}")
    for name in r.get("names", [])[:20]:
        console.print(f"  {name}")
    extra = len(r.get("names", [])) - 20
    if extra > 0:
        console.print(f"  … +{extra} more")


def _curate(action: str, names, like, namespace, kind, **kw) -> dict:
    """One `rmx_curate` call for a curation command (task 3.7 #fam-curation, C2): the
    command parses the selector, CALLS the verb with the CLI's `-p` partition, renders
    the dict. No daemon → the verb's in-process write; busy / refused → the verb's words."""
    from refmatrix import verbs as _verbs
    try:
        return _verbs.curate(_root(), action=action, names=list(names) or None, like=like,
                             namespace=namespace, kind=kind, partition=_resolve_partition(),
                             **kw)
    except _verbs.VerbError as e:
        raise click.ClickException(str(e)) from e


@main.command("protect")
@click.argument("names", nargs=-1)
@_selector_opts
def protect_cmd(names, like, namespace, kind):
    """Pin entities (protected=1) so prune-noise / vacuum never reap them.

        rmx protect MyConcept                 # by name
        rmx protect --namespace query         # every learned query/* concept
        rmx protect --like 'src/%' --kind code
    """
    _report_flag("protected", _curate("protect", names, like, namespace, kind))


@main.command("unprotect")
@click.argument("names", nargs=-1)
@_selector_opts
def unprotect_cmd(names, like, namespace, kind):
    """Clear protected so an entity can be pruned or forgotten."""
    _report_flag("unprotected", _curate("unprotect", names, like, namespace, kind))


@main.command("noise")
@click.argument("names", nargs=-1)
@_selector_opts
def noise_cmd(names, like, namespace, kind):
    """Flag entities as noise (hidden from default queries; reaped by
    prune-noise --drop unless also protected)."""
    _report_flag("flagged noise", _curate("noise", names, like, namespace, kind))


@main.command("unnoise")
@click.argument("names", nargs=-1)
@_selector_opts
def unnoise_cmd(names, like, namespace, kind):
    """Clear the noise flag."""
    _report_flag("cleared noise", _curate("unnoise", names, like, namespace, kind))


@main.command("forget")
@click.argument("names", nargs=-1)
@_selector_opts
@click.option("--dry-run", is_flag=True, help="Preview matches; delete nothing.")
@click.option("--yes", "-y", is_flag=True, help="Skip the confirm prompt.")
def forget_cmd(names, like, namespace, kind, dry_run, yes):
    """Delete entities — row, bitmap memberships, linkage evidence, and dense
    vector. Irreversible (tombstone-logged). The one removal path for protected
    learned `query/*` concepts that prune-noise / vacuum spare.

        rmx forget --namespace query --dry-run     # preview learned concepts
        rmx forget 'query/oldsearch' -y

    The preview and the purge are both `rmx_curate` forget calls; the confirm
    prompt (or `-y`) is this command's gate, so the purge passes `broad` itself
    (task 3.7 #fam-curation-forget)."""
    preview = _curate("forget", names, like, namespace, kind, dry_run=True)
    matched = preview.get("names", [])
    if not matched:
        console.print("[dim]no matching entities[/]")
        return
    if dry_run:
        console.print(f"[yellow]would forget[/] {len(matched)}:")
        for name in matched[:50]:
            console.print(f"  {name}")
        if len(matched) > 50:
            console.print(f"  … +{len(matched) - 50} more")
        return
    if not yes:
        console.print(f"[red]forget {len(matched)} entit"
                      f"{'y' if len(matched) == 1 else 'ies'}?[/]")
        for name in matched[:20]:
            console.print(f"  {name}")
        if len(matched) > 20:
            console.print(f"  … +{len(matched) - 20} more")
        click.confirm("proceed", abort=True)
    r = _curate("forget", names, like, namespace, kind, dry_run=False, broad=True)
    _say_vector_delete_failures(r, "forget")
    console.print(f"[red]forgot[/] {r.get('forgotten', 0)} entities{_blocks_said(r)}")


@main.command("untrack")
@click.argument("paths", nargs=-1)
@click.option("--like", default=None,
              help="SQL LIKE glob over the absolute tracked path, e.g. "
                   "'/Users/me/Applications/PyCharm.app/%'.")
@click.option("--dry-run", is_flag=True, help="Preview matches; delete nothing.")
@click.option("--yes", "-y", is_flag=True, help="Skip the confirm prompt.")
def untrack_cmd(paths, like, dry_run, yes):
    """Stop tracking files matching a path glob, purging their entities.

    The lever `vacuum` cannot pull: vacuum only reaps paths that are GONE from
    disk, so a subtree ingested by mistake but still present (an IDE bundle a
    wide crawl picked up, a vendored dependency tree) stays tracked forever and
    re-reports `stale` on every upstream touch.

        rmx untrack --like '/Users/me/Applications/PyCharm.app/%' --dry-run
        rmx untrack /abs/path/one.py /abs/path/two.py -y

    Irreversible (each path is untrack-logged). Re-ingesting the path brings it
    back.
    """
    if not paths and not like:
        raise click.UsageError("pass PATHS or --like — refusing to untrack "
                               "an entire partition")
    s = _store(write=True)
    preview = s.untrack_by_path(like=like, paths=list(paths) or None,
                                dry_run=True)
    matched = preview.get("paths", [])
    n_ent = preview.get("entities_purged", 0)
    if not matched:
        console.print("[dim]no tracked files match[/]")
        return
    summary = (f"{len(matched)} file{'' if len(matched) == 1 else 's'} "
               f"({n_ent} entit{'y' if n_ent == 1 else 'ies'})")
    if dry_run:
        console.print(f"[yellow]would untrack[/] {summary}:")
        _print_paths(matched, 50)
        return
    if not yes:
        console.print(f"[red]untrack {summary}?[/]")
        _print_paths(matched, 20)
        click.confirm("proceed", abort=True)
    r = s.untrack_by_path(like=like, paths=list(paths) or None, dry_run=False)
    console.print(f"[red]untracked[/] {r.get('files_untracked', 0)} files, "
                  f"purged {r.get('entities_purged', 0)} entities")
    _say_vector_delete_failures(r, "untrack")


def _print_paths(paths, limit):
    for pth in paths[:limit]:
        console.print(f"  {pth}")
    if len(paths) > limit:
        console.print(f"  … +{len(paths) - limit} more")


@list_grp.command("entities")
@click.option("--kind", type=click.Choice(["doc", "code", "concept"]), default=None)
@click.option("--protected/--unprotected", "want_protected", default=None,
              help="Filter to protected (or explicitly unprotected) entities.")
@click.option("--noise/--no-noise", "want_noise", default=None,
              help="Filter to noise (or non-noise) entities.")
@click.option("--limit", default=200, type=int, show_default=True,
              help="Max rows returned.")
@click.option("--json", "as_json", is_flag=True, help="Emit {rows: [...]} as JSON.")
def list_entities(kind, want_protected, want_noise, limit, as_json):
    """List entities. --protected / --noise filter by flag and show them."""
    res = _matrix_verb(action="list_entities", kind=kind, want_protected=want_protected,
                       want_noise=want_noise, limit=limit)
    rows = res.get("rows") or []
    if as_json:
        click.echo(json.dumps(res, default=str))
        return
    if want_protected is None and want_noise is None:
        t = Table("id", "kind", "name", "path", "tldr")
        for e in rows:
            t.add_row(str(e["id"]), e["kind"], e["name"], e.get("path") or "",
                      (e.get("tldr") or "")[:80])
    else:
        t = Table("id", "kind", "name", "prot", "noise")
        for e in rows:
            t.add_row(str(e["id"]), e["kind"], e["name"], "✓" if e.get("protected") else "",
                      "✓" if e.get("noise") else "")
    console.print(t)


main.add_command(_alias(list_entities, "list-entities"))


# ---- linkage types --------------------------------------------------------


@add.command("linkage-type")
@click.argument("name")
@click.option("--directed/--undirected", default=True)
@click.option("--description", "-d", default=None)
def add_linkage_type(name, directed, description):
    """Define a custom linkage type."""
    res = _matrix_verb(action="add_linkage_type", name=name, directed=directed,
                       description=description)
    console.print(f"[green]linkage type[/] {name} (id={res.get('id')})")


main.add_command(_alias(add_linkage_type, "add-linkage-type"))


@list_grp.command("linkages")
def list_linkages():
    """List linkage types."""
    t = Table("id", "name", "directed", "description")
    for lk in _matrix_verb(action="list_linkages").get("rows") or []:
        t.add_row(str(lk["id"]), lk["name"], "yes" if lk.get("directed") else "no",
                  lk.get("description") or "")
    console.print(t)


main.add_command(_alias(list_linkages, "list-linkages"))


# ---- linking --------------------------------------------------------------


@main.command()
@click.argument("concept")
@click.argument("entity")
@click.option("--type", "linkage", default="mentions",
              help="Linkage type (default: mentions).")
@click.option("--no-protect", is_flag=True,
              help="Don't pin the endpoints. By default a manual link protects "
                   "both the concept and entity from vacuum/prune-noise.")
def link(concept, entity, linkage, no_protect):
    """Set bit (linkage, concept, entity). Pins both endpoints by default."""
    res = _matrix_verb(action="link", concept=concept, entity=entity, linkage=linkage,
                       no_protect=no_protect)
    msg = "linked" if res.get("created") else "already linked"
    pinned = "" if no_protect else " (pinned)"
    console.print(f"[green]{msg}[/] {linkage}: {res.get('concept')} -> "
                  f"{res.get('entity')}{pinned}")


@main.command()
@click.argument("concept")
@click.argument("entity")
@click.option("--type", "linkage", default="mentions")
def unlink(concept, entity, linkage):
    """Clear bit (linkage, concept, entity)."""
    res = _matrix_verb(action="unlink", concept=concept, entity=entity, linkage=linkage)
    console.print(f"[yellow]{'unlinked' if res.get('unlinked') else 'not linked'}[/] "
                  f"{linkage}: {res.get('concept')} -> {res.get('entity')}")


# ---- query ----------------------------------------------------------------


def _print_bitmap(s: Store, bm, limit: int = 50):
    t = Table("id", "kind", "name", "path")
    ids = list(bm)
    for eid in ids[:limit]:
        e = s.get_entity_by_id(eid)
        if e:
            t.add_row(str(e.id), e.kind, e.name, e.path or "")
    console.print(t)
    if len(ids) > limit:
        console.print(f"[dim]... {len(ids) - limit} more (cardinality={len(bm)})[/]")
    else:
        console.print(f"[dim]cardinality={len(bm)}[/]")


@main.command()
@click.argument("expr")
@click.option("--pql", "is_pql", is_flag=True, help="Treat expr as PQL not DSL.")
@click.option("--ids-only", is_flag=True)
@click.option("--limit", default=50, type=int)
@click.option("--explain", is_flag=True,
              help="For each result entity, show which (linkage, concept) memberships it has.")
@click.option("--full", "include_noise", is_flag=True,
              help="Include concepts marked noise by prune-noise. Default uses "
                   "the cleaned graph; --full restores the raw index for find/grep "
                   "replacement.")
@click.option("--filter", "name_filter", default=None,
              help="SQL LIKE pattern to filter result entities by name (e.g. '%.pseudo::%').")
@click.option("--strict", is_flag=True,
              help="Disable surface-form variant expansion for concept names. "
                   "By default `mentions:JSONParser` matches concepts canonicalized "
                   "to json_parser too (camelCase/PascalCase/dash/space variants); "
                   "--strict requires an exact name match.")
@click.option("--via-replica", is_flag=True,
              help="Read from the rotation reader slot instead of the daemon. "
                   "Bypasses _store_lock entirely; reads at native DuckDB speed "
                   "even during heavy bg ingest. Reads a snapshot the daemon "
                   "regenerates shortly after each write (snapshot-tier).")
def query(expr, is_pql, ids_only, limit, explain, include_noise, name_filter, strict, via_replica):
    """Run a query. DSL: `mentions:parser AND defines:parser`. PQL: `Row(calls,foo)`."""
    # --explain renders evidence via the daemon's writer-slot path; the
    # replica fast path doesn't (yet) carry the evidence join. Force the
    # daemon route when --explain is set so we don't silently drop the
    # explain output now that the replica is the default read path.
    if not explain:
        via_replica = _should_via_replica(via_replica)
    if via_replica:
        def _run(s):
            qe = QueryEngine(s, include_noise=include_noise, strict=strict)
            with log_query(s, kind="pql" if is_pql else "dsl",
                           body=expr, source="query-replica") as t:
                result = qe.run_pql(expr) if is_pql else qe.run(expr)
                try:
                    t.cardinality = len(result) if hasattr(result, "__len__") else None
                except TypeError:
                    t.cardinality = None
            if name_filter:
                from pyroaring import BitMap
                matching = BitMap(
                    r[0] for r in s._connect().execute(
                        "SELECT id FROM entities WHERE name LIKE ?", (name_filter,)
                    )
                )
                if isinstance(result, list):
                    result = [(eid, w) for eid, w in result if eid in matching]
                elif hasattr(result, '__iter__') and not isinstance(result, int):
                    result = result & matching
            if isinstance(result, list):
                t = Table("entity", "weight")
                for eid, w in result:
                    e = s.get_entity_by_id(eid)
                    t.add_row(e.name if e else str(eid), str(w))
                console.print(t)
                return
            if isinstance(result, int):
                console.print(str(result))
                return
            if ids_only:
                for eid in result:
                    print(eid)
                return
            _print_bitmap(s, result, limit=limit)
        _replica_read(_run)
        return

    from refmatrix import daemon as daemon_mod
    root = _root()
    if daemon_mod.ping(root):
        from refmatrix.verbs import payload_query
        resp = daemon_mod.call(root, "query", {
            **payload_query(expr), "pql": is_pql, "include_noise": include_noise,
            "limit": limit, "name_filter": name_filter, "explain": explain,
            "strict": strict,
        }, timeout=120.0)
        if not resp.get("ok"):
            raise click.ClickException(f"daemon query failed: {resp.get('error')}")
        r = resp["result"]
        if r["shape"] == "int":
            console.print(str(r["value"]))
            return
        if r["shape"] == "weighted":
            t = Table("entity", "weight")
            for row in r["rows"]:
                t.add_row(row["name"] or str(row["id"]), str(row["weight"]))
            console.print(t)
            console.print(f"[dim]cardinality={r['cardinality']}[/]")
            return
        if ids_only:
            for row in r["rows"]:
                print(row["id"])
            return
        t = Table("id", "kind", "name", "path")
        for row in r["rows"]:
            t.add_row(str(row["id"]), row["kind"] or "", row["name"] or "",
                      row["path"] or "")
        console.print(t)
        console.print(f"[dim]cardinality={r['cardinality']}[/]")
        if explain and "evidence" in r:
            for eid_s, ev in r["evidence"].items():
                if not ev:
                    continue
                console.print(f"\n[bold]entity {eid_s}[/]")
                for x in ev:
                    loc = f" {x['file']}:{x['line']}" if x.get("line") else ""
                    console.print(
                        f"  {x['linkage']}:{x['concept']}{loc}"
                    )
        return

    s = _store()
    qe = QueryEngine(s, include_noise=include_noise, strict=strict)
    with log_query(s, kind="pql" if is_pql else "dsl", body=expr, source="query") as t:
        result = qe.run_pql(expr) if is_pql else qe.run(expr)
        try:
            t.cardinality = len(result) if hasattr(result, "__len__") else None
        except TypeError:
            t.cardinality = None
    if name_filter:
        from pyroaring import BitMap
        matching = BitMap(
            r[0] for r in s._connect().execute(
                "SELECT id FROM entities WHERE name LIKE ?", (name_filter,)
            )
        )
        if isinstance(result, list):
            result = [(eid, w) for eid, w in result if eid in matching]
        elif hasattr(result, '__iter__') and not isinstance(result, int):
            result = result & matching
    if isinstance(result, list):
        t = Table("entity", "weight")
        for eid, w in result:
            e = s.get_entity_by_id(eid)
            t.add_row(e.name if e else str(eid), str(w))
        console.print(t)
        return
    if isinstance(result, int):
        console.print(str(result))
        return
    if ids_only:
        for eid in result:
            print(eid)
        return
    _print_bitmap(s, result, limit=limit)
    if explain:
        ids = list(result)[:limit]
        for eid in ids:
            ent = s.get_entity_by_id(eid)
            if not ent:
                continue
            console.print(f"\n[bold]{ent.name}[/]  [{ent.kind}]")
            rows = s.explain_entity(eid)
            t = Table("linkage", "concept", "weight", "evidence")
            for r in rows:
                ev = "—"
                if r["evidence"]:
                    ev = "; ".join(
                        f"{e.get('file') or '?'}:{e.get('line') or '?'}"
                        for e in r["evidence"][:3]
                    )
                w = "" if r["weight"] is None else f"{r['weight']:g}"
                t.add_row(r["linkage"], r["concept_name"] or str(r["concept_id"]),
                          w, ev)
            console.print(t)


def _warn_via_replica(via_replica: bool) -> None:
    """`--via-replica` is accepted but ignored since task 3.7 — every graph read routes
    through the read snapshot (or the in-process store with no daemon). Said, not silent
    (remedy r1 R-L)."""
    if via_replica:
        click.echo("rmx: --via-replica is deprecated and ignored — reads always route "
                   "through the read snapshot (or the in-process store when no daemon "
                   "runs)", err=True)


def _graph_verb(**kw) -> dict:
    """One `rmx_graph` call for a graph-read command (task 3.7 #fam-graph-read, C2): the
    command parses options, CALLS the verb with the CLI's `-p` partition, renders the
    dict. Busy / refused / absent-and-unreadable are ClickExceptions with the verb's words."""
    from refmatrix import verbs as _verbs
    try:
        return _verbs.graph(_root(), partition=_resolve_partition(), **kw)
    except _verbs.VerbError as e:
        raise click.ClickException(str(e)) from e


def _canon_verb(**kw) -> dict:
    """One `rmx_canon` call (task 3.7 #fam-canon, C2)."""
    from refmatrix import verbs as _verbs
    try:
        return _verbs.canon(_root(), **kw)
    except _verbs.VerbError as e:
        raise click.ClickException(str(e)) from e


def _render_rows_table(columns, rows) -> None:
    t = Table(*columns)
    for r in rows:
        t.add_row(*[str(v) for v in r])
    console.print(t)


@main.command()
@click.argument("concept")
@click.option("--depth", default=1, type=int)
@click.option("--linkage", multiple=True, help="Restrict to these linkage types.")
@click.option("--limit", default=50, type=int)
@click.option("--full", "include_noise", is_flag=True,
              help="Include noise-marked concepts in the walk.")
@click.option("--strict", is_flag=True,
              help="Disable surface-form variant expansion for the seed concept.")
@click.option("--via-replica", is_flag=True,
              help="Kept for compatibility: reads always route through the read "
                   "snapshot (or the in-process store when no daemon runs).")
def neighbors(concept, depth, linkage, limit, include_noise, strict, via_replica):
    """Walk linkages from a concept (depth-N closure)."""
    _warn_via_replica(via_replica)
    res = _graph_verb(action="neighbors", concept=concept, depth=depth,
                      linkage=list(linkage) or None, limit=limit,
                      include_noise=include_noise, strict=strict)
    ents = res.get("entities") or []
    _render_rows_table(("id", "kind", "name", "path"),
                       [(e["id"], e["kind"], e["name"], e.get("path") or "") for e in ents])
    card = res.get("cardinality", len(ents))
    if card > len(ents):
        console.print(f"[dim]... {card - len(ents)} more (cardinality={card})[/]")
    else:
        console.print(f"[dim]cardinality={card}[/]")
    if res.get("hint"):
        console.print(f"[dim]{res['hint']}[/]")


@main.command()
@click.argument("symbol", required=False)
@click.option("--linkage", "-l", multiple=True,
              help="Restrict to these linkage types (repeatable).")
@click.option("--max-entities", default=20, type=int)
@click.option("--max-tokens", default=4000, type=int)
@click.option("--format", "fmt", type=click.Choice(["text", "json"]), default="text")
@click.option("--since", default=None,
              help="Branch-scoped: bundle for concepts touched by `git diff --name-only <ref>`.")
@click.option("--fuse", is_flag=True,
              help="Reciprocal Rank Fusion across linkages. Avoids biasing truncation toward early linkage order.")
@click.option("--strict", is_flag=True,
              help="Disable surface-form variant expansion. By default `JSONParser`, "
                   "`json_parser`, `json-parser`, and `json parser` resolve to the "
                   "same canonical concept; --strict requires exact-name match.")
@click.option("--via-replica", is_flag=True,
              help="Read from the rotation reader slot instead of the daemon. "
                   "Lock-free; sees stale-by-N-seconds data.")
@click.option("--degree", default=1, type=int,
              help="Walk reach via seeded PPR (0.63.x). Default 1: one notch "
                   "of expansion beyond the one-hop view — surfaces "
                   "implementation+tests for symbol phrases and ADR-impact "
                   "chains on typed-edge stores. --degree 0 disables; higher "
                   "degrees walk further (lower restart, finer residual).")
@click.option("--include-sessions", is_flag=True,
              help="Include session-summary cards in the co-mention view. Off "
                   "by default: session cards are transient activity logs that "
                   "co-mention everything and drown out durable docs/code. Use "
                   "`rmx session recall <term>` to search sessions instead.")
@click.option("--expand", default=0, type=int,
              help="Context lines around each CONTENT MATCH snippet (grep -C "
                   "style). 0 (default) = the whole matched line only; N = ±N "
                   "surrounding source lines.")
@click.option("--hit-lines", "hit_lines",
              type=click.Choice(["first", "nums", "text"]), default="first",
              help="How many source lines to show per MENTIONED-IN entry. "
                   "first (default) = the first occurrence as a `file:line` "
                   "jump target; nums = every hit line number, compact "
                   "(`file:12,40,77`); text = every hit line WITH its source "
                   "(grep -n). Capped per entry with a `(+N more)` marker.")
@click.option("--grep/--no-grep", "grep_backstop", default=True,
              help="Grep backstop (default on): when the index returns no "
                   "CONTENT hit for the terms, literally `rg` the source tree "
                   "so context is never worse than a plain grep. Hits surface "
                   "in a GREP group; when the daemon is up they're learned into "
                   "the index as a protected `query/<ref>` concept (survives "
                   "prune). --no-grep disables both.")
@click.option("--text", "text", default=None,
              help="Query text — alias of the positional SYMBOL, for parity "
                   "with scan-prompt / memory recall.")
@click.option("--stdin-json", is_flag=True,
              help="Read the query from a UserPromptSubmit JSON envelope on "
                   "stdin ({\"prompt\": ...}) instead of an argument.")
def context(symbol, linkage, max_entities, max_tokens, fmt, since, fuse, strict,
            via_replica, degree, include_sessions, expand, hit_lines,
            grep_backstop, text, stdin_json):
    """Token-budgeted context bundle: anchor + neighbors + their tldr blobs."""
    phase_mark("click-parse")
    from refmatrix.context import (annotate_items, build_context, render_json,
                                   render_json_spans, render_text, render_text_spans)
    from refmatrix import daemon as daemon_mod, telemetry as _tel
    phase_mark("context-import")
    # Uniform query resolution: positional SYMBOL > --text > --stdin-json
    # envelope. Shared with scan-prompt / memory recall. read_stdin=False so a
    # bare `rmx context` in a pipeline doesn't silently consume stdin.
    symbol, _envelope = _resolve_query_env(symbol, text, stdin_json=stdin_json,
                                           read_stdin=False)
    # Task 21.1 R3/R4: every route writes ONE `kind=context` row carrying the session,
    # resolved ONCE here for the row and the call's recall events.
    _ctx_session = (_tel.resolve_event_session(_root(), _envelope) if symbol and not since
                    else _tel.SESSION_UNRESOLVED)
    phase_mark("dispatch")
    # Detect whether the user actually passed --max-entities / --max-tokens
    # so the auto-scale (degree>0) knows whether to multiply or not. An
    # explicit override always wins, even if it happens to match the
    # default.
    ctx = click.get_current_context()
    entities_explicit = (
        ctx.get_parameter_source("max_entities")
        != click.core.ParameterSource.DEFAULT
    )
    tokens_explicit = (
        ctx.get_parameter_source("max_tokens")
        != click.core.ParameterSource.DEFAULT
    )

    # `--since` requires a writer-slot connection (the diff lookup hits
    # path metadata that the replica may not cover yet); honor that case
    # below by leaving via_replica False. Same for the no-symbol path
    # which streams from the writer.
    if not since and symbol:
        via_replica = _should_via_replica(via_replica)
    phase_mark("route-decision")

    if via_replica:
        if since:
            raise click.ClickException("--via-replica does not support --since")
        if not symbol:
            raise click.ClickException("--via-replica requires a symbol")
        def _run(s):
            with log_query(s, kind="context", body=symbol,
                           source="context-replica", session=_ctx_session) as t:
                b = build_context(
                    s, symbol,
                    linkages=list(linkage) or None,
                    max_entities=max_entities,
                    max_tokens=max_tokens,
                    fuse=fuse,
                    strict=strict,
                    degree=degree,
                    include_sessions=include_sessions,
                    expand=expand,
                    hit_lines=hit_lines,
                    grep_backstop=grep_backstop,
                    _entities_explicit=entities_explicit,
                    _tokens_explicit=tokens_explicit,
                )
                t.cardinality = b.total_entities() if b.anchor else 0
            # The renderer returns the spans; the item rows' partitions are read on the
            # store that served the bundle, while it is open (task 21.1 R11).
            out, items = render_json_spans(b) if fmt == "json" else render_text_spans(b)
            return b, out, annotate_items(s, items), t.query_id
        bundle, _out, _items, _qid = _replica_read(_run)
        phase_mark("replica-build_context")
        click.echo(_out)
        _context_emit(_root(), ref=symbol, text=_out, items=_items, query_id=_qid,
                      session=_ctx_session)
        # The replica read is read-only, so the grep backstop can only DISPLAY
        # the floor here. Fold its hits into a protected `query/<ref>` concept
        # via the daemon writer so the next lookup is indexed (and survives
        # prune). Best-effort; never fails the read.
        _maybe_learn_grep_backstop(_root(), daemon_mod, symbol, bundle,
                                   grep_backstop)
        return

    # If a daemon is up, route the simple `context <symbol>` path through
    # the socket before trying to open the catalog ourselves — DuckDB
    # blocks cross-process reads while the daemon holds the write lock.
    if symbol and not since:
        root = _root()
        pinged = daemon_mod.ping(root)
        phase_mark("daemon-ping")
        if pinged:
            from refmatrix.verbs import payload_context
            payload = payload_context(
                symbol, degree=degree, expand=expand, hit_lines=hit_lines,
                max_entities=max_entities, max_tokens=max_tokens,
                fuse=fuse, strict=strict, include_sessions=include_sessions,
                grep_backstop=grep_backstop, fmt=fmt)
            # Multi-linkage + explicitness are CLI-surface extras the shared
            # builder doesn't model; override on top, never inline the dict.
            payload["linkages"] = list(linkage) or None
            payload["entities_explicit"] = entities_explicit
            payload["tokens_explicit"] = tokens_explicit
            # Task 21.1 R3: the daemon route's row (`context-daemon`) was missing — the
            # exploration counted only replica/direct calls. Written HERE, on the caller
            # side, never inside the op or under the daemon's writer lock.
            with log_query(None, kind="context", body=symbol, source="context-daemon",
                           root=root, session=_ctx_session) as t:
                resp = daemon_mod.call(root, "context", payload, timeout=120.0)
                # The daemon-routed branch is the DEFAULT on a live machine and had
                # no marks at all, so ~1.5 s of RPC landed in `exit` — the one path
                # the instrument was never pointed at (ch-bsd plan-12 r2).
                phase_mark("daemon-rpc")
                if not resp.get("ok"):
                    raise click.ClickException(
                        f"daemon context failed: {resp.get('error')}"
                    )
                _out = resp["result"]["body"]
                click.echo(_out)
                for w in resp["result"].get("warnings") or []:
                    click.echo(f"rmx context: {w}", err=True)
            phase_mark("render")
            _context_emit(root, ref=symbol, text=_out,
                          items=resp["result"].get("items") or [], query_id=t.query_id,
                          session=_ctx_session)
            return

    # `--since` path + symbol fallback are read-only — entity / link
    # lookups + build_context rendering. Use the lock-free reader so the
    # command works while the daemon owns the writer slot.
    s = _read_store()
    phase_mark("store-bind")

    if since:
        import shutil
        import subprocess
        if not shutil.which("git"):
            raise click.ClickException("git not on PATH")
        proj = s.root.parent
        out = subprocess.run(
            ["git", "-C", str(proj), "diff", "--name-only", since],
            capture_output=True, text=True, check=True,
        )
        paths = [p for p in out.stdout.splitlines() if p.strip()]
        if not paths:
            console.print(f"[yellow]no files changed since {since}[/]")
            return
        # collect unique concepts that link to entities under those paths
        concept_ids: set[int] = set()
        for relp in paths:
            ap = (proj / relp).resolve()
            for eid in (
                r[0] for r in s._connect().execute(
                    "SELECT id FROM entities WHERE path=?", (str(ap),)
                )
            ):
                for r in s._connect().execute(
                    "SELECT DISTINCT concept_id FROM entity_links WHERE entity_id=?",
                    (eid,),
                ):
                    concept_ids.add(r[0])
        if not concept_ids:
            console.print(f"[yellow]no indexed concepts touch the {len(paths)} changed file(s)[/]")
            return
        # Render a small bundle per concept.
        concept_ents = (s.get_entity_by_id(cid) for cid in concept_ids)
        concept_names = [e.name for e in concept_ents if e is not None]
        per = max(200, max_tokens // max(1, min(len(concept_names), 8)))
        rendered: list[str] = [
            f"# context for changes since {since} — {len(concept_names)} concepts"
        ]
        used = 0
        for name in sorted(concept_names)[:8]:
            b = build_context(s, name, max_tokens=per, max_entities=10,
                              linkages=list(linkage) or None, fuse=fuse,
                              strict=strict, degree=degree)
            if b.anchor is None or not b.groups:
                continue
            block = render_json(b) if fmt == "json" else render_text(b)
            cost = len(block) // 4
            if used + cost > max_tokens:
                rendered.append("# [truncated]")
                break
            rendered.append("")
            rendered.append(block)
            used += cost
        click.echo("\n".join(rendered))
        return

    if not symbol:
        raise click.ClickException("provide a symbol or use --since <git-ref>")
    with log_query(s, kind="context", body=symbol, source="context",
                   session=_ctx_session) as t:
        bundle = build_context(
            s, symbol,
            linkages=list(linkage) or None,
            max_entities=max_entities,
            max_tokens=max_tokens,
            fuse=fuse,
            strict=strict,
            degree=degree,
            include_sessions=include_sessions,
            expand=expand,
            hit_lines=hit_lines,
            grep_backstop=grep_backstop,
            _entities_explicit=entities_explicit,
            _tokens_explicit=tokens_explicit,
        )
        t.cardinality = bundle.total_entities() if bundle.anchor else 0
    phase_mark("build_context")
    _out, _items = render_json_spans(bundle) if fmt == "json" else render_text_spans(bundle)
    click.echo(_out)
    _context_emit(s.root, ref=symbol, text=_out, items=annotate_items(s, _items),
                  query_id=t.query_id, session=_ctx_session)


def _context_emit(root: Path, *, ref: str, text: str, items: list, query_id: str,
                  session: "str | None") -> None:
    """The CLI context routes' ONE emission of `context` events (task 21.1 R11) over the
    payload `click.echo` wrote (the text plus its newline)."""
    from refmatrix import stm as stm_mod, telemetry as _tel
    _tel.emit_context_call(root, ref=ref, items=items,
                           payload=(text + "\n").encode("utf-8"), query_id=query_id,
                           session=session, invocation=_tel.invocation_source(),
                           turn=stm_mod.live_turn(root, session))


def _render_describe(d: dict) -> None:
    """Human-readable rendering of a `describe_entity` payload."""
    import datetime as _dt

    def _ts(v):
        if not v:
            return "—"
        try:
            return _dt.datetime.fromtimestamp(float(v)).strftime(
                "%Y-%m-%d %H:%M:%S")
        except (TypeError, ValueError, OSError):
            return str(v)

    e = d["entity"]
    t = Table("field", "value", title=f"entity {e['id']}", show_lines=False)
    t.add_row("kind", str(e["kind"]))
    t.add_row("name", str(e["name"]))
    t.add_row("path", str(e["path"] or "—"))
    t.add_row("partition", f"{e.get('partition')} (id {e['partition_id']})")
    t.add_row("canonical_name", str(e.get("canonical_name") or "—"))
    t.add_row("protected / noise",
              f"{bool(e['protected'])} / {bool(e['noise'])}")
    t.add_row("created / updated", f"{_ts(e['created_at'])}  →  {_ts(e['updated_at'])}")
    t.add_row("tldr", (e.get("tldr") or "—")[:400])
    meta = e.get("meta")
    t.add_row("meta", json.dumps(meta, indent=2)[:1200] if meta else "—")
    console.print(t)

    v = d.get("vectors") or {}
    tf = d.get("tracked_file")
    pr = d.get("pagerank")
    t2 = Table("subsystem", "state", title="storage")
    t2.add_row("vectors (Lance)",
               (f"present={v.get('present')} dim={v.get('dim')} "
                f"dataset={v.get('dataset', '—')} embedded_at="
                f"{_ts(v.get('embedded_at'))}")
               + (f" error={v['error']}" if v.get("error") else ""))
    t2.add_row("tracked_file",
               (f"mtime={_ts(tf['mtime'])} last_synced={_ts(tf['last_synced'])} "
                f"stale={tf['stale']}") if tf else "— (not a tracked file)")
    t2.add_row("pagerank",
               f"{pr['score']:.6g} (computed {_ts(pr['computed_at'])})"
               if pr else "— (never computed)")
    console.print(t2)

    m = d.get("memory")
    if m:
        t3 = Table("field", "value", title="memory sidecar")
        t3.add_row("mtype", str(m["mtype"]))
        t3.add_row("tags", ", ".join(m["tags"]) if m["tags"] else "—")
        t3.add_row("metadata",
                   json.dumps(m["metadata"], indent=2)[:1200]
                   if m["metadata"] else "—")
        t3.add_row("created / updated",
                   f"{_ts(m['created_at'])}  →  {_ts(m['updated_at'])}")
        # Escape: rich would eat `[[wikilink]]` as console markup, so a GMD
        # body rendered here lost exactly the rel: targets you came to read.
        t3.add_row("content", rich_escape((m["content"] or "")[:2000]))
        console.print(t3)

    out = d["links_out"]
    # `store.link(linkage, concept_id, entity_id)` packs (source, target).
    # These rows match on entity_id, so THIS entity is the target and the
    # `concept` column is the source — the opposite of what a bare "outbound"
    # label suggests. Say so in the header: reading these as outbound is what
    # makes a correctly-stored `amends` edge look inverted.
    t4 = Table("linkage", "source → this", "weight", "evidence",
               title=f"edges INTO this entity — {out['total']} total, "
                     f"{len(out['shown'])} shown")
    for r in out["shown"]:
        ev = r.get("evidence") or []
        first = (f"{Path(ev[0]['file']).name}:{ev[0]['line']}"
                 if ev and ev[0].get("file") else "")
        t4.add_row(r["linkage"], str(r["concept"] or r["concept_id"]),
                   "—" if r["weight"] is None else f"{r['weight']:g}",
                   f"{r['evidence_count']}" + (f" ({first}…)" if first else ""))
    console.print(t4)

    inb = d["links_in"]
    if inb["total"]:
        # Matched on concept_id: this entity is the SOURCE of these edges.
        # A GMD doc's own `rel:` verbs live here.
        t5 = Table("linkage", "this → target", "kind", "weight",
                   title=f"edges FROM this entity — {inb['total']} total, "
                         f"{len(inb['shown'])} shown")
        for r in inb["shown"]:
            t5.add_row(r["linkage"], str(r["name"] or r["entity_id"]),
                       str(r["kind"] or "—"),
                       "—" if r["weight"] is None else f"{r['weight']:g}")
        console.print(t5)

    sib = d["siblings"]
    if sib["total"]:
        t6 = Table("id", "kind", "name",
                   title=f"same-path rows — {sib['total']} total, "
                         f"{len(sib['shown'])} shown")
        for r in sib["shown"]:
            t6.add_row(str(r["id"]), r["kind"], r["name"])
        console.print(t6)


@main.command()
@click.argument("ref")
@click.option("--format", "fmt", type=click.Choice(["text", "json"]),
              default="text")
@click.option("--first", is_flag=True,
              help="On an ambiguous ref, describe the best match instead of "
                   "listing candidates.")
@click.option("--edge-limit", default=200, type=int,
              help="Max inbound / outbound edge rows shown (totals are exact).")
@click.option("--evidence-limit", default=20, type=int,
              help="Max evidence spans kept per outbound edge.")
@click.option("--sibling-limit", default=200, type=int,
              help="Max same-path sibling rows shown.")
@click.option("--no-vectors", is_flag=True,
              help="Skip the Lance probe (catalog-only, no dense import).")
@click.option("--via-replica", is_flag=True,
              help="Kept for compatibility: describe routes through its lock-free "
                   "daemon op (or the in-process store when no daemon runs).")
def describe(ref, fmt, first, edge_limit, evidence_limit, sibling_limit,
             no_vectors, via_replica):
    """Dump EVERY stored fact about one entity — the whole row plus the
    tables that hang off it.

    REF is an entity id, a file path (absolute, project-relative, or a
    suffix like `server.py`), or an entity/concept/memory name.

    Reports: the `entities` row (kind, path, tldr, meta, flags, timestamps,
    canonical_name), the partition it lives in, outbound `(linkage,
    concept)` memberships with evidence spans, inbound edges (what links TO
    it), same-path sibling rows (a doc's anchors, a file's symbols), the
    `tracked_files` sync record with on-disk staleness, the PageRank prior,
    the memory sidecar (content / mtype / tags / metadata), and Lance
    vector presence. `--format json` emits the whole payload verbatim.
    """
    _warn_via_replica(via_replica)
    payload = _graph_verb(action="describe", ref=str(ref), first=first,
                          edge_limit=edge_limit, evidence_limit=evidence_limit,
                          sibling_limit=sibling_limit, no_vectors=no_vectors)
    if payload.get("found") is None:
        cands = payload.get("candidates") or []
        if not cands:
            raise click.ClickException(
                f"no entity matches {ref!r} in partition "
                f"{_resolve_partition()!r}. Try an id, a full path, or "
                f"`rmx locate {ref}`.")
        if fmt == "json":
            click.echo(json.dumps({"ambiguous": cands}, indent=2))
            return
        t = Table("id", "kind", "name", "path",
                  title=f"{len(cands)} matches for {ref!r} — re-run with an id "
                        f"or --first")
        for c in cands:
            t.add_row(str(c["id"]), c["kind"], c["name"], c.get("path") or "—")
        console.print(t)
        return
    if fmt == "json":
        click.echo(json.dumps(payload["found"], indent=2, default=str))
    else:
        _render_describe(payload["found"])


@main.command("co-occur")
@click.argument("concept")
@click.option("--type", "linkage", default="mentions")
@click.option("--limit", default=20, type=int)
@click.option("--full", "include_noise", is_flag=True,
              help="Include noise-marked concepts.")
def co_occur(concept, linkage, limit, include_noise):
    """Concepts that share entities with the given concept under a linkage."""
    res = _graph_verb(action="co_occur", concept=concept, linkage=linkage, limit=limit,
                      include_noise=include_noise)
    _render_rows_table(("concept", "overlap"),
                       [(r["concept"], r["overlap"]) for r in res.get("rows") or []])




def _parse_grep_flags(s: str | None) -> dict:
    """Parse a grep-style flag bundle string into a dict of bool flags.
    Accepts space-separated or bundled forms: '-il', '-i -l', '-inl', '-i'.
    Unknown letters raise click.UsageError."""
    f = {
        "ignore_case": None, "files_only": False, "count": False,
        "invert": False, "word": False, "force_substring": False,
        "force_regex": False, "files_without_match": False,
        "whole_line": False,
        # Output-shaping knobs. NOT pipe-only: a named-file read is a drop-in
        # read and honours them too (bug-060). `_resolve_output_shape` turns
        # these into the one shape every render path consults.
        "line_number": False, "with_filename": None, "quiet": False,
        "only_matching": False, "max_count": None, "after": 0, "before": 0,
    }
    if not s:
        return f
    # Every letter the argv parser honours. `h`/`o` were missing while legal
    # in argv, so `--flags '-o'` raised "unknown letter" for a flag the same
    # command accepted positionally (bug-060).
    valid = "irIRnLlcvwFEHho"
    for chunk in s.split():
        if not chunk.startswith("-") or len(chunk) < 2:
            raise click.UsageError(
                f"--flags: '{chunk}' is not a grep-style flag (need leading dash)"
            )
        for ch in chunk[1:]:
            if ch not in valid:
                raise click.UsageError(
                    f"--flags: unknown letter '-{ch}'. Recognized: {valid}"
                )
            if ch == "i":
                f["ignore_case"] = True
            elif ch == "I":
                f["ignore_case"] = False
            elif ch == "l":
                f["files_only"] = True
            elif ch == "L":
                f["files_without_match"] = True
            elif ch == "c":
                f["count"] = True
            elif ch == "v":
                f["invert"] = True
            elif ch == "w":
                f["word"] = True
            elif ch == "o":
                f["only_matching"] = True
            elif ch == "h":
                f["with_filename"] = False
            elif ch == "H":
                f["with_filename"] = True
            elif ch == "n":
                f["line_number"] = True
            elif ch == "F":
                f["force_substring"] = True
            elif ch == "E":
                f["force_regex"] = True
            # r, n, H are accepted but no-op
    if f["force_substring"] and f["force_regex"]:
        raise click.UsageError("--flags: -F and -E are mutually exclusive")
    if f["files_only"] and f["files_without_match"]:
        raise click.UsageError("--flags: -l and -L are mutually exclusive")
    return f


# Bare grep/rg flag compatibility. `rmx grep -rn "pat" src/` should behave like
# a drop-in for grep/rg so a rewrite hook can route EVERY search through the
# learning grep. Three flag classes:
#   - ANSWER: changes which rows match → honored (or fail loud if unsupported).
#   - FORMAT: only changes rendering/recursion rmx already does → ignored + note.
#   - VALUE: consumes the next token (so it can't be mistaken for the pattern).
_GREP_VALUE_FLAGS = {"-e", "-A", "-B", "-C", "-m", "-g", "--glob", "-t",
                     "--max-count", "--after-context", "--before-context",
                     "--context", "--include", "--exclude", "--exclude-dir",
                     "--iglob", "-T", "--type-not"}
# FORMAT/recursion flags rmx grep ignores (its output is always path:line, it
# always searches the whole index): line numbers, filename toggles, only-match,
# recursion, binary/color/heading knobs.
_GREP_FORMAT_FLAGS = set("nHhroRasIbTup")
_GREP_FORMAT_LONG = {"--color", "--colour", "--no-heading", "--heading",
                     "--line-number", "--no-line-number", "--with-filename",
                     "--no-filename", "--only-matching", "--recursive",
                     "--no-messages", "--binary-files", "--null"}
# Output-shaping flags. rmx grep stands in for grep byte-for-byte on a pipe AND
# on a named-file read, so these are honoured in both — gating them on
# `stdin_mode` is what made `-o` a dead flag on a file read (bug-060).
_GREP_STDIN_SHORT = {
    "n": lambda gf: gf.__setitem__("line_number", True),
    "H": lambda gf: gf.__setitem__("with_filename", True),
    "h": lambda gf: gf.__setitem__("with_filename", False),
    "o": lambda gf: gf.__setitem__("only_matching", True),
}
_GREP_STDIN_LONG = {
    "--line-number": _GREP_STDIN_SHORT["n"],
    "--no-line-number": lambda gf: gf.__setitem__("line_number", False),
    "--with-filename": _GREP_STDIN_SHORT["H"],
    "--no-filename": _GREP_STDIN_SHORT["h"],
    "--only-matching": _GREP_STDIN_SHORT["o"],
}


def _split_grep_argv(tokens: list) -> tuple:
    """Split a raw grep-style argv into (flag_tokens, pattern, paths, warnings).

    Honors `--` (end of flags), `-e PAT` (explicit pattern), and value-taking
    flags (-A/-B/-C/-m/-g/-t) so their argument is never mistaken for the
    pattern. The first non-flag token (or the `-e` value) is the pattern; the
    rest are paths. A pattern beginning with `-` requires `--`."""
    flags: list = []
    pattern = None
    pattern_from_file = False
    paths: list = []
    warnings: list = []
    i = 0
    n = len(tokens)
    end_of_flags = False
    while i < n:
        tok = str(tokens[i])
        if not end_of_flags and tok == "--":
            end_of_flags = True
            i += 1
            continue
        is_flag = (not end_of_flags) and tok.startswith("-") and tok != "-"
        if is_flag:
            # -e PAT: the value IS the pattern.
            base = tok.split("=", 1)[0]
            # -f FILE / --file=FILE: grep's PATTERN FILE. The patterns come
            # from the file, so every positional is a path (2026-10-07: the
            # rmx `-f` bundle is gone and `-f` means what it means to grep).
            if base in ("-f", "--file"):
                flags.append(tok)
                if "=" not in tok and i + 1 < n:
                    flags.append(str(tokens[i + 1])); i += 1
                pattern_from_file = True
                i += 1
                continue
            if base == "-e" or base == "--regexp":
                if "=" in tok:
                    pattern = tok.split("=", 1)[1]
                elif i + 1 < n:
                    pattern = str(tokens[i + 1]); i += 1
                i += 1
                continue
            flags.append(tok)
            # consume a value token for value-flags written separately (-C 3).
            if base in _GREP_VALUE_FLAGS and "=" not in tok and i + 1 < n:
                flags.append(str(tokens[i + 1])); i += 1
            i += 1
            continue
        # non-flag: pattern first, then paths (all paths under -f FILE).
        if pattern is None and not pattern_from_file:
            pattern = tok
        else:
            paths.append(tok)
        i += 1
    return flags, pattern, paths, warnings


def _grep_bare_flags(flag_tokens: list, gf: dict, stdin_mode: bool = False) -> tuple:
    """Fold bare grep/rg flag tokens into `gf` (mutated in place) with grep
    semantics. Returns (ignored_note | None, error | None, delegate | list).

    ANSWER flags are honored on the index; FORMAT flags are ignored (surfaced
    in the note); a valid grep/rg flag the index CANNOT express (path filters
    -g/--glob/-t/--include, context -A/-B/-C, per-file -m, unknown letters/
    longs, -NUM) lands in `delegate` — the caller then bypasses the index and
    runs the real tool with the original argv, so every flag keeps its real
    semantics. `error` is reserved for genuinely malformed input (bad numeric
    value, mutually exclusive flags).

    Under `stdin_mode` (pipe filtering, no index involved) rmx grep IS grep, so
    the rendering flags -n/-H/-h/-o/-q and the value flags -m/-A/-B/-C are
    honored rather than ignored."""
    ignored: list = []
    delegate: list = []
    j = 0
    n = len(flag_tokens)
    while j < n:
        tok = str(flag_tokens[j]); j += 1
        base = tok.split("=", 1)[0]
        # value-flags: their consumed argument was appended right after them.
        if base in _GREP_VALUE_FLAGS:
            has_inline = "=" in tok
            val = None
            if has_inline:
                val = tok.split("=", 1)[1]
            elif j < n:
                val = flag_tokens[j]; j += 1
            if base in ("-A", "-B", "-C", "-m", "--after-context",
                        "--before-context", "--context", "--max-count"):
                if not stdin_mode:
                    # Context/max-count shape the ANSWER; the indexed path
                    # can't render them, the real tool can.
                    delegate.append(f"{base} (context/max-count)")
                    continue
                try:
                    num = int(str(val))
                except (TypeError, ValueError):
                    return None, (f"grep: '{base}' expects a number, got "
                                  f"{val!r}"), delegate
                if base in ("-m", "--max-count"):
                    gf["max_count"] = num
                elif base in ("-A", "--after-context"):
                    gf["after"] = num
                elif base in ("-B", "--before-context"):
                    gf["before"] = num
                else:
                    gf["after"] = gf["before"] = num
                continue
            # -g/--glob/-t/--include… narrow the file set — the index can't,
            # the real tool can.
            delegate.append(f"{base} (path filter)")
            continue
        if base.startswith("--"):
            if base in _GREP_FORMAT_LONG:
                if base in _GREP_STDIN_LONG:
                    _GREP_STDIN_LONG[base](gf); continue
                ignored.append(tok); continue
            if base in ("--quiet", "--silent"):
                if stdin_mode:
                    gf["quiet"] = True; continue
                delegate.append(f"{base} (exit-code semantics)")
                continue
            if base in ("--ignore-case",): gf["ignore_case"] = True; continue
            if base in ("--word-regexp",): gf["word"] = True; continue
            if base in ("--invert-match",): gf["invert"] = True; continue
            if base in ("--files-with-matches",): gf["files_only"] = True; continue
            if base in ("--files-without-match",):
                gf["files_without_match"] = True; continue
            if base in ("--count",): gf["count"] = True; continue
            if base in ("--fixed-strings",): gf["force_substring"] = True; continue
            if base in ("--extended-regexp", "--regexp-extended"):
                gf["force_regex"] = True; continue
            if base in ("--line-regexp",): gf["whole_line"] = True; continue
            delegate.append(f"{base} (not index-expressible)")
            continue
        # short cluster, e.g. -inl. Value letters may carry their argument
        # attached (`-C1`, `-nA2`, `-m10`) and a bare `-3` means `-C 3`.
        body = tok[1:]
        if body.isdigit():
            # `-NUM` (GNU -C shorthand): let the real tool interpret its own
            # dialect rather than guessing.
            delegate.append(f"{tok} (-NUM context shorthand)")
            continue
        k = 0
        while k < len(body):
            ch = body[k]; k += 1
            if ch in "ABCm" and body[k:].isdigit() and body[k:]:
                num = int(body[k:]); k = len(body)
                if not stdin_mode:
                    ignored.append(f"-{ch}{num}")
                elif ch == "m": gf["max_count"] = num
                elif ch == "A": gf["after"] = num
                elif ch == "B": gf["before"] = num
                else: gf["after"] = gf["before"] = num
                continue
            if ch == "i": gf["ignore_case"] = True
            elif ch == "w": gf["word"] = True
            elif ch == "v": gf["invert"] = True
            elif ch == "l": gf["files_only"] = True
            elif ch == "L": gf["files_without_match"] = True
            elif ch == "c": gf["count"] = True
            elif ch == "F": gf["force_substring"] = True
            elif ch == "E": gf["force_regex"] = True
            elif ch == "x": gf["whole_line"] = True
            elif ch == "q" and stdin_mode: gf["quiet"] = True
            elif ch in _GREP_STDIN_SHORT:
                _GREP_STDIN_SHORT[ch](gf)
            elif ch in _GREP_FORMAT_FLAGS:
                ignored.append(f"-{ch}")
            else:
                delegate.append(f"-{ch} (not index-expressible, in {tok!r})")
    if delegate and not stdin_mode:
        return None, None, delegate
    if gf["force_substring"] and gf["force_regex"]:
        return None, "grep: -F and -E are mutually exclusive", delegate
    if gf["files_only"] and gf["files_without_match"]:
        return None, "grep: -l and -L are mutually exclusive", delegate
    note = None
    if ignored:
        seen = []
        for x in ignored:
            if x not in seen: seen.append(x)
        note = ("rmx grep: ignoring formatting/recursion flags "
                + " ".join(seen) + " (output is always path:line over the "
                "whole index)")
    return note, None, delegate


def _render_grep_rows(rows, gf, limit, source_tag="idx"):
    """Render index-backed rows respecting the gf flag bundle:
      -l files-only          → one line per unique file path
      -L files-without-match → refused, falls back to rg (needs file universe)
      -c count               → `path: N` per file
      -v invert              → refused, falls back to rg (needs a full
                               entity universe the indexed rows lack)
      default                → `path:line  [src linkage]  concept` per row
    """
    if gf["invert"] or gf["files_without_match"]:
        # Both -v and -L need a complete file universe to subtract matches
        # from. The indexed path only sees matched rows, so we can't
        # express either honestly. Punt to the rg/grep fallback.
        flag_name = "-L (files-without-match)" if gf["files_without_match"] else "-v (invert)"
        console.print(
            f"[yellow]{flag_name} is not implemented on the indexed path; "
            "drop --no-fallback to use rg's equivalent.[/]"
        )
        return
    if gf["files_only"]:
        seen: list[str] = []
        seen_set: set[str] = set()
        for r in rows:
            loc = r["path"] or r["entity"]
            if loc and loc not in seen_set:
                seen_set.add(loc)
                seen.append(loc)
                if len(seen) >= limit:
                    break
        for loc in seen:
            click.echo(loc)
        return
    if gf["count"]:
        from collections import Counter
        c: Counter = Counter()
        for r in rows:
            loc = r["path"] or r["entity"]
            if loc:
                c[loc] += 1
        for loc, n in c.most_common(limit):
            click.echo(f"{loc}: {n}")
        return
    # Default rendering — file:line  [src linkage]  concept
    for r in rows:
        loc = r["path"] or r["entity"]
        line = f":{r['line']}" if r["line"] is not None else ""
        click.echo(
            f"{loc}{line}  [{r['linkage']}]  {r['concept']}"
        )


def _is_stdin_piped() -> bool:
    """Is stdin a STREAM someone handed us, rather than nothing?

    THE QUESTION CHANGED, and that is bug-062's fix. This used to ask whether
    bytes were PENDING, which conflates "the producer wrote nothing yet/ever"
    with "there is no producer": `{ true; } | rmx grep hello` read as not-piped,
    fell through to index exploration, and returned repo hits with exit 0 where
    grep prints nothing and exits 1 — inverting `if cmd | rmx grep PAT`. It also
    TAUGHT the graph from a tree search nobody asked for.

    bug-062's own analysis said the two cases are indistinguishable at the fd
    level ("both a FIFO at EOF") and therefore needed a product decision. They
    are not, and measuring said so (`tests/test_grep_empty_pipe.py` pins it):

        bare command under the Claude Bash tool   fd 0 = CHR  (/dev/null)
        `{ true; } | cmd`                         fd 0 = FIFO

    So the shape of the fd answers it. A FIFO is a pipe whether or not anything
    was written — which is exactly how grep treats one — and a character device
    is not a pipe no matter how non-tty it looks.

    This also RETIRES the blocking `select()` + FIONREAD probe that the 0.65.1
    stdin race required. That probe existed to wait out a slow upstream before
    judging emptiness; with emptiness no longer part of the judgement there is
    nothing to wait for, so the slow-producer race cannot come back through this
    function and a pipeline stage no longer blocks here at all.

    Regular files count: `rmx grep PAT < file` is stdin input to grep too. A
    closed fd 0, or an fstat that raises, is not a stream.
    """
    import sys as _sys
    try:
        import os as _os
        import stat as _stat
        st = _os.fstat(_sys.stdin.fileno())
    except (ValueError, OSError, AttributeError, TypeError):
        # Closed fd, a replaced `sys.stdin` with no `fileno()` (CliRunner), or
        # None. Not a stream we can read.
        return False
    mode = st.st_mode
    if _stat.S_ISFIFO(mode):
        # A shell pipeline, and the only shape bug-062 is about.
        return True
    if _stat.S_ISREG(mode):
        # A redirect of an EMPTY file is still a redirect: grep reads it, finds
        # nothing and exits 1. Size is not the question here either.
        return True
    # A SOCKET is deliberately NOT a stream here, and that cost a regression to
    # learn: this harness hands a BACKGROUNDED command a unix socket on fd 0, so
    # counting `S_ISSOCK` made `rmx grep PATTERN` try to filter a socket that
    # never delivers data and never delivers EOF — a real process sat blocked
    # for five minutes at 0.11 s CPU while the same grep in the foreground took
    # 0.21 s. Nothing in a pipeline hands a socket to a filter; it is an
    # artifact of how a command was launched. A hang is the worst outcome a read
    # command has, because it is indistinguishable from slow and takes the whole
    # turn, so an ambiguous socket explores instead.
    #
    # CHR, DIR, BLK, SOCK: not a stream. A TTY needs no separate `isatty()` —
    # a terminal IS a character device, so it lands here with /dev/null. The
    # mutation check is what established that: deleting an `isatty()` pre-check
    # changed no behaviour, including with a real pty, so it was a branch no
    # test could ever hold responsible.
    return False


_STDIN_LABEL = "(standard input)"
# Modes whose stdout is near-certainly parsed by the next stage of the
# pipeline (`| wc -l`, `&& …`, `$(…)`): the rmx addendum is suppressed so it
# can never be mistaken for data.
_STDIN_MACHINE_KEYS = ("quiet", "count", "files_only", "files_without_match",
                       "only_matching")


def _grep_stdin(pattern: str, regex: bool, gf: dict, limit: int | None,
                tlog: "log_query | None" = None) -> None:
    """Pipe-mode grep: search lines from sys.stdin, ignore the index.

    Output is byte-compatible with `grep` reading stdin — plain matching
    lines, `N:` only under -n, `(standard input):` only under -H — because a
    rewrite hook drops this into arbitrary pipelines where the next stage
    parses what grep would have produced. Honors -i/-I/-w/-v/-F/-E/-x plus
    the pipe-mode knobs -n/-H/-h/-o/-q/-c/-l/-L/-m/-A/-B/-C. Exits 1 when
    nothing matched (grep's contract for `&&` / `if` callers).

    Anything rmx has to add beyond grep is appended AFTER the grep output,
    never interleaved with it (see `_grep_stdin_addendum`)."""
    import re as _re
    import sys as _sys
    from collections import deque as _deque
    if regex:
        rx_pattern = pattern
    else:
        rx_pattern = _re.escape(pattern)
    if gf["word"]:
        rx_pattern = rf"\b{rx_pattern}\b"
    if gf["whole_line"]:
        rx_pattern = rf"^(?:{rx_pattern})$"
    flags_re = _re.IGNORECASE if gf["ignore_case"] is True else 0
    try:
        rx = _re.compile(rx_pattern, flags_re)
    except _re.error as exc:
        raise click.ClickException(f"invalid regex: {exc}")

    max_count = gf["max_count"]
    cap = limit if limit is not None else None
    before, after = gf["before"], gf["after"]
    show_num = gf["line_number"]
    show_name = bool(gf["with_filename"])

    def _fmt(n: int, line: str, sep: str = ":") -> str:
        head = f"{_STDIN_LABEL}{sep}" if show_name else ""
        if show_num:
            head += f"{n}{sep}"
        return head + line

    out: list[str] = []
    total = 0
    ctx_before = _deque(maxlen=before) if before else _deque(maxlen=0)
    after_left = 0
    last_emitted = 0        # line number of the last line pushed to `out`
    truncated = False
    for n, raw in enumerate(_sys.stdin, start=1):
        line = raw.rstrip("\n")
        hit = bool(rx.search(line))
        if gf["invert"]:
            hit = not hit
        if hit and max_count is not None and total >= max_count:
            hit = False
            after_left = 0
        if hit:
            total += 1
            if cap is not None and total > cap:
                truncated = True
            elif not gf["quiet"] and not gf["count"] and not gf["files_only"]:
                if (before or after) and last_emitted and out and \
                        n - len(ctx_before) > last_emitted + 1:
                    out.append("--")
                for cn, cline in ctx_before:
                    out.append(_fmt(cn, cline, "-"))
                if gf["only_matching"]:
                    for m in rx.finditer(line):
                        out.append(_fmt(n, m.group(0)))
                else:
                    out.append(_fmt(n, line))
                last_emitted = n
            ctx_before.clear()
            after_left = after
            if gf["quiet"] or (gf["files_only"] and not gf["count"]):
                # Nothing more to learn: -q/-l answer on the first match.
                break
        else:
            if after_left and not (gf["quiet"] or gf["count"]
                                   or gf["files_only"]):
                out.append(_fmt(n, line, "-"))
                last_emitted = n
                after_left -= 1
            elif before:
                ctx_before.append((n, line))

    # --- grep-expected output first, verbatim -------------------------------
    emitted = 0
    if gf["quiet"]:
        pass
    elif gf["count"]:
        click.echo(str(total))
        emitted = 1
    elif gf["files_only"]:
        if total:
            click.echo(_STDIN_LABEL)
            emitted = 1
    elif gf["files_without_match"]:
        if not total:
            click.echo(_STDIN_LABEL)
            emitted = 1
    else:
        for line in out:
            click.echo(line)
        emitted = len(out)
    # Task 21.1 R6: `cardinality` was null on every one of the 3,521 grep-stdin rows of
    # the exploration window (2026-09-23..10-07); it is the number of lines emitted.
    if tlog is not None:
        tlog.cardinality = emitted

    # --- rmx-specific output strictly AFTER the grep output -----------------
    if truncated:
        click.echo(f"rmx grep: output capped at --limit {cap} "
                   f"({total} lines matched)", err=True)
    if not gf["quiet"] and not any(gf[k] for k in _STDIN_MACHINE_KEYS):
        _grep_stdin_addendum(pattern, total)

    raise SystemExit(0 if total else 1)


def _grep_stdin_addendum(pattern: str, total: int) -> None:
    """Append what rmx knows about PATTERN beneath the grep output.

    Best-effort and strictly additive: the grep-compatible lines are already
    on stdout, so this block starts with a `# rmx` marker and any failure
    (no index, no daemon, cold store) is swallowed — a pipe filter must never
    fail because the index was unavailable. Disable with RMX_GREP_NOTE=0."""
    import os as _os
    if _os.environ.get("RMX_GREP_NOTE", "1") in ("0", "false", "no"):
        return
    rows = []
    try:
        from refmatrix import daemon as daemon_mod
        root = _root()
        if not daemon_mod.ping(root):
            return          # no daemon: a pipe filter must not open the store
        resp = daemon_mod.call(root, "grep_indexed", {
            "pattern": pattern, "regex": False, "linkage": None,
            "kind": None, "limit": 5,
        }, timeout=3.0, retries=0)
        if resp.get("ok"):
            rows = (resp.get("result") or {}).get("rows") or []
    except Exception:
        return
    if not rows:
        return
    # Provenance goes to STDERR, never stdout (2026-09-14): the PreToolUse
    # rewrite turns `grep … | awk` into `rmx grep … | awk`, and a "# rmx: …"
    # line on stdout became `set -o #` in a generated script. Same rule the
    # fallback banner already follows — stdout is grep bytes only.
    click.echo(f"# rmx: {pattern!r} in the index "
               f"({len(rows)} of the top references)", err=True)
    for r in rows[:5]:
        loc = r.get("path") or r.get("entity") or ""
        line = f":{r['line']}" if r.get("line") is not None else ""
        click.echo(f"#   {loc}{line}  [{r.get('linkage')}]  {r.get('concept')}",
                   err=True)


def _filter_rows_by_paths(rows: list[dict], paths: tuple) -> list[dict]:
    """Keep only index rows whose `path` lies under any of the given paths."""
    if not paths:
        return rows
    resolved = [Path(p).resolve() for p in paths]
    out: list[dict] = []
    for r in rows:
        rp = r.get("path")
        if not rp:
            continue
        try:
            rp_abs = Path(rp).resolve()
        except (OSError, ValueError):
            continue
        if any(rp_abs == base or rp_abs.is_relative_to(base) for base in resolved):
            out.append(r)
    return out


@main.command(context_settings={"ignore_unknown_options": True,
                                # grep's -h is "no filename"; click claimed
                                # it as --help, so it never reached the parser.
                                "help_option_names": ["--help"]})
@click.argument("argv", nargs=-1, type=click.UNPROCESSED)
@click.option("--regex/--substring", default=False,
              help="Treat PATTERN as a regex. Default is a case-SENSITIVE "
                   "substring, as in grep; -i ignores case. On the path-less "
                   "index read a MULTI-WORD pattern also matches its "
                   "identifier spellings (snake/camel/kebab), "
                   "case-insensitively.")
@click.option("--linkage", default=None,
              help="Restrict to one linkage type (e.g. defines, mentions).")
@click.option("--kind", "-k", type=click.Choice(["doc", "code"]), default=None,
              help="Restrict to entities of this kind.")
@click.option("--limit", default=100, type=int,
              help="Cap the number of result rows (or files in -l mode). "
                   "0 = no cap. On a drop-in invocation with explicit file "
                   "paths the cap is OFF unless you pass this flag, because "
                   "grep returns every match; a truncated set is always "
                   "reported on stderr.")
@click.option("--fallback/--no-fallback", default=True,
              help="Fall through to `rg` (then `grep -rn`) when the indexed "
                   "lookup returns zero matches.")
@click.option("--learn/--no-learn", default=True,
              help="When fallback finds hits, fold them into the index as a "
                   "`query/PATTERN` concept so future searches hit the index.")
@click.option("--via-replica", is_flag=True,
              help="Read from the rotation reader slot instead of the daemon. "
                   "Lock-free; default ON when the replica file exists. "
                   "Learning still works: fallback hits are brokered to "
                   "the daemon writer as a fire-and-forget RPC.")
@click.pass_context
def grep(ctx, argv, regex, linkage, kind, limit, fallback,
         learn, via_replica):
    """Index-backed grep: find concepts whose name matches PATTERN and
    print file:line for every recorded reference. Falls back to `rg` /
    `grep -rn` under the project root when the index has no hits.

    Drop-in for grep/rg: bare grep-style flags work directly, so a rewrite hook
    can route every search through the learning grep.

        rmx grep -rn "daemon" src/           # bare flags, like grep
        rmx grep -i -l "daemon" src/         # case-insensitive, files only
        rmx grep -inl "Daemon"               # bundled short flags
        rmx grep -e "-x" -- src/             # -e gives the pattern
        rg -l TODO | rmx grep "FIXME"        # pipe mode (no index)

    Answer-changing flags (-i -w -v -l -L -c -F -E -x -e) are honored;
    formatting/recursion flags (-n -H -r -o --color …) are ignored with a note;
    an unsupported flag that would change the result set (path filters
    -g/--glob/-t, unknown letters) fails loudly rather than silently mangling
    the search. `-f FILE` / `--file=FILE` is grep's pattern file; the old
    `-f/--flags` bundle was removed 2026-10-07 (pass grep flags bare).
    """
    import sys as _sys
    # The `-f/--flags` bundle is GONE (user, 2026-10-07): it collided with
    # grep's own `-f FILE`, so `git diff | rmx grep -f '-c' "^+"` meant two
    # different things (plan-16 spec review r3 #b-r3-1). Bare grep flags have
    # worked since 0.25.7. `--flags` is refused with a pointer, never read as
    # something else.
    for tok in argv:
        if str(tok) == "--flags" or str(tok).startswith("--flags="):
            raise click.UsageError(
                "--flags was removed: pass grep flags directly "
                "(e.g. `rmx grep -c -i PAT`). `-f FILE` is grep's pattern file.")
    flag_tokens, pattern, path_strs, _w = _split_grep_argv(list(argv))
    _pattern_file = any(t.split("=", 1)[0] in ("-f", "--file") for t in flag_tokens)
    if pattern is None and not _pattern_file:
        raise click.UsageError("grep: no PATTERN given")
    # The argv SPELLINGS, not `Path` objects (ch-bsd r3 #b-4): `str(Path(
    # './f0.txt')) == 'f0.txt'`, so converting here collapsed `./f0.txt
    # f0.txt` into one `-c` row with the SUMMED count — the r2 #b-2 defect
    # surviving one call above the code that fixed it. grep echoes a path
    # exactly as given; so does every consumer below.
    paths = list(path_strs)
    gf = _parse_grep_flags(None)
    # Pipe mode is decided BEFORE flag folding: it changes which flags are
    # answer-changing (-n/-o/-m/-A… render output when we're standing in for
    # grep, but mean nothing against the index).
    # Explicit path args win over a pipe — `foo | grep pat file` searches
    # the file, never stdin (grep's contract). Short-circuiting also skips
    # the blocking pipe probe when stdin was never the target.
    piped = (not paths) and _is_stdin_piped()
    if flag_tokens:
        note, err, delegate = _grep_bare_flags(flag_tokens, gf,
                                               stdin_mode=piped)
        if err:
            raise click.UsageError(err)
        if delegate:
            # Full flag compatibility: a valid grep/rg flag the index can't
            # express bypasses the index — the real tool runs with the
            # ORIGINAL argv so every flag keeps its native semantics. It
            # teaches nothing (ch-bsd r6 #s-1), and an EXPLICIT `--learn`
            # that it cannot honour says so, as the toggle branch does
            # (ch-bsd r7 #m-4). stdout stays the tool's bytes.
            try:
                if (ctx.get_parameter_source("learn")
                        is click.core.ParameterSource.COMMANDLINE and learn):
                    click.echo("# rmx: a delegated grep teaches nothing — "
                               "--learn ignored for this call", err=True)
            except Exception as e:  # noqa: BLE001 — a note, never a failure
                click.echo(f"# rmx: --learn note unavailable ({type(e).__name__})",
                           err=True)
            _grep_delegate(list(argv), path_strs, delegate, piped=piped)
            return
        # Habitual grep flags (-rn) hit this on every call; the note says
        # nothing actionable, so it only prints under RMX_GREP_VERBOSE=1.
        if note and not piped and os.environ.get("RMX_GREP_VERBOSE"):
            click.echo(note, err=True)
    # --regex/--substring is the canonical control; -F / -E in --flags can
    # override it for convenience.
    if gf["force_substring"]:
        regex = False
    if gf["force_regex"]:
        regex = True
    if not regex and not gf["force_substring"]:
        # GNU BRE escape metas (\| \( \{ …) have no substring reading and
        # no python-re equivalent in this mode: matching them literally
        # returned the silent wrong answer for `grep 'a\|b'` piped through
        # the drop-in wrappers. UsageError exits 2, which is the wrappers'
        # fall-back-to-the-real-tool signal.
        import re as _re
        bre = _re.search(r"\\[|(){}]", pattern)
        if bre:
            raise click.UsageError(
                f"grep: BRE escape {bre.group(0)!r} is not supported "
                "(pass -E for ERE, or -F for a literal match)"
            )

    # Stdin mode: data piped in → grep the pipe, ignore the index entirely.
    # isatty() alone is not enough -- subprocess invocations (Bash tool,
    # post-commit hooks) have a non-tty stdin even when no data is being
    # piped, which used to silently swallow the request. Peek with select
    # to confirm there is actually a byte ready before switching modes.
    if piped:
        # --limit is an index-side guard; silently truncating a pipe would be
        # a wrong answer, so it only applies when the user asked for it.
        cap = limit
        try:
            ctx = click.get_current_context()
            if (ctx.get_parameter_source("limit")
                    == click.core.ParameterSource.DEFAULT):
                cap = None
        except Exception:
            cap = None
        # The filter path was INVISIBLE in query.log: it returns before the
        # store is resolved, so no `log_query` ever wrapped it. The root is
        # passed as a callable and resolved at exit, after the bytes are out,
        # so a piped grep still pays nothing for being counted.
        with log_query(None, kind="grep", body=pattern,
                       source="grep-stdin", root=_root) as _tlog:
            _tlog.answered_by = "stdin"
            _tlog.learn = False   # a filter teaches nothing, by contract
            _grep_stdin(pattern, regex, gf, cap, tlog=_tlog)
        return

    # -x / --line-regexp: whole-line match. Forces regex and anchors the
    # pattern; an answer-changing flag, so it must be honored, not ignored.
    if gf["whole_line"]:
        regex = True
    # Word-boundary wrapping when regex mode is on.
    effective_pattern = pattern
    if gf["word"] and regex:
        effective_pattern = rf"\b{pattern}\b"
    if gf["whole_line"]:
        effective_pattern = rf"^{effective_pattern}$"
    from refmatrix import daemon as daemon_mod
    root = _root()
    # The operator-level toggle, resolved ONCE here — above the replica /
    # daemon / direct fork, for the same reason `--limit` and the output shape
    # are (bug-058: a rule resolved per path becomes a rule implemented per
    # path). `--learn` governs one invocation; this governs the machine, and
    # neither the daemon's drain nor a hook-spawned child ever sees a flag.
    from refmatrix import learn_switch as _ls
    _learn_state = _ls.decision(root)
    if learn and not _learn_state.enabled:
        explicit = False
        try:
            explicit = (ctx.get_parameter_source("learn")
                        is click.core.ParameterSource.COMMANDLINE)
        except Exception:
            explicit = False
        if explicit:
            # A DEFAULT-on call silenced by the operator's own marker stays
            # quiet — a line per grep would make the toggle unusable. An
            # explicit `--learn` asked for something the toggle refused, and
            # that conflict is said out loud, once, on stderr (stdout is grep
            # bytes only).
            click.echo(
                f"# rmx: learning is disabled ({_learn_state.rule}) — "
                f"--learn ignored for this call", err=True)
        learn = False
    # `--limit` means two different things and conflating them is what made a
    # 500-match read return 100 rows with exit 0 (bug-058). An EXPLICIT flag is
    # a user instruction and is always honoured; the DEFAULT is an exploration
    # cap that must not apply to a drop-in read of explicit file paths, where
    # grep returns everything. 0 disables it either way.
    #
    # Resolved HERE, above the replica / daemon / direct fork, because the
    # replica branch is the DEFAULT path and an earlier fix that resolved this
    # further down reached only the branch it was written beside.
    if limit == 0 or (paths and ctx.get_parameter_source("limit")
                      is not click.core.ParameterSource.COMMANDLINE):
        limit = None
    via_replica = _should_via_replica(via_replica)
    if via_replica:
        # Read-only replica path. Skip the daemon entirely so a busy
        # writer can't make us wait. `--learn` is implicitly disabled
        # because writes require the daemon's write connection.
        # `--learn` stays honored under the replica default: the read is
        # lock-free, and any fallback hits are brokered to the daemon
        # writer via `learn_from_grep` (see _grep_run_direct). Pre-0.55
        # this forced learn OFF, which silently made the "learning grep"
        # teach nothing on its default path.

        def _run(s):
            with log_query(s, kind="grep", body=pattern,
                           source="grep-replica", root=root) as _tlog:
                _tlog.learn = bool(learn)
                _grep_run_direct(
                    s, pattern, effective_pattern, regex,
                    linkage, kind, limit, fallback, learn, gf, paths, _tlog,
                )
        _replica_read(_run)
        return
    # Read-only Store from the replica reader slot. A read-only attach
    # against the ACTIVE catalog is impossible while the daemon holds it:
    # DuckDB takes an exclusive cross-process lock, so even a read_only
    # open raises `IOException: Could not set lock on file`. So when the
    # daemon is up we use the replica (`_reader_store`, which returns None
    # on a lock conflict / missing replica); `_grep_run` then serves the
    # read over the daemon RPC (`grep_indexed`) and never touches `s`.
    # Only with no daemon do we open the catalog directly via `_store()`.
    # Try the replica FIRST regardless of ping: a saturated daemon fails the
    # 0.5s ping but the replica is still lock-free, so this avoids opening the
    # writer slot (which would raise "Conflicting lock"). s stays None when
    # there's no replica but a daemon is up -> `_grep_run` serves via RPC.
    s = _reader_store()
    if s is None and not daemon_mod.ping(root):
        s = _store()
    with log_query(s, kind="grep", body=pattern, source="grep",
                   root=root) as _tlog:
        _tlog.learn = bool(learn)
        _grep_run(
            s, root, daemon_mod, pattern, effective_pattern, regex,
            linkage, kind, limit, fallback, learn, gf, paths, _tlog,
        )


def _grep_delegate(raw_tokens: list, path_strs: list, reasons: list,
                   piped: bool = False) -> None:
    """Run the user's grep invocation VERBATIM through the real tool because
    it carries flags the index can't express. rg first (it understands most
    of the surface); on a usage error (exit 2 — e.g. grep-only flags like
    --include) retry with grep. Output passes through byte-for-byte, and
    nothing is taught (ch-bsd r6 #s-1: the output's shape is the user's).

    Exit codes follow the tool: 0 hits, 1 no hits, tool's own error text on
    genuinely invalid flags — flag compatibility means the real tool is the
    authority, not this wrapper."""
    import shutil
    import subprocess
    import sys as _sys

    tokens = [str(x) for x in raw_tokens]
    if not path_strs and not piped:
        # No explicit target and no pipe: grep/rg would read stdin and hang.
        tokens = tokens + [str(_root().parent)]
        # A directory target needs recursion under plain grep; rg recurses
        # by default. Harmless duplicate if the user already passed -r.
        grep_extra = ["-r"]
    else:
        grep_extra = []
    stdin_arg = None if piped else subprocess.DEVNULL

    attempts = []
    rg = shutil.which("rg")
    if rg:
        attempts.append([rg, *tokens])
    gtool = shutil.which("grep")
    if gtool:
        attempts.append([gtool, *grep_extra, *tokens])
    if not attempts:
        raise click.ClickException("neither rg nor grep on PATH")

    reason_txt = ", ".join(reasons)
    res = None
    for i, cmd in enumerate(attempts):
        res = subprocess.run(cmd, stdin=stdin_arg,
                             capture_output=True, text=True)
        if res.returncode != 2:
            click.echo(f"# rmx grep delegated to {Path(cmd[0]).name} "
                       f"({reason_txt})", err=True)
            break
        # exit 2 = usage error for both tools; try the next dialect.
        if i == len(attempts) - 1:
            _sys.stderr.write(res.stderr)
            raise SystemExit(2)
    assert res is not None
    if res.stdout:
        _sys.stdout.write(res.stdout)
    if res.stderr and res.returncode not in (0, 1):
        _sys.stderr.write(res.stderr)

    # The delegate TEACHES NOTHING (ch-bsd r6 #s-1, user-approved 2026-10-07).
    # Its output is whatever shape the user's flags asked for, and every guard
    # tried here keyed on flag spellings rather than the shape: a default
    # `--include` grep taught rg's padded `f.yml:  7:` as line 7 of a 3-line
    # file, `-m 5` taught the concept `query/5`, and both rows are protected,
    # so prune never reclaims them. Grep is observed, not answered; plan-16
    # task 16.5 deletes this branch and the learner (16.1) owns teaching.
    raise SystemExit(res.returncode)


def _index_may_answer(paths: list) -> bool:
    """May the INDEX answer this invocation, or must the files be read?

    `grep PAT file` names its corpus, and grep's contract is to read it. The
    index holds learned `query/PAT` evidence, which is a DIFFERENT set: it is
    whatever past lookups happened to teach, duplicated once per learning run,
    rendered as `path:line  [mentions]  query/PAT`. Measured on a 500-match
    file against a store that had learned the pattern: 1000 rows, each line up
    to 3x, covering ~100 of the 500 lines (bug-058). That is the real cause of
    "line numbers that did not correspond to the file".

    So the index answers exploration (`rmx grep PATTERN`, no paths) and never a
    drop-in read. Learning still happens either way — the hits are brokered to
    the daemon after the real tool answers.
    """
    return not paths


def _floor_answered_by(paths) -> str:
    """WHICH kind of tool-floor read this is, for the telemetry row.

    `floor` means the index was ELIGIBLE and had nothing — the event the
    grep→graph learning loop exists to prevent, and the only bucket whose rate
    learning can move. `dropin` means paths were named, so `_index_may_answer`
    was false and the real tool answered BY CONTRACT; counting that as a miss
    would make the loop look dead precisely where it is behaving correctly.

    Decided here, once, because `_grep_rg_fallback` is shared by the replica and
    daemon read paths and four defects in this file came from resolving a rule
    per path instead (bug-058/059/060, and `_resolve_output_shape` next door is
    the fix for exactly that shape)."""
    return "dropin" if paths else "floor"


def _resolve_output_shape(gf: dict, paths: list) -> dict:
    """THE output shape of a drop-in read, decided ONCE for every render path.

    Four defects came from deciding it per path instead: bug-058 (truncation and
    the `-c` prefix), bug-059 (the same `-c` prefix surviving in a second copy of
    the fallback), bug-060 (`-o` honoured only in `_grep_stdin`). Each was
    correct on the one path its author exercised.

    grep's contract, mirrored here and pinned to real-grep controls in
    tests/test_grep_output_shape.py:
      * the filename prefix appears for 2+ targets or a directory walk, never
        for one named file; `-H` / `-h` override either way.
      * `-n` adds line numbers; without it there are none.
      * `-c` prints a bare count for one target, `file:count` for several.
    """
    multi = (len(paths) != 1) or any(Path(p).is_dir() for p in paths)
    with_filename = gf["with_filename"]
    if with_filename is None:
        with_filename = multi
    return {
        "with_filename": bool(with_filename),
        "line_number": bool(gf["line_number"]),
        "only_matching": bool(gf["only_matching"]),
        "count": bool(gf["count"]),
    }


def argv_order_index(paths: list) -> "tuple[list, dict]":
    """`([(argv_index, spelling, is_file)], {})` — the argument list, as given.

    grep's contract for named paths is ARGUMENT order: it processes argv
    left to right, and for a directory argument under `-r` it walks that
    directory in its OWN order, grouped. `rg`'s fan-out is completion order,
    nondeterministic, so the divergence reproduces only sometimes — ch-bsd r1
    #b-2 measured it at 0/40 argv-order holds with 4+ files.

    NO `Path.resolve()` (ch-bsd r2 #b-2). Resolving looked like the obvious
    identity and was wrong three ways at once: a symlink and its target
    collapsed into ONE `-c` row carrying the SUMMED count, a directory
    argument seeded a fabricated `.:0`, and a nonexistent argument seeded
    `nosuch.txt:0` where grep errors to stderr and exits 2. grep echoes a path
    exactly as given, so the SPELLING is the identity and `os.path.normpath`
    is as much normalisation as is safe.
    """
    out: list = []
    for i, p_ in enumerate(paths or []):
        sp = str(p_)
        try:
            is_file = Path(sp).is_file()
        except (OSError, ValueError):
            is_file = False
        out.append((i, sp, is_file))
    # Second element kept for callers that still unpack a pair; the spelling
    # IS the display form now, so no separate map is needed.
    return out, {}


def argv_rank(emitted_path: str, argv: list) -> int:
    """Which ARGUMENT produced this output path.

    An exact spelling match (a named file) wins; otherwise the LONGEST
    directory argument that is a prefix, so `rmx grep -rn PAT a_dir b.txt`
    ranks a_dir's walked files before b.txt. Unmatched sorts last.
    """
    import os as _os

    if not argv:
        return 0
    # The RAW spelling first (ch-bsd r3 #b-4): `f0.txt ./f0.txt` are two
    # arguments, and `normpath` folds both to `f0.txt`, so every row ranked
    # with the first and the second argument's rows came out ahead of their
    # turn.
    for i, sp, _is_file in argv:
        if emitted_path == sp:
            return i
    em = _os.path.normpath(emitted_path)
    best = len(argv)
    best_len = -1
    for i, sp, _is_file in argv:
        spn = _os.path.normpath(sp)
        if em == spn:
            return i
        if spn not in (".", "") and em.startswith(spn + _os.sep):
            if len(spn) > best_len:
                best, best_len = i, len(spn)
        elif spn in (".", "") and best_len < 0:
            best, best_len = i, 0
    return best


def order_triples_by_argv(triples: list, argv: list) -> list:
    """`(file, line, text)` triples grouped by ARGUMENT order.

    STABLE, and keyed on the argument index ALONE (ch-bsd r2 #b-1). The first
    cut sorted on `(rank, line)`, and the carve-out was `if not order` — but
    `rmx grep -rn PAT .` NAMES the directory, so the order was non-empty with
    one entry, every walked file tied at that rank, and the tiebreak became the
    LINE NUMBER. That interleaved a walk's files:

        grep -rn        rmx 0.76.0        the first remedy
        f0:1 f0:3       f2:1 f2:3         f2:1 f0:1 f1:1
        f1:1 f1:3       f0:1 f0:3         f2:3 f0:3 f1:3
          grouped         grouped           INTERLEAVED

    Grouping is something no grep has ever broken, and it is the form every
    rewritten bare grep takes — strictly worse than the build it replaced.
    A stable sort on the rank alone keeps the tool's own order WITHIN an
    argument (so a walk is untouched) while still honouring argument order
    ACROSS arguments. Lines within a file arrive in order from the tool, so
    they need no key of their own.
    """
    if not argv:
        return list(triples)
    return sorted(triples, key=lambda tr: argv_rank(tr[0], argv))


def argv_count_rows(argv: list) -> list:
    """The `-c` rows grep prints, zeros included, in argv order.

    A named FILE is one row. A DIRECTORY is one row per file its walk reaches
    (ch-bsd r3 #b-4): `grep -rc zzz sub` prints `sub/s1.txt:0` and
    `sub/s2.txt:0`, and before this the dir produced nothing, so the
    nothing-matched branch fell back to a bare `0` in a filename-shaped
    answer. Within a directory the order is the sorted walk — grep's own walk
    order is the filesystem's, which no tool reproduces (accepted at r2).

    A missing argument gets no row (ch-bsd r2 #b-2): grep errors on it and
    exits 2, and fabricating `nosuch.txt:0` claims it read a file it could
    not open.
    """
    out: list = []
    for _i, sp, is_file in argv:
        if is_file:
            out.append(sp)
        elif Path(sp).is_dir():
            out.extend(_walk_files(sp))
    return out


def _walk_files(sp: str) -> list:
    """The files a recursive grep of directory `sp` reads, spelled the way the
    tool spells them (`sp/rel`). `rg --files` when rg is the floor, so the
    universe matches the walk that produced the counts (same ignore rules);
    `os.walk` otherwise, matching `grep -r`, which ignores nothing."""
    import os as _os
    import shutil
    import subprocess

    rg = shutil.which("rg")
    if rg:
        res = subprocess.run([rg, "--files", "--sort", "path", sp],
                             capture_output=True, text=True)
        if res.returncode not in (0, 1):
            raise click.ClickException(
                f"rg --files {sp} failed: {res.stderr.strip()}")
        return res.stdout.splitlines()
    found = []
    for dirpath, dirnames, filenames in _os.walk(sp):
        dirnames.sort()
        found.extend(_os.path.join(dirpath, f) for f in sorted(filenames))
    return found


def _grep_rg_fallback(*, pattern, regex, gf, limit, paths, _tlog, project_root,
                      learn_broker=None):
    """Run `rg` then `grep -rn` as a fallback when the index returns
    zero rows. Extracted from `_grep_run` so the replica-read path can
    reuse it without re-implementing the rg/grep arg construction.

    `learn_broker(hits)` — hits as [{file, line}] — is called best-effort
    with the parsed fallback matches so the replica read path can still
    teach the graph through the daemon writer (reads stay lock-free, the
    learn is a fire-and-forget RPC)."""
    import shutil
    import subprocess

    targets = [str(p) for p in paths] if paths else [str(project_root)]
    shape = _resolve_output_shape(gf, list(paths))
    # Labelled BEFORE the exec, so an exit raised mid-read (grep's no-match
    # SystemExit, a closed consumer) still records what was answering.
    _tlog.answered_by = _floor_answered_by(paths)
    tool = shutil.which("rg")
    if tool:
        # grep's case rule: case-SENSITIVE unless `-i`. No flag used to map to
        # rg's smart-case `-S`, so `rmx grep error e.txt` matched `ERROR here`
        # and exited 0 where grep exits 1 — on the path every rewritten bare
        # grep with a named file takes (ch-bsd r3 #b-2). The index read is
        # case-sensitive since bug-073; the floor beneath it now agrees.
        case_flag = "-i" if gf["ignore_case"] is True else "-s"
        # ALWAYS -nH. The tool's output is the CANONICAL `file:line:text` this
        # function parses — for the learn broker AND for reshaping below. The
        # caller's shape is applied at render time; asking the TOOL for a
        # different layout is what produced the prefix nobody could switch off
        # (`-c` handed through gave `file:1`, bug-059).
        cmd = ["rg", "-nH", case_flag, "--no-heading"]
        if gf["word"]:
            cmd.append("-w")
        if gf["invert"]:
            cmd.append("-v")
        if shape["only_matching"] and not shape["count"]:
            # The TOOL decides what a match is; with -nH it still emits
            # `file:line:match`, so learning keeps full fidelity (bug-060).
            cmd.append("-o")
        if gf["files_only"]:
            cmd.append("-l")
        if gf["files_without_match"]:
            cmd.append("--files-without-match")
        if not regex:
            # bug-063: `-F` was parsed, resolved into `regex=False` above, and
            # then DROPPED here — rg is regex-by-default, so a literal with a
            # metacharacter matched lines grep rejects entirely
            # (`-F 'alpha|beta'` returned 2 rows and exit 0 against grep's 0
            # rows and exit 1, which inverts `if cmd | grep -F ...`). The grep
            # branch below always said `E if regex else F`; only this branch
            # had a default instead of a decision.
            cmd.append("-F")
        cmd += ["--regexp", pattern] + targets
    else:
        tool = shutil.which("grep")
        if not tool:
            raise click.ClickException(
                "no indexed match and neither rg nor grep on PATH"
            )
        # `rHn` unconditionally, same canonical-form reason. NOTE `r` is itself
        # a prefix-forcer on BSD grep: `grep -rciF PAT file` prints `file:1` even
        # with the H removed, so bug-059 was never fixable by dropping `-H`.
        g_letters = "rHn"
        if gf["ignore_case"] is True:        # grep's own rule; see rg above
            g_letters += "i"
        if gf["word"]:
            g_letters += "w"
        if gf["invert"]:
            g_letters += "v"
        if shape["only_matching"] and not shape["count"]:
            g_letters += "o"
        if gf["files_only"]:
            g_letters += "l"
        if gf["files_without_match"]:
            g_letters += "L"
        g_letters += "E" if regex else "F"
        cmd = [tool, f"-{g_letters}", pattern] + targets
    res = subprocess.run(cmd, capture_output=True, text=True)
    # The TOOL's errors are the caller's errors (ch-bsd r3 #m-4). Both rg and
    # grep exit 2 on an error (a missing or unreadable path) — even when other
    # operands matched — and this function read neither `res.stderr` nor the
    # code, so a missing file printed "no matches" and exited 1: absent and
    # zero could not be told apart. The message goes to stderr verbatim; the
    # exit status is 2 on every branch below.
    tool_error = res.returncode == 2
    if tool_error and res.stderr.strip():
        click.echo(res.stderr.rstrip("\n"), err=True)

    def _banner() -> None:
        """Provenance: ONE stderr line, from ONE place.

        `tests/test_grep_output_shape.py::test_the_fallback_renderer_exists_exactly_once`
        counts this literal, and it caught the `-l`/`-L` fix pasting a second
        copy. That guard exists because `_grep_run` once carried an inlined
        duplicate of this whole function and bug-058 was then fixed in one copy
        and missed in the other.
        """
        click.echo(f"# rmx grep fallback via "
                   f"{'rg' if tool.endswith('/rg') else 'grep'}", err=True)

    # ARGUMENT ORDER, once, for every output shape (ch-bsd r1 #b-2).
    #
    # bug-063/064 diagnosed the general cause — "the tool emits
    # fan-out/completion order" — and then fixed `-l`/`-L` only. On the
    # deployed build `rmx grep -n alpha b.txt a.txt` still returned a.txt's
    # rows where grep returns b.txt's, and `-c` was wrong in two ways at once.
    # A directory walk keeps the tool's own order: re-sorting a walk would
    # invent an order grep does not promise either.
    # The argument list, as given — no resolve() (r2 #b-2).
    argv_list, _ = argv_order_index(paths)

    if gf["files_only"] or gf["files_without_match"]:
        # bug-064. `-l`/`-L` are handled HERE, before the empty-output branch
        # below, because that branch gets BOTH of their answers wrong:
        #
        #   * ORDER. The tool's output is fan-out/completion order, so
        #     `-l alpha a.txt b.txt` came back `b.txt, a.txt` and
        #     `grep -l X *.py | head -1` picked an arbitrary file.
        #   * EXIT STATUS. grep's status reflects whether a line was SELECTED,
        #     not whether filenames were printed. `-L zzz a.txt b.txt` prints
        #     both files and exits 1 (nothing matched); `-L alpha a.txt` prints
        #     NOTHING and exits 0 (a line matched). Falling through to the
        #     empty-output branch inverted the second case too, which is the
        #     half the row did not name.
        listed = [l for l in res.stdout.splitlines() if l.strip()]
        if argv_list:
            # Stable, rank ONLY — same rule as the line branch (r2 #b-1).
            listed.sort(key=lambda line: argv_rank(line, argv_list))

        if gf["files_without_match"]:
            # The `-L` list cannot say whether anything matched — it is the
            # complement. Ask the tool the other question; one extra exec, and
            # only on this flag.
            probe = list(cmd)
            if "--files-without-match" in probe:
                probe[probe.index("--files-without-match")] = "-l"
            else:
                probe = [c.replace("L", "l") if c.startswith("-") and "L" in c
                         else c for c in probe]
            pr = subprocess.run(probe, capture_output=True, text=True)
            matched_any = bool(pr.stdout.strip())
        else:
            matched_any = bool(listed)

        _tlog.cardinality = len(listed)
        if listed:
            _banner()
            for line in listed:
                click.echo(line)
        if not matched_any:
            if not listed and not tool_error:
                click.echo("rmx grep: no matches", err=True)
            raise SystemExit(2 if tool_error else 1)
        return

    if not res.stdout.strip():
        _tlog.cardinality = 0
        if shape["count"]:
            # `grep -c` prints a row per NAMED FILE even when nothing matched,
            # and exits 1. ch-bsd r2 #b-3: the zero-seeding lived in the
            # some-matched branch below, so `-c zzz f0 f1` printed NOTHING
            # where grep prints `f0.txt:0` and `f1.txt:0`, and `-hc` printed a
            # single `0` where grep prints one per file. Third sibling-branch
            # miss in one remedy, in the function whose own comment below
            # already warns that this branch gets the answers wrong.
            named = argv_count_rows(argv_list)
            if named and shape["with_filename"]:
                for sp in named:
                    click.echo(f"{sp}:0")
            elif named:
                for _sp in named:
                    click.echo("0")
            elif not argv_list:
                # No paths at all — the project-root exploration read: one
                # number, so `n=$(rmx grep -c …)` is still a number.
                click.echo("0")
            # Paths were named and none of them yields a row (a missing file,
            # an empty dir): print NOTHING. A bare `0` there was r3 #b-4 —
            # `-rc zzz sub` and `-c zzz sub nosuch.txt` answered `0`, a
            # number grep never prints for a filename-shaped read.
        # grep semantics: silent stdout, exit 1 — or 2 if the tool errored,
        # whose own message is already on stderr. The note goes to stderr so
        # a tty user still learns why nothing printed.
        if not tool_error:
            click.echo("rmx grep: no matches", err=True)
        raise SystemExit(2 if tool_error else 1)
    # Provenance is one stderr line, not a per-line stdout tag: tagging every
    # hit broke file:line copy-paste and any consumer parsing grep format.
    _banner()
    prefix = ""
    shown = 0
    produced = res.stdout.splitlines()

    # `grep PAT file` is a DROP-IN invocation and grep returns every match. The
    # default cap exists for index-style exploration, never for a file read:
    # a peer session piped a 391-line SQL file to `tail -5` and got lines
    # 101-105, because output stopped at the cap with exit 0 and nothing on
    # stderr. A short read that looks successful is the worst failure shape
    # this project has (bug-058).
    effective_limit = limit          # already resolved by the caller; None = uncapped

    def _emit(rows: list) -> int:
        n = 0
        for raw in rows:
            if effective_limit is not None and n >= effective_limit:
                break
            click.echo(prefix + raw)
            n += 1
        if effective_limit is not None and len(rows) > n:
            # Never silent: say what was withheld and how to get it.
            click.echo(
                f"# rmx grep: TRUNCATED — showing {n} of {len(rows)} matches "
                f"({len(rows) - n} withheld); pass --limit 0 for all",
                err=True)
        return n

    # Canonical `file:line:text` -> triples. ONE parse feeds both the render and
    # the learn broker, so a reshaped view can never cost the graph a hit.
    triples: list[tuple] = []
    for raw in produced:
        parts = raw.split(":", 2)
        if len(parts) >= 3:
            try:
                triples.append((parts[0], int(parts[1]), parts[2]))
            except ValueError:
                pass
    # The LEARNED copy is absolute (ch-bsd r3 #s-6): the tool printed the argv
    # spelling, often cwd-relative, and the learned row was later verified
    # against whatever cwd the reader had. This is the one place that knows the
    # cwd the tool ran in. `normpath`, not `resolve` — the spelling is the
    # identity, and a symlink is not its target. The DISPLAY keeps grep's
    # spelling; only what the graph stores changes.
    # The cwd through the shared reader (bug-212 r1 a6, 2026-11-13): census item -- unreachable
    # from the CLI in a vanished cwd (`_root()` reads it first), but no cwd read stays raw.
    import os as _os
    _here = str(_cwd())
    fb_hits = [{"file": _os.path.normpath(_os.path.join(_here, f)), "line": n}
               for f, n, _ in triples]

    def _shaped(f: str, n: int, text: str) -> str:
        out = f"{f}:" if shape["with_filename"] else ""
        if shape["line_number"]:
            out += f"{n}:"
        return out + text

    # The same argument-order rule the `-l` branch above applies (#b-2).
    triples = order_triples_by_argv(triples, argv_list)

    if shape["count"]:
        counts: dict = {}
        # A row for EVERY named FILE, zeros included, in argv order. Keyed on
        # the argv SPELLING, never a resolved path: resolving collapsed a
        # symlink and its target into one row carrying the SUMMED count, and
        # fabricated `.:0` for a directory and `nosuch.txt:0` for a missing
        # file (r2 #b-2).
        for sp in argv_count_rows(argv_list):
            counts.setdefault(sp, 0)
        for f, _n, _t in triples:
            counts[f] = counts.get(f, 0) + 1
        rendered = [f"{f}:{c}" if shape["with_filename"] else str(c)
                    for f, c in counts.items()]
    else:
        rendered = [_shaped(f, n, t) for f, n, t in triples]

    _emit(rendered)
    _tlog.cardinality = len(fb_hits)
    if learn_broker is not None and fb_hits:
        try:
            learn_broker(fb_hits)
        except Exception as e:  # noqa: BLE001 — named, never mute
            # Was a bare `pass` on a memory path (CLAUDE.md#no-silent-
            # failures; found beside ch-bsd r3 #m-4). Stderr, never stdout.
            click.echo(f"# rmx: learn failed ({type(e).__name__}) — the graph "
                       f"did not record {len(fb_hits)} hit(s) for {pattern!r}",
                       err=True)
    if tool_error:
        raise SystemExit(2)


def _grep_index_notes(stats: dict, limit) -> None:
    """Say on STDERR what the index answer left out. stdout stays grep bytes.

    `capped` (ch-bsd r3 #b-1): the verified answer had more rows than
    `--limit`. Before this an index read said nothing when the cap bit, so 13
    of 96 read exactly like 13 of 13 — bug-058's shape. `unreadable` (#s-6):
    rows whose file could not be read were dropped by verification; the count
    was computed and no caller printed it.
    """
    if stats.get("capped"):
        click.echo(f"rmx grep: index answer capped at --limit {limit} "
                   "(pass --limit 0 for every row)", err=True)
    n = int(stats.get("unreadable", 0) or 0)
    if n:
        click.echo(f"rmx grep: {n} index row(s) dropped — their file could "
                   "not be read", err=True)


def _grep_run_direct(s, pattern, effective_pattern, regex,
                     linkage, kind, limit, fallback, learn, gf, paths, _tlog):
    """Read-only path: no daemon, no _store_lock. Mirrors the SQL the
    daemon's `_op_grep_indexed` runs but against the replica reader
    slot. Learning still works: the READ never touches the writer, but a
    fallback hit is brokered to the daemon's `learn_from_grep` op as a
    fire-and-forget write — the replica default no longer means the graph
    learns nothing (which made the always-on learning grep a no-op)."""
    rows: list[dict] = []
    stats: dict = {}
    # Drop-in read: the named files are the corpus, not the learned index.
    # SIBLING of the same rule in `_grep_run` — this is the REPLICA path and
    # therefore the DEFAULT one, which is why an earlier version of this fix
    # that touched only `_grep_run` changed nothing in practice.
    skip_index = not _index_may_answer(paths)
    if not skip_index:
        # `Store.grep_evidence` — the SAME read the daemon op and the direct
        # branch use. This is the DEFAULT path, which is why an earlier fix
        # that touched only `_grep_run` changed nothing in practice.
        rows = s.grep_evidence(effective_pattern, regex=regex, linkage=linkage,
                               kind=kind, limit=limit,
                               # `ILIKE` cannot honour case (bug-073); the row
                               # verification does, and `-i` must keep the
                               # case-insensitive rows it would otherwise drop.
                               ignore_case=gf.get("ignore_case") is True,
                               verify_stats=stats,
                               word=bool(gf.get("word")))

    if paths:
        rows = _filter_rows_by_paths(rows, paths)

    if rows:
        _tlog.cardinality = len(rows)
        _tlog.answered_by = "index"
        _render_grep_rows(rows, gf, limit, source_tag="idx-replica")
        _grep_index_notes(stats, limit)
        return

    if not fallback:
        _tlog.cardinality = 0
        _tlog.answered_by = "none"
        click.echo("rmx grep: no indexed matches", err=True)
        raise SystemExit(1)

    # Replica path: reads stay on the replica, the learn write is
    # brokered to the daemon (best-effort, short timeout, swallowed).
    broker: Callable[[list], None] | None = None
    if learn:
        from refmatrix import daemon as _dmod
        _r = _root()

        def _send_learn(hits):
            _broker_learn_from_grep(_r, pattern, hits)

        broker = _send_learn

    _grep_rg_fallback(
        pattern=pattern, regex=regex, gf=gf, limit=limit,
        paths=paths, _tlog=_tlog, project_root=_cwd(),
        learn_broker=broker,
    )


def _grep_run(s, root, daemon_mod, pattern, effective_pattern, regex,
              linkage, kind, limit, fallback, learn, gf, paths, _tlog):
    rows: list[dict] = []
    stats: dict = {}
    if not _index_may_answer(paths):
        rows = []                     # drop-in read: the FILE is the corpus
    elif daemon_mod.ping(root):
        resp = daemon_mod.call(root, "grep_indexed", {
            "pattern": effective_pattern, "regex": regex,
            "linkage": linkage, "kind": kind, "limit": limit,
            # The third caller of `grep_evidence`, and the one bug-073's fix
            # missed: without this the daemon path matched case-sensitively
            # under `-i` and fell to the floor (ch-bsd r3 #b-2).
            "ignore_case": gf.get("ignore_case") is True,
            "word": bool(gf.get("word")),          # -w, ch-bsd r3 #s-7
        }, timeout=60.0)
        if not resp.get("ok"):
            raise click.ClickException(resp.get("error", "daemon error"))
        result = resp["result"]
        rows = result["rows"]
        stats = {"capped": bool(result.get("capped")),
                 "unreadable": int(result.get("unreadable", 0))}
    else:
        # Direct path: only used when daemon is down. Same read as the daemon
        # op and the replica path — `Store.grep_evidence` is the ONE
        # implementation. This branch used to carry its own copy of the SQL
        # (with `~` where the daemon used `regexp_matches`), which is how
        # bug-067 would have needed fixing in three places.
        rows = s.grep_evidence(effective_pattern, regex=regex, linkage=linkage,
                               kind=kind, limit=limit,
                               # `ILIKE` cannot honour case (bug-073); the row
                               # verification does, and `-i` must keep the
                               # case-insensitive rows it would otherwise drop.
                               ignore_case=gf.get("ignore_case") is True,
                               verify_stats=stats,
                               word=bool(gf.get("word")))

    # PATHS filter: drop rows whose entity path is outside the given targets.
    if paths:
        rows = _filter_rows_by_paths(rows, paths)

    if rows:
        _tlog.cardinality = len(rows)
        _tlog.answered_by = "index"
        _render_grep_rows(rows, gf, limit, source_tag="idx")
        _grep_index_notes(stats, limit)
        return

    if not fallback:
        _tlog.cardinality = 0
        # Eligible, empty, and no floor permitted: NOTHING answered. Distinct
        # from `floor` — counting it there would credit the tool with a read it
        # never did.
        _tlog.answered_by = "none"
        click.echo("rmx grep: no indexed matches", err=True)
        raise SystemExit(1)

    # ONE fallback implementation. This block used to be an inlined copy of
    # `_grep_rg_fallback` — whose docstring already said it was "extracted from
    # `_grep_run`", because the extraction happened and the original was never
    # deleted. bug-058 then patched BOTH copies rather than removing one (its own
    # comment called them "SIBLING" blocks "fixed together"), so `-c` was fixed
    # twice and `-o` was missed twice. Duplicating a renderer means every future
    # flag rule has to be written twice, and will not be.
    def _report_learned(hits: list) -> None:
        # The one real difference on this path: it WANTS the learn result so it
        # can report what was learned. Bounded (bug-049).
        r = _broker_learn_from_grep(root, pattern, hits, want_result=True)
        if r:
            click.echo(
                f"# rmx learned: concept '{r['concept']}' "
                f"({r['added']} file(s)) — future searches hit the index",
                err=True)

    _grep_rg_fallback(
        pattern=pattern, regex=regex, gf=gf, limit=limit, paths=paths,
        _tlog=_tlog, project_root=root.parent,
        learn_broker=_report_learned if learn else None,
    )


# ---- derive: what built this graph, and what each derive changed ----------


# The keys worth showing first; the rest follow in sorted order so a new count
# key cannot go unrendered (an un-rendered number is an un-read number).
_DERIVE_COUNT_ORDER = ("entities", "concepts", "links", "evidence",
                       "memory_content", "tracked_files", "pagerank",
                       "bitmap_fragments")

# GRAPH CONTENT vs MATERIALIZED CACHE, and the split was found by measuring
# rather than designed. Task 15.3's acceptance said a no-op derive must diff to
# all zeros; the first run of that test showed graph counts identical and
# `bitmap_fragments` 0 -> 3, because the first pass had not flushed fragments
# yet. That is a real difference and hiding it would have been a lie, but
# calling it "the derive changed something" buries the question people ask —
# did the GRAPH move? So both are reported and only the first decides the
# verdict, with the cache delta shown beside it.
_DERIVE_CACHE_KEYS = frozenset({"bitmap_fragments", "pagerank"})


def _derive_count_keys(*rows: dict) -> list:
    seen = {k for r in rows for k in (r or {}) if k != "by_kind"}
    ordered = [k for k in _DERIVE_COUNT_ORDER if k in seen]
    return ordered + sorted(seen - set(ordered))


def _derive_delta(new: dict, old: "dict | None") -> "dict | None":
    """Counts that MOVED between two derives, or None when there is no
    predecessor. `{}` means compared-and-identical, which is a different
    answer from "nothing to compare" and must not render the same."""
    if old is None:
        return None
    out = {}
    for k in _derive_count_keys(new, old):
        a, b = old.get(k), new.get(k)
        if isinstance(a, int) and isinstance(b, int) and a != b:
            out[k] = (a, b)
    return out


def _derive_history_rows(pass_name, limit):
    """History via the daemon when one is up, else a direct read-only open.

    Same routing every read surface uses: the daemon owns the writer, so a CLI
    read must not open the active slot while it might.
    """
    from refmatrix import daemon as daemon_mod
    root = _root()
    if daemon_mod.ping(root):
        try:
            resp = daemon_mod.call(root, "derive_history",
                                   {"pass_name": pass_name, "limit": limit},
                                   timeout=5.0, retries=0)
            if resp.get("ok"):
                return resp["result"]["rows"]
            # An older daemon has no such op. Not an error for a read: fall
            # through to the replica, which is lock-free.
        except Exception as exc:    # noqa: BLE001 — named, then degraded
            # BUSY IS NOT ABSENT, and a read must not die of it. A daemon that
            # answers `ping` can still be holding the writer, and the first cut
            # of this command let the TimeoutError out — `rmx derive status`
            # crashed with a traceback against the live store while every test
            # passed, because the tests stub `ping` to False
            # (feedback_green_tests_are_not_a_working_command).
            _say_degraded_read(exc, op="derive_history", root=root)
    s = _reader_store() or _store()
    return s.derive_history(pass_name=pass_name, limit=limit)


@main.group("derive")
def derive_cmd():
    """What built this graph, and what each derive changed.

    `derive_stamps` says which code is behind the CURRENT graph; the history
    says what each derive produced, so a change has a measurable effect instead
    of an opinion. bug-039's own impact figures came from a harness that no
    longer runs.
    """


@derive_cmd.command("denotes")
def derive_denotes_cmd():
    """Link path-less concepts to the doc/memory whose id they name (`denotes`).

    A bare `[[doc-id]]` citation written before bug-216's fix bound a same-named
    concept instead of the doc; this derive gives every such concept (and its
    spelling variants) a `denotes` edge to the doc, which the graph walks cross
    at no cost. Idempotent; needs the daemon. Partition: `rmx -p NAME derive
    denotes` (default: the daemon's bound partition).
    """
    # bug-216 R14 (2026-11-13): a thin adapter over the `rmx_derive_denotes`
    # verb. Daemon down is an ERROR, not an in-process fallback: the derive
    # writes links, and a write goes through the daemon.
    from refmatrix import verbs as _verbs
    try:
        res = _verbs.derive_denotes(
            _root(), partition=_partition_override or os.environ.get("RMX_PARTITION") or None)
    except _verbs.VerbError as e:
        raise click.ClickException(f"derive denotes: {e} — start it with `rmx daemon start`"
                                   if isinstance(e, _verbs.VerbAbsentError) else
                                   f"derive denotes: {e}")
    click.echo(" ".join(f"{k}={res.get(k)}"
                        for k in ("added", "concepts", "targets", "multi_target")
                        if k in res)
               + (f" partition={res['partition']}" if res.get("partition") else ""))


@derive_cmd.command("log")
@click.option("--pass", "pass_name", default=None, help="One pass only.")
@click.option("--limit", default=20, type=int, help="Rows (newest first).")
@click.option("--json", "as_json", is_flag=True, help="Machine-readable.")
def derive_log(pass_name, limit, as_json):
    """Recorded derives, newest first, with the delta against the previous one."""
    import json as _json
    rows = _derive_history_rows(pass_name, limit)
    if as_json:
        click.echo(_json.dumps(rows, indent=2, sort_keys=True))
        return
    if not rows:
        # Never an empty table: a caller cannot tell silence from breakage,
        # which is bug-058's shape.
        console.print("no derive history yet — the first derive after 0.74.x "
                      "records one (`rmx reingest --force`)")
        return
    # Oldest-first within each pass so a row's predecessor is the previous
    # ROW OF THE SAME PASS, not whatever happened to be logged before it.
    by_pass: dict = {}
    for r in rows:
        by_pass.setdefault(r["pass_name"], []).append(r)
    for name in sorted(by_pass):
        seq = sorted(by_pass[name], key=lambda r: (r["derived_at"], r["id"]))
        prev = None
        console.print(f"\n[bold]{name}[/]")
        for r in seq:
            when = time.strftime("%Y-%m-%d %H:%M",
                                 time.localtime(r["derived_at"]))
            ch = (r.get("code_hash") or "-")
            ch = ch.split(":", 1)[1][:8] if ":" in ch else ch[:8]
            head = (f"  {when}  v{r['version']:<8} code={ch}")
            if r.get("duration_s"):
                head += f"  {float(r['duration_s']):.1f}s"
            if r.get("pruned"):
                head += f"  (evicted {r['pruned']} older row(s))"
            console.print(head)
            counts = r.get("counts") or {}
            if "error" in counts:
                console.print(f"      [yellow]counts unavailable[/]: {counts['error']}")
            else:
                shown = ", ".join(
                    f"{k}={counts.get(k):,}" for k in _derive_count_keys(counts)
                    if isinstance(counts.get(k), int))
                console.print(f"      {shown}")
            delta = _derive_delta(counts, (prev or {}).get("counts") if prev else None)
            if delta is None:
                console.print("      [dim]first recorded derive — nothing to "
                              "compare against[/]")
            elif not delta:
                console.print("      [green]no change[/] from the previous derive")
            else:
                moved = ", ".join(
                    f"{k} {a:,}->{b:,} ({b - a:+,})" for k, (a, b) in delta.items())
                console.print(f"      [cyan]changed[/] {moved}")
            prev = r


@derive_cmd.command("diff")
@click.option("--pass", "pass_name", default="gmd", help="Which pass.")
@click.option("--json", "as_json", is_flag=True, help="Machine-readable.")
def derive_diff(pass_name, as_json):
    """Counts delta between the two most recent derives of one pass."""
    import json as _json
    rows = _derive_history_rows(pass_name, 2)
    if as_json:
        newest = (rows[0] if rows else {}).get("counts") or {}
        older = (rows[1] if len(rows) > 1 else {}).get("counts") or None
        click.echo(_json.dumps(
            {"pass": pass_name, "delta": _derive_delta(newest, older)},
            indent=2, sort_keys=True, default=str))
        return
    if not rows:
        console.print(f"no derive history for `{pass_name}` yet")
        return
    if len(rows) < 2:
        console.print(f"`{pass_name}` has one recorded derive — nothing to "
                      f"compare against yet")
        return
    delta = _derive_delta(rows[0]["counts"], rows[1]["counts"])
    graph = {k: v for k, v in delta.items() if k not in _DERIVE_CACHE_KEYS}
    cache = {k: v for k, v in delta.items() if k in _DERIVE_CACHE_KEYS}
    if not graph:
        # Said out loud: an empty render reads as a broken command.
        console.print(f"[green]no change[/] — the last two `{pass_name}` "
                      f"derives produced identical graph counts")
    else:
        console.print(f"[bold]{pass_name}[/]: what the last derive changed")
        for k, (a, b) in graph.items():
            console.print(f"  {k:18} {a:>10,} -> {b:>10,}   ({b - a:+,})")
    if cache:
        # Not part of the verdict, and not swallowed either: a materialized
        # cache can move while the graph stands still (a first flush), and it
        # can also move because something went wrong.
        moved = ", ".join(f"{k} {a:,}->{b:,} ({b - a:+,})"
                          for k, (a, b) in cache.items())
        console.print(f"  [dim]materialized cache:[/] {moved}")


@derive_cmd.command("unstamp")
@click.argument("pass_name")
def derive_unstamp_cmd(pass_name):
    """Remove PASS's derive stamp from the `-p` partition.

    For a stamp that is WRONG, such as bug-098's `ingest`/`semantic` stamps
    written into a sessions partition no project ingest derives. The history
    of what ran is kept. Exits non-zero when there was nothing to remove or the
    partition does not exist."""
    from refmatrix import daemon as daemon_mod
    root = _root()
    part = _resolve_partition()
    args = {"pass_name": pass_name, "partition": part}
    if daemon_mod.ping(root):
        # retries=0: a WRITE (see `_stamp_derive_pass`).
        resp = daemon_mod.call(root, "derive_unstamp", args, timeout=30.0, retries=0)
        result = resp.get("result") if resp.get("ok") else {
            "ok": False, "error": resp.get("error", "daemon error")}
    else:
        from refmatrix.daemon import _op_derive_unstamp
        with _inproc_daemon(root, _store(write=True)) as d:
            result = _op_derive_unstamp(d, args)
    if not result or result.get("ok") is False:
        raise click.ClickException((result or {}).get("error", "unstamp failed"))
    if not result.get("removed"):
        raise click.ClickException(f"no `{pass_name}` stamp in {part}; nothing removed")
    console.print(f"removed the `{pass_name}` derive stamp from {part} "
                  f"(derive history kept)")


@derive_cmd.command("status")
@click.option("--json", "as_json", is_flag=True, help="Machine-readable.")
def derive_status_cmd(as_json):
    """Which code derived this partition, per pass, and on WHICH axis it is
    behind — version drift and a real code move are different questions."""
    import json as _json
    from refmatrix import daemon as daemon_mod
    root = _root()
    st = None
    if daemon_mod.ping(root):
        try:
            resp = daemon_mod.call(root, "derive_status", {},
                                   timeout=5.0, retries=0)
            if resp.get("ok"):
                st = resp["result"]
        except Exception as exc:    # noqa: BLE001 — named, then degraded
            _say_degraded_read(exc, op="derive_status", root=root)
    if st is None:
        s = _reader_store() or _store()
        st = s.derive_status()
    if as_json:
        click.echo(_json.dumps(st, indent=2, sort_keys=True, default=str))
        return
    running = st.get("running_version") or "?"
    console.print(f"running {running}")
    passes = st.get("passes") or []
    missing = st.get("missing_passes") or []
    if not passes:
        console.print("  [yellow]no pass has stamped this partition[/] — "
                      "whether the graph matches the running code is UNKNOWN; "
                      "re-derive to know")
        if missing:
            console.print(f"  expected here ({st.get('partition_kind')} "
                          f"partition): {', '.join(missing)}")
        return
    for r in passes:
        mods = ", ".join(r.get("modules") or []) or "-"
        if r.get("code_unknown"):
            axis = ("[yellow]code UNKNOWN[/] (stamped under an older identity "
                    "scheme; re-derive to know)")
        elif r.get("behind_code"):
            axis = "[red]code MOVED[/] since this derive"
        else:
            axis = "[green]code unchanged[/]"
        drift = ("" if r["version"] == running
                 else f"  [yellow]version drift[/] {r['version']} -> {running}")
        console.print(f"  {r['pass_name']:<10} v{r['version']:<8} {axis}{drift}")
        console.print(f"     covers: {mods}")
    # The passes that produced NOTHING to show above (task 15.4). Printed after
    # the rows, because a reader who sees three green lines and no fourth has
    # no way to know a fourth was expected — that absence is the whole finding.
    for name in missing:
        console.print(f"  [yellow]{name:<10} never stamped[/] — this "
                      f"{st.get('partition_kind')} partition is expected to "
                      f"run it; nothing is known about what it derived")
    if st.get("reason"):
        console.print(f"  {st['reason']}")


# ---- the learning toggle --------------------------------------------------


@main.group("learn", invoke_without_command=True)
@click.pass_context
def learn_cmd(ctx):
    """Turn the grep->graph learning loop off or on, and say what decided it.

    `rmx grep --no-learn` governs ONE invocation. This governs the machine: the
    daemon drains the learn queue on its own tick, and the PreToolUse rewrite
    hook spawns `rmx grep` itself, so neither ever sees a shell flag. The state
    is a marker file (`learn.off`) precisely so the hook can read it with a
    file test and a CLI with a dead daemon can read it at all.
    """
    if ctx.invoked_subcommand is None:
        ctx.invoke(learn_status)


@learn_cmd.command("status")
def learn_status():
    """Print the effective state AND which rule decided it."""
    from refmatrix import learn_switch as _ls
    root = _root()
    d = _ls.decision(root)
    state = "[green]ON[/]" if d.enabled else "[red]OFF[/]"
    console.print(f"learning {state}  (rule: {d.rule})")
    if getattr(d, "marker_error", None):
        # #m-3: the fall-through lands on ON, so an unreadable marker must not
        # be the quiet half of this surface.
        console.print(f"[red]marker UNREADABLE[/] {d.marker_error} — learning "
                      f"is ON because the marker could not be read, not "
                      f"because it is absent")
    if d.rejected_env is not None:
        # The operator's typo, shown rather than absorbed: a value that is
        # neither on nor off must not read as either answer.
        console.print(
            f"[yellow]rejected[/] {_ls.ENV_VAR}={d.rejected_env!r} — not one of "
            f"on/off/1/0/true/false/yes/no; it was ignored")
    sm, gm = _ls.store_marker(root), _ls.global_marker()
    # `marker_state`, not `exists()` (bug-080): `exists()` says False for a
    # marker it could not read, which printed "-" one line below the
    # marker_error saying the opposite.
    for label, m in (("store ", sm), ("global", gm)):
        st = _ls.marker_state(m)
        shown = {"present": "present", "absent": "-"}.get(st, "[red]UNREADABLE[/]")
        console.print(f"  {label} marker: {m}  {shown}", soft_wrap=True)
    # The hook copies (rewriter, rmxgrep, rmxrg) cannot print — they report an
    # unreadable marker to this log instead. Shown here so it is read.
    log = _ls.switch_log()
    try:
        reports = log.read_text().splitlines() if log.exists() else []
    except OSError as e:
        reports = [f"0 (could not read {log}: {type(e).__name__})"]
    # The last 24 h only, with a readable time (ch-bsd r4 MEH): the log is
    # append-only, and a report from last month is not today's state.
    import time as _time
    recent = []
    malformed = 0
    for line in reports:
        head, _, rest = line.partition(" ")
        try:
            ts = float(head)
        except ValueError:
            malformed += 1          # counted and said, never skipped silently
            continue
        if ts == 0 or _time.time() - ts < 86400:
            recent.append((ts, rest))
    if malformed:
        console.print(f"[yellow]hook reports[/] {malformed} malformed line(s) "
                      f"in {log}", soft_wrap=True)
    if recent:
        ts, rest = recent[-1]
        when = _time.strftime("%Y-%m-%d %H:%M", _time.localtime(ts)) if ts else "?"
        console.print(f"[yellow]hook reports (24 h)[/] {len(recent)} in {log}; "
                      f"latest {when}: {rest}", soft_wrap=True)
    if not d.enabled:
        from refmatrix import learn_queue as _lq
        console.print(f"  queued teach records: {_lq.pending_lines(root)} "
                      f"(kept, not dropped — they apply when learning is on)")


def _set_learning(on: bool, is_global: bool) -> None:
    from refmatrix import learn_switch as _ls
    root = _root()
    scope = "global" if is_global else "store"
    marker = _ls.set_enabled(root, on, scope=scope)
    word = "on" if on else "off"
    console.print(f"learning {word} for the {scope} scope ({marker})")
    # The scopes are independent, so turning it on here can leave it off
    # overall. Saying the effective state prevents "I turned it on and nothing
    # learned" (the shape of feedback_check_the_sibling_condition).
    d = _ls.decision(root)
    if d.enabled is not on:
        console.print(f"[yellow]note[/] effective state is still "
                      f"{'ON' if d.enabled else 'OFF'} (rule: {d.rule})")


@learn_cmd.command("off")
@click.option("--global", "is_global", is_flag=True,
              help="Write the user-level marker (~/.refmatrix/learn.off) "
                   "instead of this store's.")
def learn_off(is_global):
    """Stop every site from teaching the graph."""
    _set_learning(False, is_global)


@learn_cmd.command("on")
@click.option("--global", "is_global", is_flag=True,
              help="Clear the user-level marker instead of this store's.")
def learn_on(is_global):
    """Let the graph learn again."""
    _set_learning(True, is_global)


# ---- saved queries --------------------------------------------------------


@main.command("save-query")
@click.argument("name")
@click.argument("body")
def save_query(name, body):
    """Persist a named query."""
    res = _matrix_verb(action="save_query", name=name, body=body)
    console.print(f"[green]saved[/] {res.get('name')}")


@main.command()
@click.argument("name")
@click.option("--pql", "is_pql", is_flag=True)
@click.option("--ids-only", is_flag=True)
@click.option("--limit", default=50, type=int)
def run(name, is_pql, ids_only, limit):
    """Run a saved query by name."""
    res = _matrix_verb(action="run", name=name, is_pql=is_pql, ids_only=ids_only, limit=limit)
    rows = res.get("rows") or []
    shape = res.get("shape")
    if shape == "weighted":
        for r in rows:
            print(f"{r.get('name') or '?'}\t{r['weight']}")
    elif shape == "ids":
        for r in rows:
            print(r["id"])
    else:
        t = Table("id", "kind", "name", "path")
        for r in rows:
            t.add_row(str(r["id"]), r.get("kind") or "", r.get("name") or "",
                      r.get("path") or "")
        console.print(t)
        card = res.get("cardinality", len(rows))
        if card > len(rows):
            console.print(f"[dim]... {card - len(rows)} more (cardinality={card})[/]")
        else:
            console.print(f"[dim]cardinality={card}[/]")


@list_grp.command("queries")
def list_queries():
    """List saved queries."""
    t = Table("name", "body")
    for r in _matrix_verb(action="list_queries").get("rows") or []:
        t.add_row(r["name"], r["body"])
    console.print(t)


main.add_command(_alias(list_queries, "list-queries"))


# ---- stats / export -------------------------------------------------------


@main.command()
@click.option("--stale", is_flag=True,
              help="Also list tracked files where on-disk mtime > last_synced. "
                   "Reads the writer's tracked_files via the daemon — no need "
                   "to stop the daemon.")
@click.option("--via-replica", is_flag=True,
              help="Read counts from the read snapshot (the default for plain "
                   "counts). Cannot be combined with --stale (the replica's "
                   "tracked_files isn't refreshed).")
def stats(stale, via_replica):
    """Print catalog and bitmap stats."""
    if via_replica and stale:
        raise click.ClickException(
            "--via-replica and --stale are incompatible: the replica's "
            "tracked_files isn't refreshed. Use plain `--stale` (routes "
            "through the daemon's writer).")
    out = _graph_verb(action="stats", stale=stale)
    t1 = Table("kind", "count", title="entities")
    for k, v in (out.get("entities") or {}).items():
        t1.add_row(k, str(v))
    console.print(t1)
    t2 = Table("linkage", "concepts (rows)", "set bits", title="linkages")
    for name, d in (out.get("linkages") or {}).items():
        t2.add_row(name, str(d["concepts"]), str(d["bits"]))
    console.print(t2)
    if stale:
        rows = out.get("stale_files") or []
        if not rows:
            console.print("[green]no stale files[/]")
            return
        t3 = Table("path", "status", "on-disk mtime", "last_synced",
                   title=f"stale ({len(rows)})")
        for r in rows:
            t3.add_row(r["path"], r["status"], f"{r['mtime']:.2f}",
                       f"{r['last_synced']:.2f}")
        console.print(t3)


@main.command()
@click.option("--since", default=None, help="Filter to records on or after ISO timestamp prefix.")
@click.option("--top-queried", is_flag=True, help="Just show top-queried concept names.")
@click.option("--zero-results", is_flag=True, help="Just show queries that returned 0.")
@click.option("--context", "as_context", is_flag=True,
              help="What rmx SPENT of the model's context window: bytes "
                   "written to stdout per command, and the per-prompt hook "
                   "budget. Reads cli.log.")
@click.option("--window", type=int, default=5, show_default=True,
              help="With --context: seconds of hook rows treated as one "
                   "prompt's fan-out.")
@click.option("--agent-usage", "agent_usage", is_flag=True,
              help="How the agent used rmx: context (per route), grep (per source / "
                   "answered_by) and recall (per channel, with each outcome) counts and "
                   "p50/p95 latency per invocation, from this store's query.log, cli.log "
                   "and recall-events.jsonl. Rows are classified by "
                   "telemetry.row_provenance: test-artifact and legacy-fixture rows are "
                   "excluded and every exclusion count is printed.")
@click.option("--until", default=None,
              help="With --agent-usage: exclusive ISO-timestamp-prefix upper bound "
                   "(--since is the inclusive lower bound).")
@click.option("--by-session", is_flag=True,
              help="With --agent-usage: also print calls per session.")
@click.option("--include-internal", is_flag=True,
              help="With --agent-usage: keep invocation=internal rows (eval harnesses), "
                   "excluded by default.")
@click.option("--use", "use_report", is_flag=True,
              help="Task U1: each delivered and held-out item of recall-events.jsonl classed "
                   "already-held / caused / informed / ignored from the session's own events "
                   "(used events, STM ring, compaction marker), with its evidence; counts per "
                   "channel, kind and arm, the log's bytes and 7-day growth, and the instruction "
                   "units' deliveries. Read-only: writes nothing.")
@click.option("--format", "fmt", type=click.Choice(["text", "json"]), default="text")
def telemetry(since, top_queried, zero_results, as_context, window, agent_usage, until,
              by_session, include_internal, use_report, fmt):
    """Summarize the query telemetry log."""
    from refmatrix.telemetry import (
        summarize, summarize_context, top_queried_concepts,
        zero_result_queries,
    )

    if use_report:
        # Task U1 D8/D9: the report is `use_observations.report`; this command only prints.
        from refmatrix import use_observations as _uo
        rep = _uo.report(_root())
        if fmt == "json":
            click.echo(json.dumps(rep, indent=2, default=str))
        else:
            for line in _uo.report_lines(rep):
                click.echo(line)
        return

    if agent_usage:
        # Task 21.1 R7. The report lives in telemetry (it classifies every row through
        # telemetry.row_provenance, the ONE classifier); this command only fetches the
        # daemon's dropped-read count and prints.
        from refmatrix import telemetry as _tel
        root = _root()
        for line in _tel.agent_usage_report(
                root, since=since, until=until, include_internal=include_internal,
                by_session=by_session, expired_reads=_expired_reads(root)):
            click.echo(line)
        return

    if as_context:
        # cli.log lives on the root, not in the catalog — no replica read.
        try:
            data = summarize_context(_root(), since=since, window_s=window)
        except ValueError as e:      # a non-integer RMX_HOOK_BUDGET_BYTES, named
            raise click.ClickException(str(e)) from e
        if fmt == "json":
            click.echo(json.dumps(data, indent=2))
            return
        hb = data["hook_budget"]
        console.print(
            f"[bold]{data['total_bytes']:,} bytes[/] "
            f"(~{data['total_tokens_est']:,} tokens est) over "
            f"{data['counted']:,} counted invocation(s)")
        if data["uncounted"]:
            # Loud: a pre-plan-9 row is UNKNOWN, not free. A small mean beside a
            # large uncounted total is not a cheap surface.
            console.print(
                f"[yellow]{data['uncounted']:,} invocation(s) predate byte "
                f"accounting[/] — excluded, NOT averaged in as zero")
        t = Table("command", "n", "total", "mean", "p50", "p95", "max")
        for name, m in sorted(data["by_command"].items(),
                              key=lambda kv: -kv[1]["total_bytes"]):
            t.add_row(name, str(m["n"]), f"{m['total_bytes']:,}",
                      f"{m['mean_bytes']:,}", f"{m['p50_bytes']:,}",
                      f"{m['p95_bytes']:,}", f"{m['max_bytes']:,}")
        console.print(t)
        # Task 25.1 R11 / rev 7 F2: each HOOK producer's bytes against its hook_budget entry.
        pt = Table("producer (hook runs)", "n", "total", "max", "budget", "over")
        for name, m in data["by_producer"].items():
            pt.add_row(name, str(m["n"]), f"{m['total_bytes']:,}", f"{m['max_bytes']:,}",
                       f"{m['budget']:,}", str(m["over_budget"]))
        console.print(pt)
        console.print(
            f"\n[bold]per-prompt hook budget[/] over {hb['windows']:,} window(s): "
            f"p50 {hb['p50_bytes']:,} B (~{hb['p50_tokens_est']:,} tok), "
            f"p95 {hb['p95_bytes']:,} B, max {hb['max_bytes']:,} B")
        console.print(f"[dim]grouping: {hb['grouping']}[/]")
        # task-compaction-as-handoff R3b: handoffs written / pulled / stood down.
        ho = data["handoff"]
        secs = [p_["seconds"] for p_ in ho["pulls"] if isinstance(p_.get("seconds"), (int, float))]
        pc = ho["precompact"]
        click.echo(f"handoff: {len(ho['written'])} written, {len(ho['pulls'])} pulled"
                   + (f" (p50 {sorted(secs)[len(secs) // 2]:.1f} s to the Read)" if secs else "")
                   + f", {len(ho['stand_downs'])} stood down"
                   + f"; PreCompact saves {pc['saves']} ({pc['save_failures']} failed), store "
                     f"commits deferred {pc['commits_deferred']} "
                     f"({pc['commits_deferred_by_bound']} by the bound)"
                   + (f", {ho['unreadable_lines']} unreadable line(s)"
                      if ho["unreadable_lines"] else "")
                   + (f"; {ho['error']}" if ho.get("error") else ""))
        # Task 31.5 R0.6: ONE `capture:` line, plain (never wrapped or marked up), so a
        # capture that stopped is visible where the hook's discarded stderr is not.
        from refmatrix.telemetry import capture_line
        click.echo(capture_line(data["capture"]))
        # task-I1.b2 #d9: the instruction ledger, one plain line per unit and agent type.
        from refmatrix.telemetry import instructions_lines
        for line in instructions_lines(data["instructions"]):
            click.echo(line)
        return

    def _run(s) -> tuple[str, Any]:
        if top_queried:
            return ("top_queried", top_queried_concepts(s))
        if zero_results:
            return ("zero_results", zero_result_queries(s))
        return ("summary", summarize(s, since=since))
    kind, data = _replica_read(_run)

    if kind == "top_queried":
        rows = data
        if fmt == "json":
            click.echo(json.dumps(rows, indent=2))
        else:
            t = Table("concept", "queries")
            for name, n in rows:
                t.add_row(name, str(n))
            console.print(t)
        return
    if kind == "zero_results":
        rows = data
        if fmt == "json":
            click.echo(json.dumps(rows, indent=2))
        else:
            t = Table("query", "count")
            for name, n in rows:
                t.add_row(name, str(n))
            console.print(t)
        return

    out = data
    if fmt == "json":
        click.echo(json.dumps(out, indent=2))
        return

    if out["total"] == 0:
        console.print("[yellow]no telemetry records[/]")
        return

    console.print(f"[bold]total queries:[/] {out['total']}")
    console.print(
        f"[bold]latency p50/p95/p99:[/] "
        f"{out['latency_p50_ms']}ms / {out['latency_p95_ms']}ms / {out['latency_p99_ms']}ms"
    )
    console.print(
        f"[bold]zero-result:[/] {out['zero_result_count']} | "
        f"[bold]errors:[/] {out['error_count']}"
    )
    # The outcome split is printed, not just counted: `errors` used to absorb
    # grep's no-match exit and a closed pipe, and the rows those became have
    # to be visible somewhere or the fix just hides them (bug-052).
    _oc = out.get("by_outcome") or {}
    if _oc:
        console.print("[bold]outcomes:[/] " + "  ".join(
            f"{k}={_oc[k]}" for k in ("ok", "empty", "consumer-closed", "error")
            if _oc.get(k)))
    t = Table("kind", "count", title="by kind")
    for k, n in sorted(out["by_kind"].items(), key=lambda kv: -kv[1]):
        t.add_row(k, str(n))
    console.print(t)
    t = Table("body", "count", title="top queries")
    for body, n in out["top_queries"]:
        t.add_row(body[:80], str(n))
    console.print(t)
    if out["zero_result_examples"]:
        console.print("\n[bold]recent zero-result queries:[/]")
        for body in out["zero_result_examples"]:
            console.print(f"  {body}")


def _expired_reads(root: Path) -> str:
    """The daemon's dropped-read count (`_op_stats`' `expired_reads`, bug-116), or why it
    is unavailable — a daemon that did not answer is never reported as 0 (task 21.1 R7)."""
    from refmatrix import daemon as daemon_mod
    if not daemon_mod.socket_path(root).exists():
        return "unavailable (daemon down)"
    try:
        resp = daemon_mod.call(root, "stats", {}, timeout=10.0, retries=0)
    except (OSError, ValueError) as e:
        # Worded by THE transport classifier (bug-137, 2026-10-19): this handler said "daemon
        # did not answer" for a refused socket too, and plan-3's transport guard flagged it at
        # the 0.80.1 merge. ValueError covers the empty-reply JSONDecodeError of a daemon
        # dying mid-request, which the classifier calls busy.
        from refmatrix import verbs as _verbs
        c = _verbs.classify_transport_error(e, op="stats", root=root, timeout=10.0)
        return f"unavailable ({c})"
    if not resp.get("ok"):
        return f"unavailable (stats refused: {resp.get('error')})"
    n = (resp.get("result") or {}).get("expired_reads")
    return str(int(n)) if isinstance(n, int) else "unavailable (daemon predates the counter)"


@main.command()
@click.option(
    "--keep-backup/--no-keep-backup", default=True,
    help="Keep the pre-compact catalog as <slot>.bloat for safety.",
)
def compact(keep_backup: bool):
    """Compact the writer-slot catalog via EXPORT/IMPORT round-trip.

    DuckDB doesn't reclaim space from deleted rows or churn — the data file
    keeps growing until you re-import. This stops the daemon, EXPORTs the
    writer-slot database as PARQUET, IMPORTs into a fresh file, swaps it
    in, and restarts the daemon. Typical reduction: 3-4x on a churn-heavy
    catalog.

    Rotation-aware (0.3.8+): operates on whichever slot is the current
    writer (catalog.A.duckdb or catalog.B.duckdb) per the `active`
    marker. Falls back to legacy catalog.duckdb if the rotation hasn't
    been bootstrapped. The inactive slot is left untouched and will be
    refreshed by the daemon on its next rotation cycle."""
    from refmatrix import daemon as daemon_mod
    import shutil
    from refmatrix.backend import open_duckdb

    root = _root()
    # Determine the current writer slot. The daemon's `active` marker
    # is the authoritative pointer; if missing, fall back to the legacy
    # single-file path.
    marker = root / "active"
    if marker.exists():
        try:
            slot = marker.read_text().strip()
        except OSError:
            slot = "A"
        if slot not in ("A", "B"):
            slot = "A"
        src = root / f"catalog.{slot}.duckdb"
    else:
        slot = None
        src = root / "catalog.duckdb"
    if not src.exists():
        raise click.ClickException(f"no catalog at {src}")
    # Before it pings or stops the daemon (bug-212 r5, ch-bsd r4 b-1, L95, 2026-11-14):
    # compact opens the writer slot with the raw `open_duckdb` and renames over it, and it
    # STOPPED a running daemon first -- the remedy the refusal names. It wrote a catalog git
    # tracks (` M catalog.A.duckdb`, ` D catalog.duckdb`) without ever constructing a Store.
    _refuse_tracked_catalog_open(root.resolve(), root.resolve() / src.name)

    # Stop daemon so we can hold the write lock ourselves.
    daemon_was_up = daemon_mod.ping(root)
    if daemon_was_up:
        if not daemon_mod.stop_daemon(root):
            raise click.ClickException("daemon did not stop within timeout")

    export_dir = root / "catalog-export"
    new_path = src.with_suffix(".new.duckdb")
    backup = src.with_suffix(".duckdb.bloat")

    if export_dir.exists():
        shutil.rmtree(export_dir)
    if new_path.exists():
        new_path.unlink()

    try:
        before = src.stat().st_size
        console.print(f"[dim]exporting (was {before / 1024 / 1024:.1f} MB)…[/]")
        con = open_duckdb(src)
        con.execute(f"EXPORT DATABASE '{export_dir}' (FORMAT PARQUET)")
        con.close()

        console.print("[dim]importing into fresh catalog…[/]")
        ncon = open_duckdb(new_path)
        ncon.execute(f"IMPORT DATABASE '{export_dir}'")
        ncon.execute("CHECKPOINT")
        ncon.close()

        # Atomic-ish swap.
        if backup.exists():
            backup.unlink()
        src.rename(backup)
        new_path.rename(src)
        after = src.stat().st_size

        if not keep_backup:
            backup.unlink()
        shutil.rmtree(export_dir, ignore_errors=True)

        # Remove the legacy `catalog.duckdb` once rotation is in use.
        # Leaving it behind is dangerous: `_bootstrap_rotation_if_needed`
        # treats it as the source-of-truth seed if either slot is later
        # missing, and would overwrite the compacted writer with the
        # stale pre-rotation snapshot. The rotation slots are the new
        # source of truth.
        if slot is not None:
            legacy = root / "catalog.duckdb"
            if legacy.exists():
                if keep_backup:
                    legacy_backup = root / "catalog.duckdb.legacy-bloat"
                    if legacy_backup.exists():
                        legacy_backup.unlink()
                    legacy.rename(legacy_backup)
                    console.print(
                        f"  legacy pre-rotation catalog moved to "
                        f"{legacy_backup}"
                    )
                else:
                    legacy.unlink()

        console.print(
            f"[green]compacted[/] {before / 1024 / 1024:.1f} MB → "
            f"{after / 1024 / 1024:.1f} MB "
            f"({100 * (1 - after / before):.0f}% smaller)"
        )
        if keep_backup:
            console.print(f"  pre-compact backup: {backup}")
    finally:
        if daemon_was_up:
            daemon_mod.spawn_daemon(root, partition=_resolve_partition())


@main.command()
def checkpoint():
    """DuckDB CHECKPOINT: flush WAL and compact the catalog file. Run after
    big churn to shrink `.refmatrix/catalog.duckdb`."""
    from refmatrix import daemon as daemon_mod
    root = _root()
    if not daemon_mod.ping(root):
        raise click.ClickException(
            "checkpoint requires a running daemon (only it holds the catalog open)"
        )
    resp = daemon_mod.call(root, "checkpoint", {}, timeout=120.0)
    if not resp.get("ok"):
        raise click.ClickException(f"daemon checkpoint failed: {resp.get('error')}")
    console.print("[green]checkpointed[/]")


@main.command()
def vacuum():
    """Drop empty concepts and tracked files that no longer exist."""
    out = _store(write=True).vacuum()
    _say_vector_delete_failures(out, "vacuum")
    console.print(
        f"[green]vacuumed[/] dropped {out['concepts_dropped']} empty concepts, "
        f"purged {out['files_purged']} missing files"
    )


@main.command("prune-noise")
@click.option("--namespace", "-n", multiple=True, default=("keyword",),
              help="Namespaces to filter (default: keyword).")
@click.option("--min-df", default=2, type=int,
              help="Mark concepts with document-frequency below this.")
@click.option("--max-df-ratio", default=0.25, type=float,
              help="Mark concepts whose DF/total > this ratio.")
@click.option("--drop", is_flag=True,
              help="Actually delete marked concepts instead of just flagging "
                   "them. Default is non-destructive: queries hide noise but "
                   "--full restores the raw graph.")
def prune_noise(namespace, min_df, max_df_ratio, drop):
    """Mark (or with --drop, delete) noisy auto-generated concepts.

    Default behavior is non-destructive — concepts are flagged so queries can
    hide them by default, while `--full` on query/neighbors/co-occur/primer/
    scan-prompt restores the full graph for find/grep-style use. Protected
    concepts (added via add-entity/add-concept/link) are never touched.
    """
    out = _store(write=True).prune_noise(
        namespaces=tuple(namespace), min_df=min_df,
        max_df_ratio=max_df_ratio, drop=drop,
    )
    _say_vector_delete_failures(out, "prune-noise")
    if drop:
        console.print(
            f"[green]dropped[/] {out['dropped']} concepts "
            f"(kept {out['kept']} of {out['total_seen']} in "
            f"{','.join(namespace)} namespaces) | "
            f"min_df={out['min_df']} max_df={out['max_df']}"
        )
    else:
        console.print(
            f"[green]marked[/] {out['marked']} noise / "
            f"[yellow]unmarked[/] {out['unmarked']} "
            f"(kept {out['kept']} of {out['total_seen']} in "
            f"{','.join(namespace)} namespaces) | "
            f"min_df={out['min_df']} max_df={out['max_df']} | "
            f"queries hide these by default; pass --full to include"
        )


@main.command()
@click.option("--out", "-o", type=click.Path(path_type=Path), required=True)
def export(out):
    """Export the entire matrix as a single JSON file (entities, linkages, bitmaps)."""
    def _run(s):
        payload: dict = {
            "version": __version__,
            "entities": [
                {"id": e.id, "kind": e.kind, "name": e.name, "path": e.path,
                 "tldr": e.tldr, "meta": e.meta,
                 "protected": e.protected, "noise": e.noise}
                for e in s.iter_entities()
            ],
            "linkage_types": s.list_linkages(),
            "bitmaps": {},
        }
        for lk in s.list_linkages():
            ln = lk["name"]
            payload["bitmaps"][ln] = {
                str(cid): list(s.load_bitmap(ln, cid))
                for cid in s.iter_concept_ids_for_linkage(ln)
            }
        return payload
    payload = _replica_read(_run)
    Path(out).write_text(json.dumps(payload, indent=2))
    console.print(f"[green]exported[/] {out}")


@main.command("import")
@click.argument("path", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("--merge", is_flag=True, help="Merge into existing matrix instead of failing on conflicts.")
def import_(path, merge):
    """Import a JSON dump produced by `rmx export`."""
    # `import` does a large write (entities + linkages + bitmaps + commit)
    # straight against the catalog. Refuse to run while the daemon owns
    # the writer lock — would crash with "Could not set lock on
    # catalog.B.duckdb". Caller should stop the daemon, run the import,
    # and restart.
    from refmatrix import daemon as daemon_mod
    if daemon_mod.ping(_root()):
        raise click.ClickException(
            "daemon is running — stop it first (`rmx daemon stop`), run "
            "the import, then restart. The import bypasses the daemon's "
            "write path and would deadlock on the catalog lock."
        )
    s = _store()
    payload = json.loads(Path(path).read_text())
    id_remap: dict[int, int] = {}
    for e in payload["entities"]:
        new_id = s.upsert_entity(
            kind=e["kind"], name=e["name"], path=e.get("path"),
            tldr=e.get("tldr"), meta=e.get("meta"),
            protected=bool(e.get("protected", False)),
        )
        if e.get("noise"):
            s._connect().execute(
                "UPDATE entities SET noise=1 WHERE id=?", (new_id,)
            )
        id_remap[e["id"]] = new_id
    s._connect().commit()
    for lk in payload.get("linkage_types", []):
        s.add_linkage_type(name=lk["name"], directed=bool(lk["directed"]),
                           description=lk.get("description"))
    for ln, rows in payload.get("bitmaps", {}).items():
        for old_cid, eids in rows.items():
            new_cid = id_remap.get(int(old_cid))
            if new_cid is None:
                continue
            new_eids = [id_remap[e] for e in eids if e in id_remap]
            s.link_many(ln, new_cid, new_eids)
    console.print(f"[green]imported[/] {path}")


# ---- ingestion ------------------------------------------------------------


@main.command()
@click.argument("path", type=click.Path(exists=True, path_type=Path))
@click.option("--source",
              type=click.Choice(["auto", "metadata", "tldr", "tree", "graphify"]),
              default="auto",
              help="auto picks metadata > tldr > tree (with graphify layered "
                   "additively if graphify-out/graph.json exists). metadata "
                   "reads llm-tldr's per-unit semantic dump for the richest "
                   "graph; tldr falls back to call_graph.json; graphify forces "
                   "the knowledge-graph JSON to be the only CODE source. --source "
                   "picks where code structure comes from; markdown always goes "
                   "to the GMD pass, whatever the source.")
@click.option("--semantic/--no-semantic", default=True, show_default=True,
              help="Extract Python imports + docstring keywords. ON by default: without it code entities carry NO searchable terms, and measured across the live fleet 44-83% of code entities had none because no daemon ran with the old opt-in flag. The 0.7.5 bulk-gate made it cheap -- measured warm no-op delta 0.0-0.6s, single-file watcher sync +0.8s.")
def ingest(path, source, semantic):
    """Ingest a directory. Prefers .tldr/cache/semantic/metadata.json when present."""
    resolved = Path(path).resolve()
    # A file is refused BEFORE `_store(write=True)` (bug-240; ch-bsd r1 #m1, ruling L112): with
    # the daemon busy, `_store` would answer "busy -- writes go through the daemon" first, and
    # with it absent it would open the catalog read-write only to refuse. Same helper the verb
    # and the daemon ops call -- one check, not a copy.
    from refmatrix.ingest import IngestFileTargetError, refuse_file_target
    try:
        refuse_file_target(resolved)
    except IngestFileTargetError as e:
        raise click.ClickException(str(e)) from e
    # Uniform write path: routes the whole ingest through the daemon (single
    # op) when one owns the store, else runs in-process. Single-owner lock.
    n = _ingest(_store(write=True), resolved, source=source, semantic=semantic)
    console.print(f"[green]ingested[/] {n} entities from {path}")


def _default_memory_dir(repo: Path) -> Path:
    """The curated-memory dir for this project:
    `~/.claude/projects/<encoded-cwd>/memory`, matching the slug Claude Code
    and `rmx session ingest` use. `repo` is the .refmatrix root's parent."""
    from refmatrix.handoff import default_memory_dir
    return default_memory_dir(repo)


def _reingest_embed(ctx, partition: str, *, rebuild: bool) -> None:
    """Run the embed pass with `partition` pinned (embed only walks the active
    partition, so the orchestrator embeds each layer's partition in turn)."""
    global _partition_override
    prev = _partition_override
    _partition_override = partition
    try:
        ctx.invoke(embed_cmd, kinds=(), rebuild=rebuild)
    finally:
        _partition_override = prev


@main.command("reingest")
@click.option("--semantic/--no-semantic", default=True, show_default=True,
              help="Run the slow Python/markdown semantic passes on the tree.")
@click.option("--sessions/--no-sessions", "do_sessions", default=True,
              show_default=True,
              help="Ingest this project's Claude Code session JSONLs.")
@click.option("--embed/--no-embed", "do_embed", default=True, show_default=True,
              help="Embed dense vectors after ingest (incremental).")
@click.option("--rebuild", is_flag=True,
              help="Pass --rebuild to the embed pass (re-embed every row).")
@click.option("--force", is_flag=True,
              help="Clear the ingest mtime stamps first, so every pass "
                   "re-derives every file instead of skipping it. Needed "
                   "after a change to what a pass EXTRACTS: a stamp records "
                   "that a file was read, not which extractor read it, so an "
                   "unforced re-ingest of an unchanged tree is a no-op. "
                   "Entities, curation flags, and linkages are NOT purged.")
@click.option("--memory-dir", "memory_dir",
              type=click.Path(path_type=Path), default=None,
              help="Curated memory `.md` dir. "
                   "Default: ~/.claude/projects/<project-slug>/memory.")
@click.pass_context
def reingest(ctx, semantic, do_sessions, do_embed, rebuild, force, memory_dir):
    """Run every ingest pass over all sources in canonical order, then embed.

    Order (each gated/incremental — unchanged files are skipped):

    \b
      1. code + docs  — the repo tree (tldr/metadata/tree + markdown + pseudo
                        + python-semantic + graphify) into the project partition.
      2. memory       — curated `.md` memories as kind=memory WITH content and
                        the rel: graph (ingest-gmd --as-memory).
      3. sessions     — Claude Code session JSONLs into sessions-<project>.
      4. embed        — dense vectors for the project (+ memory) partition(s).
      5. pagerank     — global PageRank prior over each partition's graph,
                        so scan-prompt salience + `--rank ppr` use fresh
                        centrality (the graph just changed in steps 1-2).

    The single "make this store correct" command: picks the right pass per
    source in the right order so the read surfaces (context, scan-prompt,
    recall) see a consistent graph. Routes through the daemon when one is up.
    """
    root = _root()
    repo = root.parent
    results: list[tuple[str, bool, str]] = []

    def step(label: str, fn) -> None:
        console.print(f"[bold cyan]» {label}[/]")
        try:
            fn()
            results.append((label, True, ""))
        except click.ClickException as e:
            msg = e.format_message()
            console.print(f"[red]  {label} failed:[/] {msg}")
            results.append((label, False, msg))
        except Exception as e:  # noqa: BLE001 — orchestrator continues past one bad pass
            console.print(f"[red]  {label} error:[/] {e}")
            results.append((label, False, str(e)))

    # 0. stamp clear — must precede pass 1, and vacuum must precede IT:
    # vacuum derives its missing-file worklist from the same tracked rows, so
    # clearing first would orphan the entities of files deleted off disk.
    if force:
        def _clear():
            global _partition_override
            prev = _partition_override
            try:
                for part in dict.fromkeys([
                    _resolve_partition(), _memory_partition_default(),
                ]):
                    _partition_override = part
                    r = _store(write=True).clear_tracked_stamps()
                    console.print(
                        f"  [dim]{part}: {r.get('stamps_cleared', 0)} mtime "
                        f"stamps + {r.get('gmd_hashes_cleared', 0)} GMD "
                        f"content hashes cleared[/]")
                    # Rows whose stamped meta does not parse keep their hash and
                    # are skipped by every reingest: say so (bug-178 r2 #b1).
                    skipped = r.get("gmd_hashes_skipped", 0)
                    if skipped:
                        console.print(
                            f"  [yellow]{part}: {skipped} GMD content hash(es) "
                            f"NOT cleared — meta is not a JSON object; those "
                            f"rows stay skipped until their meta is repaired[/]")
            finally:
                _partition_override = prev
        step("0/5 clear stamps (--force)", _clear)

    # 1. code + docs
    step("1/5 code+docs", lambda: ctx.invoke(
        ingest, path=repo, source="auto", semantic=semantic))

    # 2. memory
    memdir = Path(memory_dir).resolve() if memory_dir else _default_memory_dir(repo)
    if memdir and memdir.is_dir():
        step(f"2/5 memory ({memdir})", lambda: ctx.invoke(
            ingest_gmd, targets=(memdir,), as_memory=True))
    else:
        console.print(f"[yellow]» 2/5 memory: no dir at {memdir}, skipped[/]")
        results.append(("2/5 memory", True, "skipped (no dir)"))

    # 3. sessions
    if do_sessions:
        step("3/5 sessions", lambda: ctx.invoke(session_ingest_cmd))
    else:
        console.print("[dim]» 3/5 sessions: skipped (--no-sessions)[/]")

    # Partitions touched by graph-bearing passes — embed + pagerank both walk
    # the active partition only, so iterate the project + memory partitions.
    graph_parts = list(dict.fromkeys([
        _resolve_partition(), _memory_partition_default(),
    ]))

    # 4. embed — per partition (embed only walks the active partition).
    if do_embed:
        for part in graph_parts:
            step(f"4/5 embed [{part}]",
                 lambda p=part: _reingest_embed(ctx, p, rebuild=rebuild))
    else:
        console.print("[dim]» 4/5 embed: skipped (--no-embed)[/]")

    # 5. pagerank — recompute the centrality prior now the graph changed.
    #    Cheap relative to embed; always run (no flag) since scan-prompt
    #    salience + --rank ppr read it on every prompt.
    for part in graph_parts:
        step(f"5/5 pagerank [{part}]",
             lambda p=part: _run_pagerank(root, p))

    ok = sum(1 for _, good, _ in results if good)
    console.print(f"\n[bold]reingest done[/] — {ok}/{len(results)} steps ok")
    for label, good, detail in results:
        mark = "[green]✓[/]" if good else "[red]✗[/]"
        console.print(f"  {mark} {label}" + (f" — {detail}" if detail else ""))

    # COVERAGE (task 15.4). The step list above says which steps this RUN took;
    # it cannot say which passes the partition has never recorded, and that is
    # the gap bug-039 lived in one level up: a surface complete enough to read
    # as complete. The passes the operator switched off are labelled rather
    # than listed as missing — a report that cannot tell "I said no" from
    # "nobody ever ran this" is a report people learn to skip.
    skipped_passes = []
    if not semantic:
        skipped_passes.append("semantic")
    if not do_sessions:
        skipped_passes.append("sessions")
    if not do_embed:
        skipped_passes.append("embed")
    coverage_parts = list(dict.fromkeys(
        graph_parts + ([_sessions_partition_default()] if do_sessions else [])))
    for part in coverage_parts:
        try:
            st = _derive_status_for(root, part)
        except Exception as exc:    # noqa: BLE001 — named, then skipped
            console.print(f"[yellow]  derive coverage[{part}]: unavailable "
                          f"({type(exc).__name__}: {exc})[/]")
            continue
        line = render_derive_coverage(st, partition=part,
                                      skipped=skipped_passes)
        if line:
            # ESCAPED: the label is `derive coverage[<partition>]`, and rich
            # reads `[proj]` as a style tag and drops it — the partition name
            # vanished from the first run of this line. Same defect family as
            # the renderer that ate `[[wikilinks]]` (ch-bsd plans 7-10 r3).
            console.print(f"  [yellow]{rich_escape(line)}[/]")


@main.command("tldr-warm")
@click.argument("path", type=click.Path(exists=True, path_type=Path), default=".")
@click.option("--tldr-bin", default=None, type=click.Path(path_type=Path),
              help="Path to llm-tldr's `tldr` binary. Default: search PATH "
                   "(env REFMATRIX_TLDR_BIN also honored).")
@click.option("--semantic", is_flag=True,
              help="Run `tldr semantic` (writes the per-unit metadata cache rmx reads) "
         "AND rmx's own Python AST pass (docstring bodies + imports).")
@click.option("--lang", default=None,
              help="Restrict tldr warm to a language (e.g. python).")
def tldr_warm(path, tldr_bin, semantic, lang):
    """Run `tldr warm <path>`, then ingest the resulting call graph into rmx.

    Single-step UX so you don't have to remember both tools — the rmx ingest
    runs in tldr-mode against the freshly-built `.tldr/cache/call_graph.json`.

    `--semantic` runs BOTH halves of the semantic story: `tldr semantic`, which
    writes the per-unit metadata cache refmatrix reads, and rmx's own Python
    AST pass, which supplies docstring bodies. It previously ran only the
    second, so the cache the first produces was never generated by anything.
    """
    import shutil
    import subprocess

    proj = Path(path).resolve()

    binpath = (
        str(tldr_bin)
        if tldr_bin
        else os.environ.get("REFMATRIX_TLDR_BIN")
        or shutil.which("tldr")
    )
    if not binpath:
        raise click.ClickException(
            "no `tldr` binary on PATH. Install llm-tldr (`pip install llm-tldr`) "
            "or pass --tldr-bin /path/to/tldr."
        )

    cmd: list[str] = [binpath, "warm", str(proj)]
    if lang:
        cmd += ["--lang", lang]
    console.print(f"[dim]$ {' '.join(cmd)}[/]")
    rv = subprocess.run(cmd)
    if rv.returncode != 0:
        raise click.ClickException(f"`tldr warm` failed (rc={rv.returncode})")

    cache = proj / ".tldr" / "cache" / "call_graph.json"
    if not cache.exists():
        console.print(
            f"[yellow]warning:[/] expected {cache} after warm; "
            "this may not be llm-tldr (the tldr-pages tool also ships as `tldr`). "
            "Pass --tldr-bin to point at llm-tldr."
        )

    if semantic:
        # `tldr semantic` is a SEPARATE subcommand from `warm`, and it is the
        # only thing that writes `.tldr/cache/semantic/metadata.json` — the
        # per-unit dump carrying signature / dependencies / cfg_summary /
        # dfg_summary / code_preview that `_ingest_tldr_metadata` reads.
        #
        # `--semantic` used to mean ONLY "run rmx's own Python AST pass after
        # the warm", so the flag read like it produced that cache and never
        # did: refmatrix shipped a fully-built reader for a file nothing in
        # refmatrix generated. Running both is what the flag always implied.
        # `semantic` takes a subcommand (`index` / `search`); a bare path is a
        # usage error, not a run.
        sem_cmd = [binpath, "semantic", "index", str(proj)]
        if lang:
            sem_cmd += ["--lang", lang]
        console.print(f"[dim]$ {' '.join(sem_cmd)}[/]")
        rv = subprocess.run(sem_cmd)
        if rv.returncode != 0:
            # Non-fatal: the native AST pass below still supplies docstring
            # bodies, which is the half that moves dense retrieval. Losing the
            # tldr dump costs structural metadata, not the bodies.
            console.print(
                f"[yellow]warning:[/] `tldr semantic` failed "
                f"(rc={rv.returncode}); continuing with the native Python "
                "semantic pass only."
            )
        else:
            sem_cache = proj / ".tldr" / "cache" / "semantic" / "metadata.json"
            if not sem_cache.exists():
                console.print(
                    f"[yellow]warning:[/] expected {sem_cache} after "
                    "`tldr semantic`; the per-unit metadata pass will find "
                    "nothing to ingest."
                )

    # Uniform write path — single daemon op when supervised, else in-process.
    n = _ingest(_store(write=True), proj, source="tldr", semantic=semantic)
    console.print(f"[green]ingested[/] {n} entities from {proj}")


@main.command("graphify-warm")
@click.argument("path", type=click.Path(exists=True, path_type=Path), default=".")
@click.option("--graphify-bin", default=None, type=click.Path(path_type=Path),
              help="Path to the `graphify` binary. Default: search PATH "
                   "(env REFMATRIX_GRAPHIFY_BIN also honored).")
@click.option("--mode", type=click.Choice(["fast", "deep"]), default=None,
              help="Pass --mode to graphify (deep = richer INFERRED edges).")
@click.option("--update", is_flag=True,
              help="Pass --update to graphify for incremental re-extract.")
def graphify_warm(path, graphify_bin, mode, update):
    """Run `graphify <path>`, then ingest the resulting graph.json into rmx.

    Mirrors `rmx tldr-warm` — single-step UX so you don't have to drive both
    tools. The rmx ingest runs against the freshly-built
    `graphify-out/graph.json`. Graphify edges (rationale_for,
    semantically_similar_to, conceptually_related_to, etc.) layer additively
    on top of any existing tldr-derived index.
    """
    import shutil
    import subprocess

    proj = Path(path).resolve()

    binpath = (
        str(graphify_bin)
        if graphify_bin
        else os.environ.get("REFMATRIX_GRAPHIFY_BIN")
        or shutil.which("graphify")
    )
    if not binpath:
        raise click.ClickException(
            "no `graphify` binary on PATH. Install it or pass "
            "--graphify-bin /path/to/graphify."
        )

    cmd: list[str] = [binpath, str(proj)]
    if mode:
        cmd += ["--mode", mode]
    if update:
        cmd += ["--update"]
    console.print(f"[dim]$ {' '.join(cmd)}[/]")
    rv = subprocess.run(cmd)
    if rv.returncode != 0:
        raise click.ClickException(f"`graphify` failed (rc={rv.returncode})")

    cache = proj / "graphify-out" / "graph.json"
    if not cache.exists():
        raise click.ClickException(
            f"expected {cache} after graphify run; not found."
        )

    # Uniform write path — single daemon op when supervised, else in-process.
    n = _ingest(_store(write=True), proj, source="graphify")
    console.print(f"[green]ingested[/] {n} graphify edges from {proj}")


# ---- incremental sync -----------------------------------------------------


def _sync_stale(project_root, semantic, *, batch: int) -> None:
    """Re-sync every `status=stale` file the daemon reports (mtime ahead of
    last_synced), in jetsam-safe batches. The incremental hook/queue path only
    re-syncs files it was told about; edits that bypass it (git ops, external
    tools) sit stale forever with no lever to drain them. This is that lever:
    the counterpart to `vacuum` (which handles `missing`), not a duplicate."""
    from refmatrix import daemon as daemon_mod
    root = _root()
    if not daemon_mod.ping(root):
        raise click.ClickException(
            "--stale needs the daemon (it serves the authoritative stale list "
            "and holds the Store open); start it and retry.")
    r = daemon_mod.call(root, "stats", {"include_stale": True}, timeout=60.0)
    if not r.get("ok"):
        raise click.ClickException(f"stats failed: {r.get('error')}")
    sf = r["result"].get("stale_files") or []
    paths = [e["path"] for e in sf if e.get("status") == "stale"]
    missing = sum(1 for e in sf if e.get("status") == "missing")
    if missing:
        console.print(f"[dim]{missing} missing file(s) — run `rmx vacuum` "
                      f"for those (this only re-syncs stale)[/]")
    if not paths:
        console.print("[green]no stale files to sync[/]")
        return
    proot = str((project_root or _cwd()).resolve())
    total = len(paths)
    added = updated = purged = done = 0
    def _bail(i, why):
        # Daemon died (jetsam is the usual cause — inline embed spikes RSS) or
        # errored mid-run. Enqueue the remainder so a later flush drains it, and
        # report honestly rather than crashing with a socket traceback.
        from refmatrix import sync as syncmod
        remaining = paths[i:]
        try:
            syncmod.enqueue(root, remaining)
        except Exception:
            pass
        console.print(
            f"[yellow]daemon stopped at {done}/{total}[/] ({why}) — enqueued "
            f"{len(remaining)} remaining to dirty.queue "
            f"(recover with `rmx sync --flush-queue`; if it keeps dying on "
            f"embed, drain in a lean process per the jetsam recipe)")

    for i in range(0, total, batch):
        chunk = paths[i:i + batch]
        try:
            resp = daemon_mod.call(root, "sync_files", {
                "project_root": proot, "semantic": semantic,
                "files": chunk}, timeout=600.0)
        except (ConnectionError, OSError) as e:
            _bail(i, type(e).__name__)
            return
        if not resp.get("ok"):
            _bail(i, resp.get("error") or "op failed")
            return
        res = resp["result"]
        added += res.get("added", 0); updated += res.get("updated", 0)
        purged += res.get("purged", 0); done += len(chunk)
        console.print(
            f"[dim]{done}/{total}[/] +{res.get('added',0)} "
            f"~{res.get('updated',0)} -{res.get('purged',0)}")
    console.print(
        f"[green]stale-sync done[/] {done} files · "
        f"+{added} ~{updated} -{purged}")


@main.command()
@click.option("--files", "-f", multiple=True, type=click.Path(path_type=Path),
              help="Specific files to (re)ingest. Repeat or use shell glob.")
@click.option("--since", default=None, help="Sync paths changed since this git ref.")
@click.option("--flush-queue", is_flag=True,
              help="Drain .refmatrix/dirty.queue (populated by hooks).")
@click.option("--invalidate", "-i", multiple=True, type=click.Path(path_type=Path),
              help="Force-purge these paths regardless of existence.")
@click.option("--project-root", type=click.Path(path_type=Path), default=None,
              help="Project root for relative resolution (default: cwd).")
@click.option("--semantic", is_flag=True,
              help="Re-run Python semantic enrichment for touched files.")
@click.option("--enqueue-only", is_flag=True,
              help="Just append paths to dirty.queue and return; don't sync.")
@click.option("--async", "async_flag", is_flag=True,
              help="Fire-and-forget: hand the flush to the daemon and return "
                   "immediately. Hook-friendly. No-op without a running daemon.")
@click.option("--stale", "stale_flag", is_flag=True,
              help="Re-sync every file `stats --stale` reports (on-disk mtime "
                   "ahead of last_synced) — drains a stuck stale count without "
                   "naming paths. Batched jetsam-safe; enqueues the remainder "
                   "if the daemon dies mid-run.")
@click.option("--stale-batch", default=25, type=int, show_default=True,
              help="Files per batch for --stale (small keeps a fat daemon "
                   "under the jetsam ceiling).")
def sync(files, since, flush_queue, invalidate, project_root, semantic,
         enqueue_only, async_flag, stale_flag, stale_batch):
    """Incrementally update the matrix for given files / git changes / queued paths."""
    from refmatrix import sync as syncmod

    if stale_flag:
        _sync_stale(project_root, semantic, batch=max(1, stale_batch))
        return

    # --enqueue-only is the hottest hook path (fires on every Edit/Write).
    # Don't open the DuckDB catalog just to append to a text queue file —
    # that triggers a write-lock acquisition that contends with concurrent
    # rmx invocations from other hooks.
    if enqueue_only:
        if not files:
            raise click.ClickException("--enqueue-only requires --files")
        root = _root()
        if not root.is_dir():
            # No .refmatrix in this tree — nothing to enqueue against. Treat
            # as a silent no-op so hook callers don't fail when they fire on
            # edits outside any indexed project.
            return
        syncmod.enqueue(root, [str(p) for p in files])
        console.print(f"[green]enqueued[/] {len(files)} paths")
        return

    # Try the daemon for sync paths first — it holds the Store open across
    # many calls so we skip DuckDB lock acquisition. Falls back to
    # in-process when no daemon is running.
    if (flush_queue
            or (files and not since and not invalidate)
            or (since and not invalidate)):
        from refmatrix import daemon as daemon_mod
        root = _root()
        if daemon_mod.ping(root):
            proot = (project_root or _cwd()).resolve()
            args: dict = {"project_root": str(proot), "semantic": semantic}
            if async_flag and flush_queue:
                op = "flush_queue_async"
            elif flush_queue:
                op = "flush_queue"
            elif since:
                op = "sync_since"
                args["git_ref"] = since
            else:
                op = "sync_files"
                args["files"] = [str(p) for p in files]
            # `--since` over a big diff can take real time; bump the client
            # socket timeout to match. Async path stays sub-second.
            timeout = 60.0 if op == "flush_queue_async" else 600.0
            resp = daemon_mod.call(root, op, args, timeout=timeout)
            if not resp.get("ok"):
                raise click.ClickException(
                    f"daemon {op} failed: {resp.get('error')}"
                )
            r = resp["result"]
            if op == "flush_queue_async":
                tag = "queued" if r.get("queued") else "coalesced"
                console.print(f"[green]flush {tag}[/] [daemon]")
                # The async flush runs on a daemon thread with no terminal. Its
                # failure is recorded on the daemon and handed back on the NEXT
                # invocation's ACK, which the Stop / SubagentStop / SessionStart
                # hooks run: this flush is still queued (it retries the refused
                # paths), and the recorded error goes to stderr with exit 1
                # (task 26.2, ch-bsd r2 #b2-1, user requirement 2026-11-10: "if
                # the sync stops in an error, it needs to fail loudly on the
                # commandline or console, not just logs").
                errs = r.get("sync_errors") or []
                if errs:
                    raise click.ClickException(" || ".join(
                        render_sync_error(e) for e in errs))
            else:
                console.print(
                    f"[green]synced[/] +{r['added']} ~{r['updated']} "
                    f"-{r['purged']} (touched={r['touched']}) [daemon]"
                )
                _say_memory_anchors_kept(r)
                _say_anchors_removed(r)
                _say_vector_delete_failures(r, "sync")
            return
        # Daemon-managed store but the daemon isn't reachable (down or
        # restarting). Do NOT open the catalog directly — a direct write
        # grabs the exclusive lock and can block the daemon from starting
        # (the deadlock where a post-commit `rmx sync` raced a daemon
        # restart and held catalog.duckdb, crash-looping the daemon).
        # Enqueue the work instead; the daemon drains dirty.queue on its
        # next start / refresh tick.
        from refmatrix import launchctl as _lc
        if _lc.is_installed(root):
            if flush_queue:
                console.print(
                    "[yellow]daemon down[/] — queued paths will flush when "
                    "the daemon restarts"
                )
                return
            proot = (project_root or _cwd()).resolve()
            try:
                paths = ([str(p) for p in files] if files
                         else [str(p) for p in syncmod.changed_since(proot, since)])
            except RuntimeError as e:
                # `git` missing, or `syncmod.GitRefError` (a RuntimeError: the ref and
                # git's stderr, bug-212 2026-11-11) -- one clean `Error:` line, exit 1.
                raise click.ClickException(str(e))
            if paths:
                syncmod.enqueue(root, paths)
            console.print(
                f"[yellow]daemon down[/] — enqueued {len(paths)} paths for "
                f"the daemon (no direct catalog write)"
            )
            return
        if async_flag and flush_queue:
            # --async only buys you the daemon's fire-and-forget. Without a
            # daemon (and not a daemon-managed store), fall through to the
            # in-process synchronous flush — at least the work gets done.
            pass

    # With no daemon answering, `_store()` below opens the catalog in THIS process through
    # `_store_rw()`, which refuses a catalog git tracks before it opens (bug-212 r1/r2, lead
    # decisions a2 and 2026-11-13). `-i` reaches here with a daemon up too; `_store()` then
    # routes every write through it and nothing opens in-process.
    s = _store()
    proot = (project_root or _cwd()).resolve()

    from refmatrix.store import MemoryOwnershipError
    try:
        _sync_in_process(s, proot, files=files, since=since, flush_queue=flush_queue,
                         invalidate=invalidate, semantic=semantic)
    except (MemoryOwnershipError, syncmod.SyncRefusedError) as exc:
        # A CLEAN failure, the shape the daemon route already gives (`Error: daemon
        # sync_since failed: ...`): exit 1, one `Error:` line on stderr naming the
        # memory and the cause (task 26.2 r1, user requirement 2026-11-10: "if the
        # sync stops in an error, it needs to fail loudly on the commandline or
        # console, not just logs"). ONLY the named refusal classes: any other
        # exception keeps its traceback, so a real crash still reads as one.
        raise click.ClickException(f"sync failed: {exc}") from exc
    except (syncmod.GitRefError, syncmod.GitTimeoutError) as exc:
        # A `--since` ref git rejects (bug-212, 2026-11-11), or a `git diff` past its
        # bound (bug-212 r4, L82): `Error: sync --since <ref> failed: git diff exited N:
        # <git's stderr>` / `... timed out after 10s ...`, exit 1 -- the line the daemon
        # route and the daemon-down enqueue branch print for the same failure.
        raise click.ClickException(str(exc)) from exc


def _sync_in_process(s, proot: Path, *, files, since, flush_queue, invalidate,
                     semantic: bool) -> None:
    """The in-process body of `rmx sync` (no daemon answered), split out so the
    command can put a clean CLI boundary around it (task 26.2 r1, 2026-11-10)."""
    from refmatrix import sync as syncmod

    from refmatrix.store import MemoryOwnershipError
    kept0 = getattr(s, "memory_anchors_kept", 0)
    # `-i` refuses per path like `_sync_paths` (26.2 r2 #s2-1): one unreadable
    # memory row does not stop the other invalidations; it is named after them.
    refused_i: list = []
    for p in invalidate:
        ap = str(Path(p).resolve())
        try:
            s.purge_path(ap)
        except MemoryOwnershipError as exc:
            refused_i.append([ap, str(exc)])
    if invalidate:
        console.print(f"[yellow]purged[/] {len(invalidate) - len(refused_i)} paths")
        # `-i` purges directly; the bridge-owned anchors it declined are counted
        # on the store and reported like the sync's own (26.2 r1 #b-1).
        _say_memory_anchors_kept(
            {"memory_anchors_kept": getattr(s, "memory_anchors_kept", 0) - kept0})

    if since:
        report = syncmod.sync_since(s, since, project_root=proot, semantic=semantic)
    elif flush_queue:
        # Single-flight: hook setups commonly fire `rmx sync --flush-queue`
        # from Stop, SubagentStop, SessionStart, etc. With the DuckDB
        # backend each invocation needs an exclusive write lock on
        # catalog.duckdb, so concurrent invocations pile up. The queue is
        # shared anyway — if another flush is already running it will drain
        # whatever this call would have. Skip the duplicate silently.
        import fcntl
        lock_path = s.root / "flush.lock"
        with lock_path.open("w") as lockf:
            try:
                fcntl.flock(lockf.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                console.print("[dim]flush already running — skipping[/]")
                return
            report = syncmod.flush_queue(
                s, project_root=proot, semantic=semantic,
            )
    elif files:
        report = syncmod.sync_files(s, [str(p) for p in files],
                                    project_root=proot, semantic=semantic)
    else:
        if not invalidate:
            raise click.ClickException(
                "give one of --files / --since / --flush-queue / --invalidate")
        report = {"added": 0, "updated": 0, "purged": len(invalidate) - len(refused_i),
                  "touched": 0}

    console.print(
        f"[green]synced[/] +{report['added']} ~{report['updated']} "
        f"-{report['purged']} (touched={report['touched']})"
    )
    _say_memory_anchors_kept(report)
    _say_anchors_removed(report)
    # After the batch: the healthy paths are synced, and every refused one is
    # named on stderr with exit 1 (the `sync` command's boundary turns this
    # into `Error: sync failed: ...`; 26.2 r2 #s2-1).
    # A GMD file refused per path (task 31.1 R2, `gmd_refused`) fails the command the same way.
    syncmod.raise_if_refused({"memory_ownership_errors":
                              refused_i + list(report.get("memory_ownership_errors") or []),
                              "gmd_refused": list(report.get("gmd_refused") or [])})


@main.group("queue", invoke_without_command=True)
@click.pass_context
def queue_cmd(ctx):
    """Show or manage the dirty (change) queue.

    Bare `rmx queue` lists pending paths; `rmx queue clear` empties it."""
    if ctx.invoked_subcommand is not None:
        return
    from refmatrix import sync as syncmod
    q = _root() / syncmod.QUEUE_FILE
    if not q.exists():
        console.print("[dim]queue is empty[/]")
        return
    for line in q.read_text().splitlines():
        if line.strip():
            console.print(line)


@queue_cmd.command("clear")
@click.option("--flush", is_flag=True,
              help="Drain AND process the queued paths (like `sync "
                   "--flush-queue`) instead of discarding them.")
@click.option("-y", "--yes", is_flag=True, help="Skip the confirmation prompt.")
def queue_clear(flush, yes):
    """Empty the dirty queue.

    Default DISCARDS the pending paths without ingesting them — just drops
    `dirty.queue`. Use this to abandon a stale backlog the daemon keeps
    re-attempting. `--flush` instead drains and syncs the paths (identical to
    `rmx sync --flush-queue`), so no pending work is lost.

    Note: this only touches the hook-populated change queue. It does NOT clear
    `stale_files` (tracked rows whose on-disk mtime drifted, or whose path
    vanished) — resolve those with `rmx sync` / `rmx vacuum`."""
    from refmatrix import sync as syncmod
    root = _root()
    q = root / syncmod.QUEUE_FILE

    if flush:
        # Reuse the daemon-routed flush the `sync` command already implements.
        ctx = click.get_current_context()
        ctx.invoke(sync, flush_queue=True)
        return

    # Discard path: dirty.queue is a plain hook-appended text file, never the
    # catalog — safe to unlink directly whether the daemon is up or down. The
    # daemon's next drain simply finds no file. No lock needed.
    if not q.exists():
        console.print("[dim]queue is empty[/]")
        return
    pending = [ln for ln in q.read_text().splitlines() if ln.strip()]
    if not pending:
        q.unlink()
        console.print("[dim]queue is empty[/]")
        return
    if not yes:
        click.confirm(
            f"Discard {len(pending)} pending path(s) without ingesting?",
            abort=True,
        )
    q.unlink()
    console.print(f"[green]cleared[/] {len(pending)} pending path(s) (discarded)")


@main.group()
def replica():
    """Read-replica (snapshot-tier) management.

    The writer stays pinned to one catalog slot (the `active` marker
    names it); writer rotation is dropped. Reads are served from a
    snapshot file (`catalog.read.duckdb`) the daemon regenerates shortly
    after each write op, so readers never contend on the writer's lock.
    `refresh` is now a no-op. DuckDB backend only."""


@replica.command("status")
def replica_status():
    """Show rotation state: writer + reader slots, file sizes, freshness."""
    from refmatrix import daemon as daemon_mod
    root = _root()
    if not daemon_mod.ping(root):
        raise click.ClickException(
            "daemon not running — replica is daemon-managed"
        )
    resp = daemon_mod.call(root, "replica_status", {}, timeout=10.0)
    if not resp.get("ok"):
        raise click.ClickException(resp.get("error", "daemon error"))
    r = resp["result"]
    if not r.get("enabled"):
        console.print(
            f"[yellow]replica disabled[/] ({r.get('reason') or 'no reason given'})")
        return
    console.print(f"[bold]writer slot:[/] {r['writer_slot']}  "
                  f"-> {r['writer_path']}")
    console.print(f"[bold]reader slot:[/] {r['reader_slot']}  "
                  f"-> {r['reader_path']}")
    console.print(
        f"[bold]A:[/] exists={r['a_exists']} "
        f"size={r['a_size']:,}    "
        f"[bold]B:[/] exists={r['b_exists']} "
        f"size={r['b_size']:,}"
    )
    console.print(
        f"[bold]refresh thread:[/] "
        f"{'[green]running[/]' if r['refresh_thread'] else '[red]stopped[/]'}"
    )
    last = r.get("last")
    if last:
        console.print(
            f"[bold]last refresh:[/] {last.get('refreshed_at', '?')} "
            f"({last.get('elapsed_ms', '?')} ms, "
            f"ok={last.get('ok', False)})"
        )
        if last.get("error"):
            console.print(f"[red]error:[/] {last['error']}")
    else:
        console.print("[dim]no refresh recorded yet[/]")


@replica.command("refresh")
def replica_refresh():
    """Force an immediate catch-up + slot swap. Returns size + latency."""
    from refmatrix import daemon as daemon_mod
    root = _root()
    if not daemon_mod.ping(root):
        raise click.ClickException(
            "daemon not running — replica is daemon-managed"
        )
    resp = daemon_mod.call(root, "replica_refresh", {}, timeout=120.0)
    if not resp.get("ok"):
        raise click.ClickException(resp.get("error", "daemon error"))
    r = resp["result"]
    if not r.get("enabled"):
        console.print(
            f"[yellow]replica disabled[/] ({r.get('reason') or 'no reason given'})")
        return
    if not r.get("ok"):
        raise click.ClickException(f"replica refresh failed: {r.get('error')}")
    mode = r.get("mode", "delta")
    applied = r.get("applied", 0)
    size = r.get("size_bytes")
    size_str = f", size={size:,} bytes" if size else ""
    console.print(
        f"[green]swapped[/] writer -> slot {r['writer_slot']} "
        f"(mode={mode}, applied={applied}, {r['elapsed_ms']} ms{size_str})"
    )


@replica.command("audit")
@click.option("--json", "as_json", is_flag=True,
              help="Print the raw report as JSON instead of a table.")
def replica_audit(as_json):
    """Detect drift between rotation slots: per-table row diffs + entity
    (partition,kind,name) collisions across slots A and B. Read-only;
    safe to run with or without the daemon up. Run periodically to catch
    drift before it accumulates."""
    import json as _json
    from refmatrix import daemon as daemon_mod
    root = _root()
    if daemon_mod.ping(root):
        resp = daemon_mod.call(root, "replica_audit", {}, timeout=30.0)
        if not resp.get("ok"):
            raise click.ClickException(resp.get("error", "daemon error"))
        report = resp["result"]
    else:
        # Daemon down — audit catalog files directly. Pure read-only ATTACH
        # is safe even when nobody owns the file lock.
        from refmatrix import replica_merge as rm
        a_path = root / "catalog.A.duckdb"
        b_path = root / "catalog.B.duckdb"
        if not (a_path.exists() and b_path.exists()):
            raise click.ClickException(
                f"missing slot file: a_exists={a_path.exists()} "
                f"b_exists={b_path.exists()}"
            )
        report = rm.audit_slots(a_path, b_path)
        report["enabled"] = True
        report["ok"] = True

    if as_json:
        click.echo(_json.dumps(report, indent=2))
        return
    if not report.get("enabled"):
        console.print(
            f"[yellow]replica disabled[/] ({report.get('reason') or 'no reason given'})")
        return
    drift = report.get("drift_detected")
    color = "red" if drift else "green"
    console.print(f"[{color}]drift_detected:[/] {drift}")
    a = report["a_counts"]
    b = report["b_counts"]
    console.print("\n[bold]Per-table row counts:[/]")
    for t in a:
        delta = b[t] - a[t]
        marker = "" if delta == 0 else f"  [yellow]Δ {delta:+d}[/]"
        console.print(f"  {t:18s}  A={a[t]:>8}  B={b[t]:>8}{marker}")
    e = report["entities"]
    console.print("\n[bold]Entity drift:[/]")
    console.print(f"  A-only ids:                  {e['a_only_ids']}")
    console.print(f"  B-only ids:                  {e['b_only_ids']}")
    console.print(f"  same-id, payload differs:    {e['same_id_diff_payload']}")
    console.print(f"  (p,k,n) collisions (id≠):    {e['pkn_collisions_different_ids']}")
    mc = report["memory_content"]
    console.print("\n[bold]memory_content drift:[/]")
    console.print(f"  A-only entity_ids:           {mc['a_only_entity_ids']}")
    console.print(f"  B-only entity_ids:           {mc['b_only_entity_ids']}")
    if drift:
        console.print("\n[dim]Run `rmx replica merge --dry-run` to preview "
                      "the recovery plan.[/]")


@replica.command("merge")
@click.option("--dry-run", is_flag=True,
              help="Build the merge plan and report counts WITHOUT writing "
                   "the merged catalog or touching the rotation.")
@click.option("--json", "as_json", is_flag=True,
              help="Print the raw report as JSON instead of a table.")
@click.option("--yes", is_flag=True,
              help="Skip the confirmation prompt. Required for non-dry-run "
                   "from non-interactive contexts.")
def replica_merge(dry_run, as_json, yes):
    """Drift recovery: merge rotation slots A and B into one canonical
    catalog and atomically install on both slots.

    Use when `rmx replica audit` reports drift that the daemon's facts.log
    replay can't heal — typically unlogged writes that landed only on the
    writer slot at the time. The merge:

      1. Drains in-flight read-replica connections.
      2. Locks the writer; CHECKPOINT + flush.
      3. Builds a merged catalog out-of-band.
      4. os.replace's both slots with the merged file.
      5. Resets both offset files to the post-merge log position.
      6. Reopens the writer on slot A; points the read symlink at B.

    Heavy operation: takes a few seconds for a multi-100-MB store. Block
    on the daemon for the duration."""
    import json as _json
    from refmatrix import daemon as daemon_mod
    root = _root()
    if not daemon_mod.ping(root):
        raise click.ClickException(
            "daemon not running — merge requires exclusive control of the "
            "catalog files. Start the daemon first."
        )

    if not dry_run and not yes:
        # Show a quick audit so the user has the drift in front of them.
        resp = daemon_mod.call(root, "replica_audit", {}, timeout=30.0)
        if resp.get("ok"):
            r = resp["result"]
            click.echo("About to merge slots. Current drift:")
            click.echo(f"  entities: A={r['a_counts']['entities']:,} "
                       f"B={r['b_counts']['entities']:,}")
            click.echo(f"  memory_content: A={r['a_counts']['memory_content']:,} "
                       f"B={r['b_counts']['memory_content']:,}")
            click.echo(f"  (p,k,n) collisions: "
                       f"{r['entities']['pkn_collisions_different_ids']}")
        if not click.confirm("Proceed with merge?", default=False):
            click.echo("aborted")
            return

    resp = daemon_mod.call(
        root, "replica_merge", {"dry_run": dry_run}, timeout=600.0,
    )
    if not resp.get("ok"):
        raise click.ClickException(resp.get("error", "daemon error"))
    report = resp["result"]
    if not report.get("enabled"):
        console.print(
            f"[yellow]replica disabled[/] ({report.get('reason') or 'no reason given'})")
        return
    if not report.get("ok"):
        raise click.ClickException(f"merge failed: {report.get('error')}")

    if as_json:
        click.echo(_json.dumps(report, indent=2))
        if report.get("vector_delete_error"):
            raise click.ClickException(f"replica merge: {report['vector_delete_error']}")
        return

    elapsed = report.get("elapsed_ms_total", report.get("elapsed_ms", 0))
    head = "DRY-RUN" if report.get("dry_run") else "MERGED"
    console.print(f"\n[bold green]{head}[/] in {elapsed} ms")

    a, b, m = report["a_counts"], report["b_counts"], report["merged_counts"]
    console.print("\n[bold]Per-table counts (A / B → merged):[/]")
    for t in a:
        delta_a = m[t] - a[t]
        delta_b = m[t] - b[t]
        console.print(
            f"  {t:18s}  {a[t]:>8} / {b[t]:>8} → {m[t]:>8}  "
            f"(Δa {delta_a:+d}, Δb {delta_b:+d})"
        )
    rm = report["remap"]
    console.print(
        f"\n[bold]Remap:[/] A-loser={rm['a_loser_count']} "
        f"B-loser={rm['b_loser_count']} "
        f"edge_cases={rm['fresh_alloc_edge_cases']}"
    )
    if report.get("re_embed"):
        console.print(f"[yellow]{rich_escape(report['re_embed'])}[/]")
    if report.get("vector_delete_error"):
        # Loud (exit non-zero), after the summary: the merge itself DID land.
        raise click.ClickException(f"replica merge: {report['vector_delete_error']}")
    if not report.get("dry_run"):
        console.print(
            f"\n[bold]writer:[/] slot {report['writer_slot']}, "
            f"log_end_offset={report['log_end_offset']:,}"
        )
        if report.get("target_size_bytes"):
            console.print(
                f"[bold]merged size:[/] "
                f"{report['target_size_bytes']:,} bytes"
            )


@replica.command("path")
def replica_path():
    """Print the absolute path of the *reader* slot file. CLI tools that
    want a lock-free read can open this file in read-only DuckDB mode.

    The reader path is the snapshot file (`catalog.read.duckdb`), which
    the daemon regenerates in place after each write — stable across
    writes, so the path does not change."""
    from refmatrix import daemon as daemon_mod
    root = _root()
    if daemon_mod.ping(root):
        resp = daemon_mod.call(root, "replica_status", {}, timeout=5.0)
        if resp.get("ok") and resp["result"].get("enabled"):
            print(resp["result"]["reader_path"])
            return
    # Daemon down — fall back to inferring from the active marker.
    marker = root / "active"
    active = marker.read_text().strip() if marker.exists() else "A"
    inactive = "B" if active == "A" else "A"
    print(str(root / f"catalog.{inactive}.duckdb"))


@main.group()
def curator():
    """gmd-curator coordination — watcher-populated queue + dispatch
    signals. Wired into SessionStart so Claude knows when the
    documentation graph needs the curator's attention.
    """


def _curator_verb(**kw) -> dict:
    """One `rmx_curator` call (task 3.7 #fam-refine-drain, C2)."""
    from refmatrix import verbs as _verbs
    try:
        return _verbs.curator(_root(), **kw)
    except _verbs.VerbError as e:
        raise click.ClickException(str(e)) from e


@curator.command("status")
@click.option("--drain", is_flag=True,
              help="Operator form: read at most --limit entries and drain only the "
                   "spool files whose every entry this call printed. The generated "
                   "hooks do NOT drain — the gmd-curator's `drain --token` does.")
@click.option("--quiet-when-empty", is_flag=True, default=True,
              help="Print nothing if the queue is empty (default on). "
                   "Useful from SessionStart so the hook is silent on "
                   "fresh repos.")
@click.option("--limit", default=10, type=int,
              help="Cap the path list shown in the summary (render only).")
@click.option("--json", "as_json", is_flag=True,
              help="Emit the status as JSON, including the `token` that "
                   "`rmx curator drain --token @<file>` takes back.")
@click.option("--max-entries", default=500, type=int, show_default=True,
              help="Read whole spool files, oldest first, up to this many entries.")
@click.option("--max-bytes", "max_bytes", type=int, default=None,
              help="UTF-8 byte cap of the summary line, whole paths only (render only). "
                   "Default: refmatrix.hook_budget's curator_status entry (it shares the "
                   "UserPromptSubmit scan command's budget with scan-prompt).")
def curator_status(drain: bool, quiet_when_empty: bool, limit: int, as_json: bool,
                   max_entries: int, max_bytes: "int | None"):
    """Summarize the curator queue for hook injection.

    Prints a single short paragraph suitable for SessionStart /
    UserPromptSubmit hook stdout so Claude sees pending curator work
    without paging through full file lists. `--drain` deletes only the spool
    files this status read: a flush that lands after it waits for the next one
    (task 3.7 #fam-refine-drain — the old drain deleted entries nobody read).
    """
    # `--drain` reads at most `--limit` entries (whole files) and drains only the files
    # whose every entry this call PRINTED (task 3.7 remedy r1 R-B1: the hook form drained
    # 15 entries after showing 10, so the curator's `status --json → drain --token`
    # flow never saw the 5).
    out = _curator_verb(action="status",
                        max_entries=min(limit, max_entries) if drain else max_entries)
    for w in out.get("warnings") or []:
        click.echo(f"rmx curator: {w}", err=True)
    root = _root()

    def _rel(p: str) -> str:
        try:
            return str(Path(p).resolve().relative_to(root.parent))
        except ValueError:
            return p
    rels = sorted({_rel(e["path"]) for e in out.get("entries") or [] if e.get("path")})
    shown = set(rels[:limit])
    cap: "int | None" = None
    if as_json:
        click.echo(json.dumps(out))
    elif not rels:
        if not quiet_when_empty:
            console.print("curator queue: empty")
    else:
        from refmatrix import hook_budget as _hb
        try:
            cap = _hb.resolve("curator_status", max_bytes)
        except ValueError as e:
            raise click.ClickException(str(e)) from e
        overflow = max(0, len(rels) - limit)
        left = (out.get("spool") or {}).get("remaining_files") or 0
        spool = f" ({left} more spool file(s) not read yet)" if left else ""
        # Plain stdout — hook surfaces this as additional Claude context. Task 25.1 R0b: the
        # line is fitted to `cap` bytes, WHOLE paths only, in its existing order (it printed
        # 1,885 B with 30 queued long paths, every prompt, inside the scan command).
        paths = [("" if i == 0 else ", ") + r for i, r in enumerate(rels[:limit])]
        paths[0] = (f"curator-queue: {len(rels)} curator-relevant file change(s) since "
                    f"last drain. Spawn `gmd-curator` (ingest mode) to cross-link, "
                    f"surface drift, and crystallize. Paths: ") + paths[0]
        tail = (f", +{overflow} more" if overflow else "") + spool
        blocks = paths + ([tail] if tail else [])

        def _trailer(dropped: int) -> str:
            not_shown = dropped - (1 if tail else 0) + overflow
            return (f"+{not_shown} more path(s) not shown within {cap} B{spool}; "
                    f"`rmx curator status --json` lists all")
        # One byte held back for click.echo's newline: the cap is on what is PRINTED.
        f = _hb.fit_blocks(blocks, max(1, cap - 1), trailer=_trailer)
        shown = set(rels[:min(f.kept, len(paths))])
        click.echo(f.text)
    if drain and out.get("token"):
        if as_json:
            done = list(out["token"])
        else:
            unshown = {e.get("file") for e in out.get("entries") or []
                       if e.get("path") and _rel(e["path"]) not in shown}
            done = [f for f in out["token"] if f not in unshown]
            kept = len(out["token"]) - len(done)
            if kept:
                # A kept file is data-safe but was a silent skip (task 3.7 remedy r2
                # R2-M1, CLAUDE.md#no-silent-failures): say how many and why, on stderr
                # so the hook's stdout context line is unchanged.
                click.echo(
                    f"rmx curator: kept {kept} spool file(s) not fully shown within "
                    f"--limit {limit}{f' / {cap} B' if cap else ''}; raise --limit or "
                    f"drain with "
                    f"`rmx curator drain --token @<status.json>`", err=True)
        if done:
            _curator_verb(action="drain", token=done)


def _expand_drain_token(values) -> "list[str]":
    """`--token NAME` (repeatable) and/or `--token @FILE`, FILE holding the output of
    `rmx curator status --json` (its `token`) or a JSON list of names."""
    names: list[str] = []
    for v in values:
        if not v.startswith("@"):
            names.append(v)
            continue
        path = Path(v[1:])
        try:
            doc = json.loads(path.read_text())
        except (OSError, json.JSONDecodeError) as e:
            raise click.ClickException(f"--token {v}: cannot read a status JSON ({e})") from e
        tok = doc.get("token") if isinstance(doc, dict) else doc
        if not isinstance(tok, list) or not all(isinstance(t, str) for t in tok):
            raise click.ClickException(f"--token {v}: no `token` list of spool file names")
        names.extend(tok)
    return names


@curator.command("drain")
@click.option("--token", multiple=True,
              help="A spool file name from `curator status --json` (repeatable), or "
                   "@FILE holding that JSON. Only those files are drained.")
def curator_drain(token):
    """Drain exactly the spool files a curator status token names.

    No token is an error — drain never deletes what nobody read (task 3.7
    #fam-refine-drain)."""
    names = _expand_drain_token(token)
    res = _curator_verb(action="drain", token=names or None)
    drained, missing = res.get("drained") or [], res.get("missing") or []
    console.print(f"[green]drained[/] {len(drained)} spool file(s)")
    if missing:
        click.echo(f"already gone (a concurrent drain took them): {', '.join(missing)}")


@curator.command("scan")
@click.option("--no-drain", is_flag=True,
              help="Leave the curator queue in place after scanning.")
@click.option("--dry-run", is_flag=True,
              help="Show candidates without enqueueing them.")
def curator_scan(no_drain, dry_run):
    """Lint queued GMD docs → file curation candidates into the refinement
    queue (no silent writes). The gmd-curator subagent drains + fixes them.
    Intended to run on the scheduler or on demand."""
    from refmatrix import gmd_curator
    root = _root()
    if dry_run:
        cands = gmd_curator.scan(root)
        if not cands:
            console.print("[dim]no curation candidates[/]")
            return
        for c in cands:
            console.print(f"[yellow]{c['kind']}[/] {c['path']}")
            console.print(f"  [dim]{c['detail'].strip()[:200]}[/]")
        console.print(f"\n[dim]{len(cands)} candidate(s) — run without --dry-run "
                      f"to enqueue[/]")
        return
    res = gmd_curator.scan_and_enqueue(root, drain=not no_drain)
    for w in res.get("warnings") or []:
        click.echo(f"rmx curator scan: {w}", err=True)
    console.print(f"[green]curator scan:[/] {res['candidates']} candidate(s) "
                  f"queued for review"
                  + (f" · drained the {res.get('files', 0)} spool file(s) it read"
                     if res["drained"] else ""))
    if res["candidates"]:
        console.print("[dim]review/accept in the UI Bus tab or `rmx bus` "
                      "refinement queue; dispatch the gmd-curator subagent to fix[/]")


# ---- weighted ranking -----------------------------------------------------


@main.command()
@click.option("--top", default=150, type=int, help="Number of concepts to include.")
@click.option("--symbol-like/--all", default=True,
              help="Filter to identifier-shaped names (default on).")
@click.option("--exclude-namespace", multiple=True, default=("keyword",),
              help="Drop concepts in these namespaces (default: keyword). "
                   "Note: import/ concepts are kept by default — they're useful "
                   "dependency signal for orientation.")
@click.option("--min-refs", default=2, type=int)
@click.option("--max-tokens", default=2000, type=int)
@click.option("--full", "include_noise", is_flag=True,
              help="Include noise-marked concepts.")
@click.option("--out", "-o", type=click.Path(path_type=Path), default=None,
              help="Write to file instead of stdout. Suggested: .refmatrix/PRIMER.md")
def primer(top, symbol_like, exclude_namespace, min_refs, max_tokens,
           include_noise, out):
    """Density-ranked map of the top-N reference-dense symbols. CLAUDE.md-friendly."""
    from refmatrix.primer import build_primer

    def _run(s):
        return build_primer(
            s,
            top_n=top,
            symbol_like_only=symbol_like,
            exclude_namespaces=tuple(exclude_namespace),
            min_refs=min_refs,
            max_tokens=max_tokens,
            include_noise=include_noise,
        )

    text = _replica_read(_run)
    if out:
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        Path(out).write_text(text)
        console.print(f"[green]wrote[/] {out}")
    else:
        click.echo(text)


def _read_stdin_text() -> str:
    """Read all of stdin, returning '' on any error / no data."""
    try:
        return sys.stdin.read()
    except Exception:
        return ""


def _resolve_query(
    positional: "str | None",
    text: "str | None" = None,
    prompt: "str | None" = None,
    *,
    stdin_json: bool = False,
    read_stdin: bool = True,
) -> str:
    """The query only; see `_resolve_query_env`."""
    return _resolve_query_env(positional, text, prompt, stdin_json=stdin_json,
                              read_stdin=read_stdin)[0]


def _resolve_query_env(
    positional: "str | None",
    text: "str | None" = None,
    prompt: "str | None" = None,
    *,
    stdin_json: bool = False,
    read_stdin: bool = True,
) -> "tuple[str, dict | None]":
    """Uniform query resolution for the read surfaces — `context`,
    `scan-prompt`, and `memory recall` — so they stop disagreeing on how a
    query is passed. Returns `(query, envelope)`; the envelope (or None) carries
    the hook's `session_id` to the telemetry row and the recall events.

    Precedence: positional arg > --text > --prompt > stdin. Stdin goes through
    the ONE hook-envelope reader (`stm.read_hook_envelope`, task 21.1 D9): with
    --stdin-json a non-object is an error (one stderr line, an
    `envelope-unreadable` row, then the `--stdin-json: invalid JSON on stdin`
    exit); without it, a JSON object is the envelope and anything else is raw
    prose (`fix the {braces` is a prompt, not an error). The prompt is the first
    of `stm.HOOK_PROMPT_KEYS` the envelope carries.

    `read_stdin=False` suppresses the implicit non-tty stdin read (so
    `context` / `memory recall` don't consume a pipe unless --stdin-json is
    explicit); an explicit --stdin-json still reads. The query is stripped;
    '' when nothing resolves."""
    from refmatrix import stm as stm_mod
    for cand in (positional, text, prompt):
        if cand and cand.strip():
            return cand.strip(), None
    if not (stdin_json or (read_stdin and not sys.stdin.isatty())):
        return "", None
    raw = _read_stdin_text()
    if not raw.strip():
        return "", None
    env = stm_mod.read_hook_envelope(raw, root=_root(), hook="stdin-json" if stdin_json
                                     else "stdin", require_session=False,
                                     prose_ok=not stdin_json)
    if stdin_json and env.envelope is None:
        raise click.ClickException("--stdin-json: invalid JSON on stdin")
    return env.prompt.strip(), env.envelope


@main.command("scan-prompt")
@click.argument("query", required=False)
@click.option("--text", default=None,
              help="Prompt text — alias of the positional QUERY; else read "
                   "from stdin.")
@click.option("--stdin-json", is_flag=True,
              help="Force-parse stdin as a UserPromptSubmit JSON envelope "
                   "({\"prompt\": ...}). A raw piped envelope is auto-detected "
                   "as JSON too, so the braces are no longer indexed as prose.")
@click.option("--max-tokens", default=2000, type=int)
@click.option("--per-concept-tokens", default=600, type=int)
@click.option("--max-concepts", default=5, type=int)
@click.option("--exclude-namespace", multiple=True, default=("keyword",),
              help="Drop noise namespaces (default: keyword). import/ is kept "
                   "so prompts mentioning module names get useful bundles.")
@click.option("--full", "include_noise", is_flag=True,
              help="Include noise-marked concepts when matching.")
@click.option("--format", "fmt", type=click.Choice(["text", "json"]), default="text")
@click.option("--degree", default=0, type=int, show_default=True,
              help="Seeded-PPR walk reach for the emitted bundles. DORMANT "
                   "(0) until the helix phase-2 measurement window closes — "
                   "then the hook config flips to --degree 1 (measured "
                   "token-neutral at hook budgets, ~70ms warm via the "
                   "adjacency cache).")
@click.option("--rank",
              type=click.Choice(["salience", "ppr", "enrich", "net", "assoc"]),
              default="ppr", show_default=True,
              help="Concept selection. 'ppr' (default) seeds local-push "
                   "personalized PageRank on the matched concepts and also "
                   "surfaces strongly-related concepts the prompt never named; "
                   "'enrich' walks the seeds (plus the session's STM focus) to "
                   "degree 2 and ranks by how many seeds independently reach "
                   "each node, rather than by diffused mass; 'net' links the "
                   "prompt's concepts (plus STM focus) into a core clique, "
                   "expands via graph edges AND tldr bodies, then keeps only "
                   "nodes more than one core member reached; "
                   "falls back to 'salience' if the walk can't seed. "
                   "'assoc' keeps the concepts whose overlap with the prompt's "
                   "documents is most SURPRISING (lift over base rate) rather "
                   "than most massive, which is the correction PPR's diffused "
                   "mass does not make; "
                   "'salience' ranks only the prompt's own matched concepts "
                   "(shape+idf+PageRank prior).")
@click.option("--content/--no-content", default=True, show_default=True,
              help="Prepend a content-ranked (BM25 idf + coverage) bundle over "
                   "ALL the prompt's terms, ahead of the per-concept graph "
                   "bundles. The per-concept view ranks by raw term frequency "
                   "within one term at a time, so it cannot prefer a document "
                   "covering several of the prompt's terms — on prose that "
                   "costs more than half the recall.")
@click.option("--content-tokens", default=600, type=int, show_default=True,
              help="Token budget for the content-ranked bundle. Counts against "
                   "--max-tokens, so the graph bundles get what is left.")
@click.option("--composite/--no-composite", default=True, show_default=True,
              help="Append a GMD topic-composite subgraph of the session's "
                   "current STM focus (the running aggregate of every "
                   "prompt+result), budgeted SEPARATELY from --max-tokens.")
@click.option("--composite-max-tokens", default=1200, type=int, show_default=True,
              help="Floor budget for the composite; autoscales up with session "
                   "depth to a ceiling (RMX_STM_COMPOSITE_TOKENS_MAX). "
                   "Independent of --max-tokens.")
@click.option("--composite-k", default=3, type=int, show_default=True,
              help="Max topic clusters rendered in the composite.")
@click.option("--no-composite-expand", "composite_no_expand", is_flag=True,
              help="Build the composite from STM focus only — skip long-term "
                   "graph expansion (no build_context calls).")
@click.option("--composite-every", default=1, type=int, show_default=True,
              help="Inject the composite only every Nth turn (env "
                   "RMX_STM_COMPOSITE_EVERY). 1 = every turn; higher throttles "
                   "the per-prompt injection. Focus graph still updates each "
                   "turn — only the emitted block is suppressed on skips.")
@click.option("--composite-intra-edges", default=3, type=int, show_default=True,
              help="Per-topic cap on GROUNDED intra-cluster edges (env "
                   "RMX_STM_COMPOSITE_INTRA_EDGES). Real typed graph verbs "
                   "(calls/defines/depends-on…) between focus members, replacing "
                   "the old weak co-occurs dump. 0 = drop the block.")
@click.option("--timeout", "timeout", type=float, default=5.0, show_default=True,
              help="Budget in seconds for the shared-worker rerank of the content "
                   "bundle (probe 1 s, score the rest); past it the BM25 order "
                   "stands. The generated UserPromptSubmit hook passes 5.")
@click.option("--max-bytes", "max_bytes", type=int, default=None,
              help="UTF-8 byte cap of the text output, whole blocks only, with a one-line "
                   "omitted trailer. Default: refmatrix.hook_budget's scan_prompt entry "
                   "(RMX_HOOK_BUDGET_BYTES overrides). Text format only.")
def scan_prompt_cmd(query, text, max_tokens, per_concept_tokens, max_concepts,
                    exclude_namespace, include_noise, fmt, stdin_json, rank,
                    degree,
                    composite, composite_max_tokens, composite_k,
                    composite_no_expand, composite_every,
                    composite_intra_edges, content, content_tokens, timeout, max_bytes):
    """Read a prompt; emit context bundles for symbols it mentions.

    Designed for the Claude Code UserPromptSubmit hook. Output goes to stdout,
    which Claude Code injects as additional context for the turn. Accepts the
    prompt as a positional QUERY, --text, or stdin (raw prose or a JSON
    envelope — auto-detected).

    Also appends (default on) a GMD topic-composite subgraph of the session's
    current focus — a running aggregate of every prompt+result — with its own
    autoscaling token budget, so it never robs the prompt-symbol context.
    """
    from refmatrix.scan import scan_prompt
    from refmatrix import hook_budget as _hb, stm as stm_mod, telemetry as _tel
    from refmatrix.context import annotate_items

    # Task 25.1 R0b: the text render is byte-capped (a JSON render is a structured answer, not
    # a hook payload, so a cap is refused there rather than silently ignored).
    if fmt == "json":
        if max_bytes is not None:
            raise click.ClickException("--max-bytes caps the text format; drop it or "
                                       "use --format text")
        cap = None
    else:
        try:
            cap = _hb.resolve("scan_prompt", max_bytes)
        except ValueError as e:
            raise click.ClickException(str(e)) from e

    # Positional QUERY > --text > stdin (JSON envelope auto-detected).
    prompt, envelope = _resolve_query_env(query, text, stdin_json=stdin_json,
                                          read_stdin=True)
    if not prompt.strip():
        return
    composite_root = _root() if composite else None
    # Task 21.1 R4/R9: the row's and the events' session, resolved ONCE (the hook's
    # envelope first; null when nothing resolves — never the newest ring).
    session = _tel.resolve_event_session(_root(), envelope)
    # Task 31.5 S0 (release A, 2026-11-15): the injection capture's switch and mode, read ONCE
    # per call. A JSON render is an answer, not a hook payload: never captured (R0.3).
    capture = _tel.capture_state(_root()) if fmt == "text" else None
    capture_mode = capture.mode if capture is not None else None
    # Task U1 D3-D7: the hold-out plan, read ONCE when the call starts (None unless this is the
    # hook's text payload). With the store's rate above 0 and no record possible, it already
    # said so on stderr (which the generated command discards, so the row counts it too, T5).
    from refmatrix import use_observations as _uo
    uo_plan = (_uo.plan(_root(), channel="scan_prompt", invocation=_tel.invocation_source(),
                        session=session) if fmt == "text" else None)
    gate = _uo.gate_terms(prompt) if uo_plan is not None else []

    def _run(s):
        trace: dict = {}
        with log_query(s, kind="scan", body=prompt[:200], source="scan-prompt",
                       session=session) as tlog:
            result = scan_prompt(
                s, prompt,
                max_tokens=max_tokens,
                per_concept_tokens=per_concept_tokens,
                max_concepts=max_concepts,
                rank=rank,
                degree=degree,
                exclude_namespaces=tuple(exclude_namespace),
                include_noise=include_noise,
                fmt=fmt,
                composite=composite,
                composite_root=composite_root,
                composite_k=composite_k,
                composite_expand=not composite_no_expand,
                composite_max_tokens=composite_max_tokens,
                content=content,
                content_tokens=content_tokens,
                composite_every=composite_every,
                composite_intra_edges=composite_intra_edges,
                rerank_timeout=timeout,
                trace=trace,
                # One byte held back for the newline click.echo writes below: the cap is
                # on what the hook PRINTS (2026-11-13: a text of exactly `cap` bytes was
                # cap+1 on the wire).
                max_bytes=None if cap is None else max(1, cap - 1),
                capture=capture_mode,
            )
            tlog.cardinality = result.count("=== context for") if result else 0
            # bug-325: the call's successor substitutions and supersedes cycles, on its row
            # (the generated command discards stderr, so a cycle is COUNTED here).
            sup = trace.get("supersede") or {}
            tlog.extra.update({f"supersede_{k}": int(v) for k, v in sup.items()})
            # The item rows' partitions, read on the store that served them (R10).
            annotate_items(s, trace.get("retrieved") or [])
            annotate_items(s, trace.get("delivered") or [])
            held: list = []
            if uo_plan is not None and result:
                result, held = _scan_holdout(s, uo_plan, result, trace, gate)
            if uo_plan is not None and uo_plan.skip:
                tlog.extra["holdout_skipped"] = uo_plan.skip
            if held:
                tlog.extra["held_out"] = len(held)
        return result, trace, tlog.query_id, held

    out, trace, qid, held = _replica_read(_run)
    payload = None
    if out:
        click.echo(out)
        payload = (out + "\n").encode("utf-8")
    # R11: the scan_prompt channel's ONE emission, after the payload is written; the phase
    # inputs come from ONE pre-prompt state read (R9), never a second read of live files.
    # bug-268 (2026-11-15): a focus graph of the wrong shape raised here, after the payload,
    # and the call exited 1 with no events; it is now counted (`stm_error`), never raised.
    root = _root()
    phase, stm_error = stm_mod.phase_fields_checked(root, session, prompt, t0=_PROC_WALL_T0,
                                                    prompt_time=True)
    obs = None
    if uo_plan is not None:
        # D2b: the activity mode over the ring as it stood before this prompt.
        mode, mode_n = _uo.mode_counts(root, session, phase.get("stm_events_n"))
        obs = uo_plan.obs(cue_n=len(gate), mode=mode, mode_n=mode_n)
    _tel.emit_call(root, channel="scan_prompt", invocation=_tel.invocation_source(),
                   session=session, query_id=qid,
                   retrieved=trace.get("retrieved") or [],
                   delivered=(trace.get("delivered") or []) if payload else [],
                   payload=payload, block_id=_tel.RECALL_BLOCK_IDS["scan_prompt"],
                   # bug-348: a hold-out that cut every section (the content bundle is cut
                   # whole too now) prints nothing, and its held_out rows are still the
                   # observation; `held` is empty whenever no hold-out ran.
                   phase=phase, held=held, obs=obs)
    if capture_mode is not None:
        # Task 31.5 R0.2: ONE capture record per call, after the payload is printed. The
        # outcome lives on the record; the query.log row is already written (R0.2-outcome).
        cap_info = trace.get("capture") or {}
        _tel.write_capture(root, channel="scan_prompt", invocation=_tel.invocation_source(),
                           session=session, query_id=qid, prompt=prompt, budget_bytes=cap,
                           max_tokens=max_tokens, payload=payload, mode=capture_mode,
                           blocks=cap_info.get("blocks") or [],
                           blocks_error=cap_info.get("error"),
                           capture_built=int(cap_info.get("built") or 0),
                           build_ms=float(cap_info.get("build_ms") or 0.0),
                           composite_error=trace.get("composite_error"),
                           stm_error=stm_error, t0=time.perf_counter())


def _scan_holdout(s, plan, result: str, trace: dict, gate: "list[str]") -> "tuple[str, list]":
    """Task U1 D2/D3 on scan-prompt's text payload: the cue and path of every delivered item
    (ONE read on the snapshot `s` the call already holds), then the plan's chosen items cut out
    of the payload, nothing in their place. `trace["delivered"]` becomes what stays (offsets
    moved); returns (the payload text, the withheld items with their retrieved rank)."""
    from refmatrix import use_observations as _uo
    delivered = trace.get("delivered") or []
    # The concepts the scan already resolved its candidates to (`match_concepts`), so the cue
    # costs no second concept lookup; only the items' paths are read.
    resolved = trace.get("concepts") or {}
    term_ids, name_ids = _uo.cue_from_resolved(gate, resolved)
    _t, _n, paths = _uo.cue_and_paths(
        s, [], [], [i for it in delivered if (i := it.get("entity_id")) is not None])
    _uo.set_paths(delivered, paths, Path(s.root).parent)
    _uo.annotate(delivered, term_ids=term_ids, name_ids=name_ids,
                 names=_uo.name_map((n, c) for n, (c, _tok) in resolved.items()), terms=gate)
    chosen = plan.select(delivered)
    if not chosen:
        return result, []
    base = result.encode("utf-8")
    # L291 (1) B1: a symbol section whose every item is withheld goes whole (`section_cut`).
    sections = [tuple(c) for it in delivered if (c := it.get("section_cut"))]
    # L298 (2): a group whose every entry is withheld goes with its label.
    sections += [(int(it["offset_bytes"]) + int(g[0]), int(it["offset_bytes"]) + int(g[0])
                  + int(g[1])) for it in delivered
                 if (g := it.get("group_cut")) and it.get("offset_bytes") is not None]
    gone: list = []
    payload, kept, done = _uo.withhold(base, delivered, chosen, extra=sections, applied=gone)
    # L317 (bug-348): a kept pathless anchor whose every entry went is cut with its section, as
    # rate 0 drops a bundle with nothing left to show: retrieved, not delivered, not held out.
    drop = _uo.emptied_anchors(delivered, done)
    held_idx = done
    if drop:
        gone = []
        payload, kept, done = _uo.withhold(base, delivered, sorted(set(done) | set(drop)),
                                           extra=sections, applied=gone)
        held_idx = [i for i in done if i not in set(drop)]
    held = _uo.held_rows(delivered, held_idx, trace.get("retrieved") or [])
    if done:
        # L291 (1) B1 the tier headers name no removed section; L291 (9) M1 the footers count
        # what is left. Both edit the cut payload (the kept items' offsets move with them).
        payload, kept = _uo.apply_edits(
            payload, kept, _uo.header_edits(payload, delivered, gone)
            + _uo.footer_edits(base, payload, delivered, done, gone))
    trace["delivered"] = kept
    return payload.decode("utf-8"), held


@main.command("top")
@click.argument("concept")
@click.option("--type", "linkage", default="mentions")
@click.option("-k", default=10, type=int)
def top(concept, linkage, k):
    """Top-K entities by weight under (linkage, concept)."""
    res = _graph_verb(action="top", concept=concept, linkage=linkage, k=k)
    _render_rows_table(("entity", "kind", "weight"),
                       [(r.get("name") or "?", r.get("kind") or "", f"{r['weight']:g}")
                        for r in res.get("rows") or []])


@main.command("locate")
@click.argument("terms", nargs=-1)
@click.option("-f", "--file", "filename", default=None,
              help="Filename to locate (basename only; a path is reduced to "
                   "its basename).")
@click.option("-n", "limit", default=10, type=int, show_default=True,
              help="Max number of full paths to return.")
@click.option("--json", "as_json", is_flag=True,
              help="JSON output (paths + scores + why).")
def locate(terms, filename, limit, as_json):
    """Locate full filesystem paths by FILENAME and/or keywords/concepts.

    Searches every live store. A positional token that looks like a filename
    (has an extension, no slash) becomes the filename filter; the remaining
    tokens are keywords/concepts that rank the results by relevance. `-f` sets
    the filename explicitly.

    \b
    Examples:
      rmx locate cli.py                 # where is cli.py
      rmx locate ingest semantic        # files most about these concepts
      rmx locate store.py partition     # store.py ranked by 'partition' relevance
    """
    import re as _re

    keywords: list[str] = []
    fname = filename
    for t in terms:
        looks_file = "/" not in t and bool(_re.match(r'^[\w.\-]+\.\w+$', t))
        if looks_file and fname is None:
            fname = t
        else:
            keywords.append(t)
    if fname and "/" in fname:
        fname = Path(fname).name
    if not fname and not keywords:
        raise click.ClickException("give a filename and/or keywords to locate")

    from refmatrix import verbs as _verbs
    res = _verbs.locate(_root(), file=fname, keywords=keywords, n=limit)
    rows = res["results"]
    skipped = res.get("skipped") or []
    # A store that could not be searched is said so, in every mode — a busy
    # daemon used to turn into "no matches" (ch-bsd plan-3 r3 #b-2).
    suffix = _echo_skipped(skipped)
    if as_json:
        console.print_json(data=res)
        return
    if not rows:
        console.print(f"[yellow]no matches[/]{suffix}")
        return
    for r in rows:
        click.echo(r["path"])


# ---- hook installation ----------------------------------------------------


@main.command()
@click.argument("path", type=click.Path(exists=True, path_type=Path), default=".")
@click.option("--semantic", is_flag=True, help="Run Python semantic enrichment on each batch.")
@click.option("--debounce", default=500, type=int, help="Debounce window in ms (default 500).")
def watch(path, semantic, debounce):
    """Watch a directory and sync on debounced batches of changes. Ctrl-C to stop."""
    from refmatrix.watch import run_watcher

    s = _store()
    project_root = Path(path).resolve()
    console.print(
        f"[green]watching[/] {project_root} "
        f"(debounce={debounce}ms, semantic={semantic})"
    )
    console.print("[dim]Ctrl-C to stop[/]")

    def on_batch(paths, report):
        console.print(
            f"[cyan]synced[/] {len(paths)} path(s) "
            f"+{report['added']} ~{report['updated']} -{report['purged']}"
        )
        _say_memory_anchors_kept(report)
        _say_anchors_removed(report)        # L305 / L325 (3): every route
        # Paths refused per path (a memory's unreadable row, 26.2; a refused GMD file, task
        # 31.1 R2): named on the terminal through the one accessor. The foreground watcher
        # keeps running; the refused file is refused again on its next event.
        from refmatrix.sync import refusal_summary, sync_refusals
        refused = sync_refusals(report)
        if refused:
            click.echo(f"Error: watch flush failed: {refusal_summary(refused)}", err=True)

    try:
        run_watcher(s, project_root, semantic=semantic,
                    debounce_ms=debounce, on_batch=on_batch)
    except RuntimeError as e:
        raise click.ClickException(str(e))
    console.print("[yellow]watcher stopped[/]")


@main.command("projects")
@click.option("--footprint", is_flag=True,
              help="Add per-store disk usage (slower — stats every store).")
@click.option("--format", "fmt", type=click.Choice(["text", "json"]),
              default="text")
def projects_cmd(footprint, fmt):
    """List all refmatrix projects on this machine: name, store root,
    daemon + supervision state. CLI twin of the MCP rmx_projects tool
    (same verb underneath)."""
    from refmatrix import verbs as _verbs
    rows = _verbs.projects(_root(), footprint=footprint)["projects"]
    if fmt == "json":
        click.echo(json.dumps(rows, indent=2, default=str))
        return
    t = Table("project", "root", "daemon", "supervised",
              *(("disk",) if footprint else ()))
    for r in rows:
        d = r.get("daemon") or {}
        lc = r.get("launchd") or {}
        daemon_txt = (f"up pid={d.get('pid')} {d.get('rss_mb', '?')}MB"
                      if d.get("up") else "down")
        sup = "yes" if lc.get("loaded") else (
            "installed" if lc.get("installed") else "no")
        cells = [r.get("name", "?"), r.get("root", "?"), daemon_txt, sup]
        if footprint:
            fp = r.get("footprint") or {}
            cells.append(str(fp.get("total_h") or fp.get("total") or "?"))
        t.add_row(*cells)
    console.print(t)


@main.command("install-hooks")
@click.option("--git/--no-git", default=True, help="Install git hooks.")
@click.option("--claude/--no-claude", default=True, help="Install Claude Code hook config.")
@click.option("--briefing/--no-briefing", default=True,
              help="Write .refmatrix/CLAUDE.md so Claude knows rmx is here.")
@click.option("--agent-env/--no-agent-env", default=True,
              help="Write ~/.claude/agent-bashrc.sh (rmx helper functions, "
                   "RMXGREP_MODE) and wire BASH_ENV into the settings env "
                   "block so every agent/subagent shell sources it.")
@click.option("--search/--no-search", default=True,
              help="Install the search hooks: the grep/rg→rmxgrep rewrite "
                   "guard (PreToolUse Bash) and the Grep-tool teach ping "
                   "(PostToolUse Grep), so every agent search feeds the "
                   "graph. Scripts land in ~/.claude/hooks.")
@click.option("--apply", is_flag=True,
              help="Actually write files. Without this flag, prints what would happen.")
@click.option("--force", is_flag=True, help="Overwrite existing files.")
@click.option("--scope", type=click.Choice(["project", "user"]), default="project",
              help="For Claude hooks: write to .claude/settings.json (project, "
                   "committed) or print a snippet for ~/.claude/settings.json (user).")
@click.option("--memory-hooks/--no-memory-hooks", default=True,
              help="SessionStart/UserPromptSubmit/PreCompact memory recall + "
                   "the memory-bridge catch-up.")
@click.option("--primer/--no-primer", default=True,
              help="Regenerate .refmatrix/PRIMER.md at SessionStart.")
@click.option("--scan-prompt/--no-scan-prompt", default=True,
              help="UserPromptSubmit scan-prompt + focus input capture.")
@click.option("--enforce/--no-enforce", "enforce", default=None,
              help="Emit the cat-herder enforcement hooks (enforce-test-to-file, "
                   "enforce-rmx-grep, adr-gate, p20-0 compile). Default: each "
                   "one when its script exists under .claude/.")
@click.option("--composite-every", type=int, default=3, show_default=True,
              help="scan-prompt --composite-every N (0 = off).")
@click.option("--precompact-checkpoint/--no-precompact-checkpoint", default=True,
              help="PreCompact `rmx save-state --precompact --no-sync --timeout N`: save "
                   "state (with promote), then print the one-line summary instruction. Off: "
                   "`rmx handoff precompact` prints the instruction only, naming the newest "
                   "save-state.")
@click.option("--stop-promote/--no-stop-promote", default=True,
              help="Stop runs `rmx focus summarize --promote`.")
@click.option("--resume-focus", type=int, default=15, show_default=True,
              help="SessionStart(resume) `rmx focus context --top N` (0 = off).")
@click.option("--instructions", "instructions_opt", default=None, metavar="EVENTS",
              help="Comma-separated events whose instruction entries are rendered "
                   "(PreCompact, SessionStart, InstructionsLoaded: the compaction marker and "
                   "the instruction ledger's `rules loaded` writer, task-I1.b2; PreToolUse, "
                   "PostToolUse: the dispatcher `rules fire`, whose SessionStart entry reports "
                   "counted hook failures, task-I1.b3). Any listed event also counts the STM "
                   "capture hooks' failures instead of masking them. Recorded in "
                   ".claude/rmx-hooks.json; a later --apply without it keeps the recorded "
                   "list. An empty value or `none` turns them off.")
@click.option("--roster", "roster_opt", default=None, metavar="all|none|NAMES",
              help="Compose this project (task-H1.c): `all`, `none`, or comma-separated "
                   "agent and command names. Recorded in .claude/rmx-hooks.json with the "
                   "detected stacks; a later --apply without it keeps the recorded roster. "
                   "A project with no roster is not composed.")
@click.option("--check", "check_only", is_flag=True,
              help="Diff the installed .claude/settings.json against what this "
                   "version generates under the recorded flags "
                   "(.claude/rmx-hooks.json). Exit 1 on drift. Writes nothing.")
def install_hooks(git, claude, briefing, agent_env, search, apply, force, scope,
                  memory_hooks, primer, scan_prompt, enforce, composite_every,
                  precompact_checkpoint, stop_promote, resume_focus, instructions_opt,
                  roster_opt, check_only):
    """Install, preview, or verify the hooks that keep refmatrix in sync.

    The generated block is the ONLY source of a project's rmx hooks: `--apply`
    writes it (and records the flags), `--check` proves the installed file
    still equals it. Hand-edited hooks are drift, and drift is a failed check."""
    from refmatrix import compose, stacks
    from refmatrix import hooks as hooks_mod
    from refmatrix import instructions

    root = _root()
    project_root = root.parent
    if check_only and roster_opt is not None:
        raise click.UsageError("--roster records a composition; --check writes nothing "
                               "(run --apply --roster first)")
    if roster_opt is not None and scope != "project":
        # bsd-h1c1 r1 M3 (L332): a composition is a project's; at user scope it was ignored
        # with exit 0
        raise click.UsageError("--roster composes a project; it cannot be used with "
                               "--scope user")
    if check_only:
        # The report is printed in both cases: a clean check still lists the local files
        # (task-I1.b1 #d5), and agent/command drift is printed without failing (#agents-leg).
        rep = hooks_mod.check_all(project_root)
        settings = project_root / '.claude' / 'settings.json'
        if rep.ok:
            console.print(f"[green]hooks in sync[/] {settings}")
            if rep.text:
                click.echo(rep.text)
            return
        # Name the leg that drifted (bsd-i1b1 r1 #m-1): settings.json only when it did.
        if not rep.settings_ok:
            console.print(f"[red]hooks drift[/] {settings}")
        if not rep.artifacts_ok:
            console.print("[red]instruction artifacts out of sync[/] (below)")
        click.echo(rep.text)
        raise SystemExit(1)
    try:
        plan = hooks_mod.install(
            project_root=project_root, refmatrix_root=root,
            git=git, claude=claude, briefing=briefing, scope=scope,
            apply=apply, force=force, agent_env=agent_env, search=search,
            memory_hooks=memory_hooks, primer=primer, scan_prompt=scan_prompt,
            composite_every=composite_every or None,
            precompact_checkpoint=precompact_checkpoint, stop_promote=stop_promote,
            resume_focus=resume_focus or None, enforce=enforce,
            # task-I1.b #c-flag: None keeps the recorded list; an explicit value replaces it.
            instructions=hooks_mod.parse_instruction_events(instructions_opt),
            # task-H1.c D1: None keeps the recorded roster; a value records it.
            roster=roster_opt)
    except (instructions.CompileRefused, compose.ComposeRefused, compose.ComposeAtHome,
            stacks.DetectionError) as exc:
        # task-I1.b1 #d3, task-H1.c D1/D2/D5/D6: a refused unit or composition, or a stack
        # detection that could not run, is loud (stderr names each file and cause, exit 1)
        # and nothing was written.
        raise click.ClickException(str(exc)) from exc
    except ValueError as exc:
        # An unknown --instructions event, or a flags file whose recorded list cannot be read
        # (task-I1.b2): exit 1 with the cause, nothing written.
        raise click.ClickException(" ".join(str(exc).split())) from exc
    for line in plan:
        # soft_wrap: a plan line is one line whatever the terminal width (a detection line's
        # stack and cause stay together in a captured log)
        console.print(line, soft_wrap=True)


# ---- index repair ---------------------------------------------------------


@main.command("repair-index")
@click.option("--entities", "entities", is_flag=True,
              help="Rebuild the entities table's PRIMARY KEY / UNIQUE constraints "
                   "and secondary indexes in-band (the 2026-09-14 phantom-leaf "
                   "recipe). Daemon-routed when the daemon is up; offline "
                   "otherwise. Aborts on real duplicate rows.")
@click.option("--fragments", "fragments", is_flag=True,
              help="Rebuild every bitmap fragment so each bit sits in its entity's "
                   "partition (bug-105): moves foreign bits, restores bits only in "
                   "entity_links, drops bits of deleted entities into a manifest under "
                   ".refmatrix/backups/. Daemon-routed when the daemon is up.")
@click.option("--dry-run", "dry_run", is_flag=True,
              help="With --fragments: report the counts and write the manifest, change "
                   "nothing.")
def repair_index(entities: bool, fragments: bool, dry_run: bool):
    """Drop + recreate idx_entity_links_lk_concept to fix DuckDB secondary
    index drift. Daemon does this on every startup; this command is for
    triage when the index drifts mid-session ('Failed to delete all rows
    from index' fatals). Stops the daemon, repairs, restarts.

    --entities rebuilds the entities table instead (in-band through the
    daemon's `repair_entities` op; boot runs the same rebuild on its own
    when `.refmatrix/repair.needed` exists)."""
    from refmatrix import daemon as daemon_mod
    root = _root()
    if fragments:
        from refmatrix import verbs as _verbs
        try:
            _verbs.require_daemon(root)
            daemon_up = True
        except _verbs.VerbBusyError as e:
            raise click.ClickException(f"{e} — repair skipped; retry when the daemon is idle")
        except _verbs.VerbAbsentError:
            daemon_up = False
        if daemon_up:
            resp = daemon_mod.call(root, "repair_fragments", {"dry_run": dry_run},
                                   timeout=600.0, retries=0)
            if not resp.get("ok"):
                raise click.ClickException(resp.get("error", "daemon error"))
            rep = resp["result"]
        else:
            s = _store_rw()
            try:
                rep = s.repair_fragments(dry_run=dry_run, manifest_dir=root / "backups")
            finally:
                s.close()
        mode = "dry run — nothing changed" if rep["dry_run"] else "applied"
        console.print(
            f"[green]fragments repair[/] ({mode}): rows {rep['rows_before']}->"
            f"{rep['rows_after']} changed={rep['rows_changed']} kept={rep['kept']} "
            f"moved={rep['moved']} added_from_links={rep['added_from_links']} "
            f"dropped_dead={rep['dropped_dead']} "
            f"dropped_dead_concept={rep['dropped_dead_concept']} "
            f"links_skipped={rep['links_skipped']} "
            f"links_dead_concept={rep['links_dead_concept']} "
            f"links_dead_entity={rep['links_dead_entity']}")
        # r2 #s2-1: a directory the repair could not read is left in place — say so.
        for d in rep.get("unread_dirs") or []:
            console.print(f"  [yellow]unread, left in place:[/] {d}")
        if rep.get("manifest"):
            console.print(f"  manifest: {rep['manifest']}")
        return
    if entities:
        from refmatrix import verbs as _verbs
        from refmatrix.store import RepairAbort
        # Busy is not absent (ch-bsd plan-4 r1 #b-2): the offline branch may
        # only run when NO daemon exists; a busy one holds the writer.
        try:
            _verbs.require_daemon(root)
            daemon_up = True
        except _verbs.VerbBusyError as e:
            raise click.ClickException(f"{e} — repair skipped; retry, or `rmx daemon "
                                       f"restart` (boot runs a queued repair)")
        except _verbs.VerbAbsentError:
            daemon_up = False
        if daemon_up:
            resp = daemon_mod.call(root, "repair_entities", {}, timeout=600.0)
            if not resp.get("ok"):
                raise click.ClickException(resp.get("error", "daemon error"))
            rep = resp["result"]
        else:
            s = _store_rw()
            try:
                rep = s.rebuild_entities_indexes()
            except RepairAbort as e:
                raise click.ClickException(f"repair aborted: {e}")
            finally:
                s.close()
            daemon_mod.repair_marker_path(root).unlink(missing_ok=True)
        console.print(
            f"[green]rebuilt entities[/] rows={rep.get('rows')} "
            f"indexes={rep.get('indexes')} constraints={', '.join(rep.get('constraints', []))}")
        return
    daemon_was_up = daemon_mod.ping(root)
    if daemon_was_up:
        console.print("[yellow]stopping daemon...[/]")
        try:
            daemon_mod.call(root, "stop", {}, timeout=10.0)
        except Exception:
            pass
        # Best-effort wait for daemon to actually go down.
        import time as _time
        for _ in range(30):
            if not daemon_mod.ping(root):
                break
            _time.sleep(0.2)
    s = _store()
    r = s.repair_entity_links_index()
    s.close()
    console.print(
        f"[green]repaired[/] idx_entity_links_lk_concept "
        f"(rows={r.get('row_count', '?')})"
    )
    if daemon_was_up:
        console.print("[yellow]restarting daemon...[/]")
        pid = daemon_mod.spawn_daemon(root)
        console.print(f"[green]daemon up pid={pid}[/]")


# ---- cli invocation log ---------------------------------------------------


@main.command("cli-log")
@click.option("--tail", "-n", type=int, default=20,
              help="Show last N invocations (default 20). Ignored with --summary.")
@click.option("--grep", "-g", "pattern", default=None,
              help="Substring match against the joined argv.")
@click.option("--summary", "-s", is_flag=True,
              help="Print aggregate stats instead of records.")
@click.option("--since", default=None,
              help="ISO timestamp prefix filter, e.g. 2026-05-26 or 2026-05-26T10.")
@click.option("--errors", "errors_only", is_flag=True,
              help="Only show invocations with non-zero exit_code.")
@click.option("--json", "as_json", is_flag=True,
              help="Emit raw JSONL instead of formatted output.")
def cli_log(tail: int, pattern: str | None, summary: bool, since: str | None,
            errors_only: bool, as_json: bool):
    """Inspect the rmx CLI invocation log (.refmatrix/cli.log).

    Each line records: ts, argv, cwd, exit_code, latency_ms, error, pid.
    Disable logging with REFMATRIX_NO_TELEMETRY=1."""
    from refmatrix.telemetry import read_cli_log, summarize_cli_log

    root = _root()

    if summary:
        stats = summarize_cli_log(root, since=since)
        if as_json:
            console.print(json.dumps(stats, indent=2))
            return
        if stats.get("total", 0) == 0:
            console.print("[yellow]no cli.log entries[/]")
            return
        console.print(f"[bold]total:[/] {stats['total']}  "
                      f"[bold]errors:[/] {stats['error_count']} "
                      f"({stats['error_rate']*100:.1f}%)  "
                      f"[bold]nonzero exits:[/] "
                      f"{stats.get('nonzero_exit_rate', 0.0)*100:.1f}%")
        _oc = stats.get("by_outcome") or {}
        if _oc:
            console.print("[bold]outcomes:[/] " + "  ".join(
                f"{k}={_oc[k]}"
                for k in ("ok", "empty", "consumer-closed", "error")
                if _oc.get(k)))
        console.print(f"[bold]latency ms:[/] p50={stats['latency_p50_ms']} "
                      f"p95={stats['latency_p95_ms']} "
                      f"p99={stats['latency_p99_ms']} "
                      f"max={stats['latency_max_ms']}")
        t = Table(title="by subcommand", show_header=True)
        t.add_column("subcommand"); t.add_column("count", justify="right")
        for sub, c in list(stats["by_subcommand"].items())[:20]:
            t.add_row(sub, str(c))
        console.print(t)
        t = Table(title="top invocations", show_header=True)
        t.add_column("argv"); t.add_column("count", justify="right")
        for argv_str, c in stats["top_invocations"]:
            t.add_row(argv_str, str(c))
        console.print(t)
        if stats["error_examples"]:
            t = Table(title="recent errors", show_header=True)
            t.add_column("ts"); t.add_column("argv"); t.add_column("error")
            for e in stats["error_examples"]:
                t.add_row(e.get("ts") or "", " ".join(e.get("argv") or []),
                          e.get("error") or "")
            console.print(t)
        return

    rows = read_cli_log(root, since=since)
    if pattern:
        rows = [r for r in rows if pattern in " ".join(r.get("argv") or [])]
    if errors_only:
        rows = [r for r in rows if r.get("exit_code", 0) != 0]
    rows = rows[-tail:] if tail > 0 else rows

    if as_json:
        for r in rows:
            console.print(json.dumps(r))
        return

    if not rows:
        console.print("[yellow]no matching entries[/]")
        return

    t = Table(show_header=True)
    t.add_column("ts"); t.add_column("argv"); t.add_column("exit", justify="right")
    t.add_column("ms", justify="right"); t.add_column("error")
    for r in rows:
        argv = " ".join(r.get("argv") or [])
        code = r.get("exit_code", 0)
        code_str = f"[red]{code}[/]" if code else str(code)
        t.add_row(
            r.get("ts") or "",
            argv,
            code_str,
            str(r.get("latency_ms") or 0),
            r.get("error") or "",
        )
    console.print(t)


# ---- unified log access --------------------------------------------------

# name -> (filename, one-line description). Order = display order.
_LOG_REGISTRY: "dict[str, tuple[str, str]]" = {
    "cli":         ("cli.log", "CLI invocations (argv, exit, latency)"),
    "query":       ("query.log", "query strings + result counts"),
    "facts":       ("facts.log", "every mutation (entities/links) — append log, can be huge"),
    "daemon":      ("daemon.stderr.log", "daemon stderr (crashes, tracebacks)"),
    "daemon-out":  ("daemon.stdout.log", "daemon stdout"),
    "rmxd":        ("rmxd.log", "daemon internal log (ingest progress, ops)"),
    "sync":        ("sync.log", "sync / watcher activity"),
    "session":     ("session-indexer.stderr.log", "session-indexer stderr"),
    "session-out": ("session-indexer.stdout.log", "session-indexer stdout"),
    "compact":     ("compact.log", "catalog compaction"),
}


def _fmt_bytes(n: int) -> str:
    f = float(n)
    for unit in ("B", "K", "M", "G"):
        if f < 1024 or unit == "G":
            return f"{f:.0f}{unit}" if unit == "B" else f"{f:.1f}{unit}"
        f /= 1024
    return f"{f:.1f}T"


def _read_log_tail(path: Path, n: int, pattern: str | None,
                   cap: int = 4_000_000) -> "list[str]":
    """Last `n` lines of `path`, optionally filtered by substring `pattern`,
    reading at most the trailing `cap` bytes so a multi-GB log is never loaded
    whole. The filter therefore applies to the recent window, not the whole
    file (use `--path` + your own tools for a full scan)."""
    size = path.stat().st_size
    with open(path, "rb") as f:
        if size > cap:
            f.seek(size - cap)
            f.readline()  # drop the partial first line
        raw = f.read()
    lines = raw.decode("utf-8", "replace").splitlines()
    if pattern:
        lines = [ln for ln in lines if pattern in ln]
    return lines[-n:] if n > 0 else lines


@main.command("log")
@click.argument("name", required=False)
@click.argument("pattern", required=False)
@click.option("--tail", "-n", type=int, default=40,
              help="Show last N lines (default 40). 0 = whole read window.")
@click.option("--follow", "-f", is_flag=True, help="Follow the log (tail -f).")
@click.option("--path", "show_path", is_flag=True,
              help="Print the log's file path and exit.")
def log_cmd(name: "str | None", pattern: "str | None", tail: int,
            follow: bool, show_path: bool):
    """List or tail refmatrix's logs under .refmatrix/.

    \b
    rmx log                 list available logs with sizes
    rmx log daemon          tail the daemon stderr log
    rmx log cli foo         tail cli.log, only lines containing 'foo'
    rmx log facts -n 100    last 100 facts.log lines
    rmx log rmxd -f         follow the daemon log

    Tailing reads only the end of the file, so the (potentially multi-GB)
    facts.log is never loaded whole."""
    root = _root()

    if not name:
        t = Table(title=f"logs under {root}", show_header=True)
        t.add_column("name", style="bold")
        t.add_column("file")
        t.add_column("size", justify="right")
        t.add_column("what")
        for lname, (fn, desc) in _LOG_REGISTRY.items():
            p = root / fn
            size = _fmt_bytes(p.stat().st_size) if p.exists() else "[dim]-[/]"
            t.add_row(lname, fn, size, desc)
        console.print(t)
        console.print("[dim]rmx log <name> [pattern] [-n N] [-f][/]")
        return

    if name not in _LOG_REGISTRY:
        raise click.ClickException(
            f"unknown log '{name}'. Known: {', '.join(_LOG_REGISTRY)}"
        )
    p = root / _LOG_REGISTRY[name][0]
    if show_path:
        console.print(str(p))
        return
    if not p.exists():
        console.print(f"[yellow]{p} does not exist yet[/]")
        return

    if follow:
        import shlex
        import subprocess
        cmd = f"tail -n {max(tail, 0)} -f {shlex.quote(str(p))}"
        if pattern:
            cmd += f" | grep --line-buffered -F -- {shlex.quote(pattern)}"
        try:
            subprocess.run(cmd, shell=True)
        except KeyboardInterrupt:
            pass
        return

    lines = _read_log_tail(p, tail, pattern)
    if not lines:
        console.print("[yellow]no matching lines in the read window[/]")
        return
    for ln in lines:
        console.print(ln, markup=False, highlight=False)


# ---- merge-friendly fact log ---------------------------------------------


@main.command("dump-log")
def dump_log():
    """Snapshot the catalog into .refmatrix/facts.log (overwrites existing).

    The log is a name-keyed JSONL stream that's safe to commit and merge
    across branches. Run once to bootstrap an existing repo, then commit
    facts.log and gitignore the catalog files (`catalog*.duckdb`)."""
    s = _store()
    counts = s.dump_catalog_to_log()
    console.print(f"[green]wrote[/] {s.log_path}")
    for k, v in counts.items():
        console.print(f"  {k}: {v}")


@main.command("compact-log")
@click.option("--force", is_flag=True,
              help="Compact even if the log is under the size threshold.")
def compact_log(force: bool):
    """Compact .refmatrix/facts.log, reclaiming its unbounded growth.

    facts.log is the append-only mutation log; every re-ingest appends
    duplicate events the catalog already folds by name, so it grows without
    bound (a churned store reached 2.4GB). This rewrites it from the
    authoritative catalog as a minimal, replay-faithful current-state snapshot
    (partitions + memory bodies preserved).

    Routes through the daemon writer when one is up (no daemon-stop needed);
    otherwise compacts in-process. Size-gated unless --force; the daemon also
    auto-compacts on a tick (RMX_FACTSLOG_MAX_BYTES, default 256MiB)."""
    from refmatrix import daemon as daemon_mod
    root = _root()
    if daemon_mod.ping(root):
        r = daemon_mod.call(root, "compact_factslog", {"force": force},
                            timeout=180.0)
        if not r.get("ok"):
            raise click.ClickException(r.get("error", "compact failed"))
        res = r["result"]
    else:
        s = _store()
        log_path = s.log_path
        size = log_path.stat().st_size if log_path.exists() else 0
        threshold = int(
            os.environ.get("RMX_FACTSLOG_MAX_BYTES", str(256 * 1024 * 1024))
            or 0
        )
        if not force and (threshold <= 0 or size < threshold):
            res = {"skipped": "under-threshold", "size": size,
                   "threshold": threshold}
        else:
            counts = s.dump_catalog_to_log()
            new_size = log_path.stat().st_size if log_path.exists() else 0
            res = {"compacted": True, "old_size": size, "new_size": new_size,
                   "counts": counts}
    if res.get("compacted"):
        old, new = res["old_size"], res["new_size"]
        pct = (1 - new / old) * 100 if old else 0
        console.print(
            f"[green]compacted[/] facts.log "
            f"{old/1024/1024:.1f}MB -> {new/1024/1024:.1f}MB ([cyan]{pct:.0f}%[/] smaller)"
        )
    else:
        console.print(
            f"[yellow]skipped[/] ({res.get('skipped')}): "
            f"size={res.get('size', 0)/1024/1024:.1f}MB "
            f"threshold={res.get('threshold', 0)/1024/1024:.0f}MB "
            f"— use --force to compact anyway"
        )


@main.command("rebuild")
@click.option("--from-log", "from_log", is_flag=True,
              help="Replay facts.log into a fresh catalog. Wipes the catalog "
                   "file (fragments included) first.")
@click.option("--yes", is_flag=True, help="Skip the confirmation prompt.")
def rebuild(from_log: bool, yes: bool):
    """Rebuild derived state. Currently only --from-log is supported."""
    if not from_log:
        raise click.ClickException(
            "specify --from-log (the only supported source)"
        )
    s = _store()
    if not s.log_path.exists():
        raise click.ClickException(
            f"no log at {s.log_path}. Run `rmx dump-log` first."
        )
    if not yes:
        click.confirm(
            f"This will delete {s.db_path} (fragments included), then "
            f"replay {s.log_path}. Proceed?",
            abort=True,
        )
    result = s.rebuild_index_from_log()
    console.print("[green]rebuilt[/]")
    for k, v in result.items():
        console.print(f"  {k}: {v}")


def _tail_ingest_progress(root: Path, job_id: str, files_total: int) -> None:
    """Poll `ingest_gmd_status` and print one line per file event until
    the job's status flips off `running`. Used by `ingest-gmd --progress`
    and `ingest-status --follow`.
    """
    from refmatrix import daemon as daemon_mod
    import time as _time
    cursor = 0
    poll_s = float(os.environ.get("RMX_INGEST_POLL_S", "0.25") or "0.25")
    last_status = "running"
    final_job: dict | None = None
    while True:
        resp = daemon_mod.call(
            root, "ingest_gmd_status",
            {"job_id": job_id, "since_seq": cursor, "limit": 500},
            timeout=30.0,
        )
        if not resp.get("ok"):
            raise click.ClickException(
                resp.get("error", "daemon error")
            )
        job = resp["result"]["job"]
        events = resp["result"].get("events") or []
        for ev in events:
            cursor = max(cursor, ev["seq"])
            n = ev.get("n") or files_total or 0
            click.echo(f"[{ev['phase']} {ev['i']}/{n}] {ev['path']}")
        last_status = job.get("status", "running")
        if last_status != "running":
            final_job = job
            break
        _time.sleep(poll_s)
    if final_job is None:
        return
    if last_status == "error":
        raise click.ClickException(
            f"ingest job {job_id} failed: {final_job.get('error')!r}"
        )
    result = final_job.get("result") or {}
    if "report" in result:
        console.print(result["report"])
    else:
        console.print(f"ingest job {job_id} completed")


@main.command("ingest-status")
@click.argument("job_id", required=False)
@click.option("--follow", "-f", is_flag=True,
              help="Tail per-file progress for a still-running job, "
                   "same as `ingest-gmd --progress`.")
def ingest_status(job_id: str | None, follow: bool):
    """Inspect ingest job state. With no JOB_ID, lists all known jobs.
    With a JOB_ID, prints the job summary; pass --follow to tail
    per-file events until the job finishes."""
    from refmatrix import verbs as _verbs
    root = _root()
    if follow and not job_id:
        raise click.ClickException("--follow requires a JOB_ID")
    try:
        result = _verbs.ingest_status(root, job_id=job_id)
    except _verbs.VerbAbsentError:
        raise click.ClickException(
            "daemon not running — ingest jobs are daemon-resident")
    except _verbs.VerbError as e:
        raise click.ClickException(str(e))
    if follow:
        job = result["job"]
        _tail_ingest_progress(root, job_id, job.get("files_total", 0))
        return
    if "jobs" in result:
        jobs = result["jobs"]
        if not jobs:
            console.print("[yellow]no ingest jobs known[/]")
            return
        t = Table("job", "status", "progress", "started", "ended")
        for j in jobs:
            t.add_row(
                j["id"], j["status"],
                f"{j['files_done']}/{j['files_total']}",
                _ts_short(j.get("started_at")),
                _ts_short(j.get("ended_at")),
            )
        console.print(t)
        return
    job = result["job"]
    console.print(
        f"job {job['id']}  status={job['status']}  "
        f"progress={job['files_done']}/{job['files_total']}"
    )
    if job.get("current_file"):
        console.print(f"  current: {job['current_file']}")
    if job.get("error"):
        console.print(f"  error:   {job['error']}")
    if job.get("result", {}).get("report"):
        console.print(job["result"]["report"])


def _ts_short(ts: float | None) -> str:
    import datetime as _dt
    if not ts:
        return "-"
    return _dt.datetime.fromtimestamp(ts).strftime("%H:%M:%S")


@main.command("ingest-gmd")
@click.argument("targets", nargs=-1, required=True,
                type=click.Path(exists=True, path_type=Path))
@click.option("--verbose", "-v", is_flag=True, help="Print per-file progress.")
@click.option("--as-memory", "as_memory", is_flag=True,
              help="Register each doc-level entity as kind=memory with a "
                   "memory_content sidecar populated from the body + "
                   "frontmatter. Required for the doc to surface in "
                   "`rmx memory recall` (which filters on kind=memory). "
                   "Use this when ingesting curated `.md` memory files "
                   "rather than reference docs.")
@click.option("--memory-mtype", "memory_mtype", default="curated",
              show_default=True,
              help="Default mtype assigned when --as-memory is set and "
                   "the frontmatter does not carry an explicit "
                   "`metadata.type`.")
@click.option("--prestage", is_flag=True,
              help="Backfill gmd_content_hash on entities for files whose "
                   "content already matches the live DB. Bootstraps the "
                   "auto-resume fast path so the next ingest skips both "
                   "passes for unchanged files. Does NOT ingest — pairs "
                   "with a regular `ingest-gmd` invocation afterwards.")
@click.option("--detach", is_flag=True,
              help="Start the ingest as a background job and return the "
                   "job id immediately. Use `rmx ingest-status <job_id>` "
                   "to poll. Mutually exclusive with --progress.")
@click.option("--progress", is_flag=True,
              help="Run as a detached job but tail per-file progress in "
                   "the foreground (one line per file: `[i/n] path`). "
                   "Exits when the job finishes. Mutually exclusive with "
                   "--detach.")
@click.option("--dry-run", "dry_run", is_flag=True,
              help="With --as-memory: write nothing; report what the path-aware "
                   "resume gate would refresh (`refresh_pending` and its four "
                   "terms), evaluating the organised-dir rule for every file.")
@click.option("--store-snapshot", "store_snapshot", default=None,
              type=click.Path(exists=True, dir_okay=False, path_type=Path),
              help="With --dry-run: read this COPIED catalog file in-process and "
                   "read-only instead of the live store -- no daemon, no hub, no "
                   "store root resolved. Requires -p/--partition.")
@click.option("--path-map", "path_map", multiple=True, metavar="FROM=TO",
              help="With --dry-run: rewrite stored paths under FROM to TO before "
                   "comparing (a relocated copy of the memdir). Repeatable.")
def ingest_gmd(targets: tuple[Path, ...], verbose: bool,
               as_memory: bool, memory_mtype: str, prestage: bool,
               detach: bool, progress: bool, dry_run: bool = False,
               store_snapshot: "Path | None" = None, path_map: tuple = ()):
    """Ingest Graph Markdown (GMD) docs. Walks dirs for *.gmd/*.md files
    that carry `gmd:` frontmatter; non-GMD files are skipped.

    Single-active-ingest: a second `ingest-gmd` against the same daemon
    while one is in flight errors out — the two would fight over the
    write lock and interleave their two-pass parse/resolve state.
    """
    if detach and progress:
        raise click.ClickException(
            "--detach and --progress are mutually exclusive"
        )
    if dry_run or store_snapshot or path_map:
        # Task 26.2 AC-3: the one-time refresh, measured. Branches BEFORE
        # `_root()` and any daemon import: a `--store-snapshot` run must never
        # resolve the live root, ping a daemon, or touch the hub.
        click.echo(_ingest_gmd_dry_run(
            [Path(t).resolve() for t in targets], as_memory=as_memory,
            dry_run=dry_run, prestage=prestage, detach=detach or progress,
            store_snapshot=store_snapshot, path_map=path_map))
        return
    from refmatrix import daemon as daemon_mod
    from refmatrix.ingest_gmd import (
        collect_gmd_files, ingest_gmd_paths, prestage_hashes,
        render_ignored_line, render_memory_skip_line,
    )

    root = _root()
    resolved = [Path(t).resolve() for t in targets]
    # Pin partition so --as-memory rows land where `rmx memory list/recall`
    # will see them. The daemon's bound partition is the code-sync target
    # and typically is NOT the caller's memory-<project> partition; without
    # this, ingested memories are orphaned. With --as-memory we mirror
    # `_apply_memory_partition_default`: explicit -p / RMX_PARTITION wins,
    # otherwise default to `memory-<project>`.
    def _ingest_partition(timeout=10.0) -> str:
        if as_memory and not _partition_override \
                and not os.environ.get("RMX_PARTITION"):
            return _memory_partition_default(timeout=timeout)
        return _resolve_partition()
    # --prestage: walk files and stamp gmd_content_hash on existing
    # entities. Does not ingest. Useful to bootstrap auto-resume on a
    # store that was populated by older rmx versions (no hashes
    # recorded).
    if prestage:
        ingest_partition = _ingest_partition()
        if daemon_mod.ping(root):
            resp = daemon_mod.call(root, "prestage_hashes", {
                "targets": [str(p) for p in resolved],
                "partition": ingest_partition,
                # the op walks a memdir with the memory walk (task 26.1 AC-2)
                "as_memory": as_memory,
            }, timeout=600.0)
            if not resp.get("ok"):
                raise click.ClickException(
                    resp.get("error", "daemon error")
                )
            report = resp["result"]
            walk_skipped = list((report.get("walk_skipped") or {}).get("skipped_paths") or [])
            walk_ignored = list(report.get("ignored_paths") or [])
        else:
            s = _store()
            # the no-daemon twin of the `prestage_hashes` op: same walk (r3 m7)
            walk_skipped = []
            walk_ignored = []
            files = collect_gmd_files(resolved, as_memory=as_memory, skipped=walk_skipped,
                                      ignored=walk_ignored)
            with s.with_partition(ingest_partition):
                report = prestage_hashes(s, files)
        # what the memory walk did not take, counted and named (ch-bsd 26.1 #s-3),
        # and what the doc walk's ignore rules excluded (bug-216 R6b)
        skip_line = render_memory_skip_line(walk_skipped)
        if skip_line:
            click.echo(skip_line)
        ign_line = render_ignored_line(walk_ignored)
        if ign_line:
            click.echo(ign_line)
        console.print(
            f"prestaged: considered={report['considered']} "
            f"written={report['written']} skipped={report['skipped']} "
            f"missing={report['missing']}"
        )
        return
    daemon_up: "bool | None" = None
    if detach or progress:
        # A detached job is a DAEMON job. Falling through to the in-process
        # path would turn the SessionStart bridge hook into a 25 s+ foreground
        # ingest — say so instead (loud: this is a memory path). Busy is not
        # absent (bsd-plan2 #s-11): a daemon mid-startup or mid-write gets
        # RMX_DETACH_WAIT_S of retries and a busy-specific message. ONE cheap
        # probe classifies it; the wait is measured from that probe, so the
        # message reports what the operator actually waited (bsd-plan2-r3
        # #s-3: three full-cost pings ahead of the loop cost 6 s unreported).
        import time as _time
        from refmatrix import discovery as _disc
        t0 = _time.monotonic()
        st = _disc.daemon_status(root, retries=0)
        daemon_up = bool(st.get("up"))
        if not daemon_up and st.get("busy"):
            budget = float(os.environ.get("RMX_DETACH_WAIT_S", "10") or "10")
            # wall-clock budget: each ping already costs its own timeout
            while _time.monotonic() - t0 < budget:
                if daemon_mod.ping(root, timeout=0.5, retries=0):
                    daemon_up = True
                    break
                _time.sleep(0.25)
            if not daemon_up:
                waited = _time.monotonic() - t0
                raise click.ClickException(
                    f"daemon busy pid={st.get('pid')} for {root} (alive, not "
                    f"answering for {waited:.1f}s) — catch-up skipped; retry "
                    f"shortly or run without --detach")
        elif not daemon_up:
            raise click.ClickException(
                f"no daemon running for {root} — --detach/--progress need the "
                f"daemon (`rmx daemon start`), or run without the flag")
    if daemon_up is None:
        daemon_up = daemon_mod.ping(root)
    # The legacy-partition probe is `verbs.memory_partition` (task 3.6
    # #r10-amend S1): replica first, then ONE bounded ping (`retries=0` under
    # a timeout) — it no longer reuses this classification.
    # On the hook path (--detach/--progress) ONE deadline covers the probe,
    # the legacy-partition probe and the start op (bsd-plan2-r4 #s-1, r5
    # #m-3: separate budgets summed to 20 s and the message named one leg).
    import time as _time2
    _detach_budget = float(os.environ.get("RMX_DETACH_WAIT_S", "10") or "10")
    _detach_deadline = (t0 + _detach_budget) if (detach or progress) else None

    def _detach_left(default: float) -> float:
        if _detach_deadline is None:
            return default
        return max(0.5, min(default, _detach_deadline - _time2.monotonic()))

    ingest_partition = _ingest_partition(timeout=_detach_left(10.0))
    if daemon_up:
        op_args = {
            "targets": [str(p) for p in resolved],
            "verbose": verbose,
            "as_memory": as_memory,
            "memory_mtype": memory_mtype,
            "partition": ingest_partition,
        }
        if detach or progress:
            # The start op runs on the bg pool; a saturated pool or a held
            # writer used to stall it 60 s x 3 behind the "one cheap probe"
            # and end in a blank traceback (bsd-plan2-r4 #s-1). Same budget,
            # same loud message as the silent-socket branch.
            import socket as _socket
            try:
                resp = daemon_mod.call(
                    root, "ingest_gmd_start", op_args,
                    timeout=_detach_left(_detach_budget), retries=0,
                )
            except (TimeoutError, _socket.timeout, OSError) as e:
                # Typed and worded by THE classifier (task 3.6 #2, ch-bsd plan-3
                # r9 #s-1): every OSError here used to read "daemon busy",
                # including a refused or missing socket. The budget detail
                # and the pid stay — they are what the operator acts on.
                pid = daemon_mod.read_pid(root)
                waited = _time2.monotonic() - t0
                from refmatrix import verbs as _verbs
                c = _verbs.classify_transport_error(
                    e, op="ingest_gmd_start", root=root,
                    timeout=_detach_left(_detach_budget))
                raise click.ClickException(
                    f"{c} (pid={pid or '?'}; the ingest job was not accepted; waited "
                    f"{waited:.1f}s of a {_detach_budget:g}s budget) — catch-up "
                    f"skipped; retry shortly or run without --detach") from e
            if not resp.get("ok"):
                raise click.ClickException(
                    resp.get("error", "daemon error")
                )
            job = resp["result"]
            # The start reply names what the memory walk skipped; print it
            # here, the only place a `--detach` caller looks (ch-bsd 26.1 #s-3).
            skip_line = render_memory_skip_line(job.get("skipped_paths") or [])
            if skip_line:
                click.echo(skip_line)
            if "job_id" not in job:
                # nothing to ingest: the op returned without starting a job
                click.echo(str(job.get("report") or "no candidate files found"))
                return
            job_id = job["job_id"]
            files_total = job.get("files_total", 0)
            if detach:
                console.print(
                    f"ingest job {job_id} started "
                    f"({files_total} files). "
                    f"poll with: rmx ingest-status {job_id}"
                )
                return
            # --progress: foreground poll loop. Tail events + print one
            # line per file. Exit when job status flips off "running".
            _tail_ingest_progress(root, job_id, files_total)
            return
    # Synchronous path (default), daemon-up or in-process. Daemon errors
    # immediately if another ingest is already active. The report quotes
    # unresolved `[[wikilinks]]` verbatim — Rich would eat them as markup
    # (`[[foo]]` rendered as `[]`), so it goes out via click.echo.
    rep, st = _ingest_gmd_sync(
        resolved, as_memory=as_memory, memory_mtype=memory_mtype,
        verbose=verbose, partition=ingest_partition, with_stats=True,
    )
    click.echo(rep)
    # A non-memory file the removal step refused per path (ruling L322; L325
    # (4) M3): named on an `Error:` line with exit 1, as `rmx sync` does, after
    # the rest of the batch committed (the report above names it too).
    refused = list(st.get("memory_ownership_refused") or [])
    if refused:
        from refmatrix.sync import refusal_summary
        raise click.ClickException(f"ingest-gmd failed: {refusal_summary(refused)}")


def _ingest_gmd_dry_run(resolved: list[Path], *, as_memory: bool, dry_run: bool,
                        prestage: bool, detach: bool, store_snapshot: "Path | None",
                        path_map: tuple) -> str:
    """`rmx ingest-gmd --as-memory --dry-run [--store-snapshot F -p P] [--path-map A=B]`
    (task 26.2 AC-3, ch-bsd plan-26 r3 s2 / r4 s2, 2026-11-10): the bridge's
    one-time path refresh, measured and written nowhere.

    Runs `ingest_gmd.plan_memory_refresh` -- the SAME classifier the bridge's
    gate runs -- with the organised-dir rule on for every file. The live
    memdir is walked read-only; the store side is either the live store's
    lock-free reader (`_read_store`) or, with `--store-snapshot`, a COPIED
    catalog opened in-process read-only: no `daemon_mod`, no hub, no `_root()`.
    Every misuse is refused, never guessed: the flags need `--dry-run` and
    `--as-memory`; a snapshot needs `-p` (it has no root to derive the memory
    partition from, #rd-snapshot-partition) and must hold that partition."""
    from refmatrix.ingest_gmd import collect_gmd_files, parse_path_map, \
        plan_memory_refresh, render_memory_skip_line
    if not dry_run:
        raise click.ClickException("--store-snapshot and --path-map only apply to --dry-run "
                                   "(they never write)")
    if not as_memory:
        raise click.ClickException("--dry-run measures the memory bridge's refresh; "
                                   "pass --as-memory")
    if prestage or detach:
        raise click.ClickException("--dry-run cannot be combined with --prestage, "
                                   "--detach or --progress")
    try:
        pmap = parse_path_map(path_map)
    except ValueError as e:
        raise click.ClickException(str(e)) from e
    skipped: list = []
    files = collect_gmd_files(resolved, as_memory=True, skipped=skipped)

    def _bound(s: Store, partition: str):
        row = s._connect().execute("SELECT id FROM partitions WHERE name = ?",
                                   (partition,)).fetchone()
        if row is None:
            raise click.ClickException(
                f"partition {partition!r} is not in this catalog -- nothing has been "
                f"bridged there; name the memory partition with -p/--partition")
        return s.with_partition(partition)

    if store_snapshot is not None:
        partition = _partition_override
        if not partition:
            raise click.ClickException(
                "--store-snapshot needs -p/--partition: a copied catalog has no store "
                "root to derive the memory partition from")
        snap = Path(store_snapshot).resolve()
        s = Store(snap.parent, partition=partition, read_only=True)
        s.db_path = snap
        try:
            with _bound(s, partition):
                stats = plan_memory_refresh(s, files, path_map=pmap)
        finally:
            s.close()
    else:
        if not _partition_override and not os.environ.get("RMX_PARTITION"):
            partition = _memory_partition_default()
        else:
            partition = _resolve_partition()
        s = _read_store()
        try:
            with _bound(s, partition):
                stats = plan_memory_refresh(s, files, path_map=pmap)
        finally:
            s.close()       # a reader left open blocks this process's next open (bug-112)
    lines = [f"dry-run: {len(files)} file(s) under {', '.join(map(str, resolved))} "
             f"against partition {partition!r} -- nothing written",
             *stats.refresh_lines(always=True),
             f"skipped_unchanged: {stats.skipped_unchanged}",
             *stats.duplicate_lines()]
    if stats.skipped_unparseable:
        lines.append(f"skipped_unparseable: {len(stats.skipped_unparseable)}")
        lines.extend(f"  {p}: {e}" for p, e in stats.skipped_unparseable)
    line = render_memory_skip_line(skipped)
    if line:
        lines.append(line)
    return "\n".join(lines)


def _ingest_gmd_sync(resolved: list[Path], *, as_memory: bool,
                     memory_mtype: str = "curated", verbose: bool = False,
                     partition: str | None = None, with_stats: bool = False):
    """Run `ingest-gmd` synchronously over `resolved` and return the report
    string. Daemon-up: one `ingest_gmd` RPC (honors `partition` so
    `--as-memory` rows land in the caller's memory partition, not the
    daemon's bound one). Daemon-down: in-process with the same partition
    routing. Shared by the `ingest-gmd` command and the save-state memory
    bridge (`_sync_memory_dir`)."""
    from refmatrix import daemon as daemon_mod
    from refmatrix import verbs as _verbs
    from refmatrix.ingest_gmd import (collect_gmd_files, ingest_gmd_paths,
                                      render_memory_skip_line)

    root = _root()
    partition = partition or _resolve_partition()
    # up → the daemon op; busy → refuse (a second writer on the live slot is
    # the 2026-09-14 ART corruption, ch-bsd plan-5 #b-1); absent → in-process.
    try:
        _verbs.require_daemon(root)
        daemon_up = True
    except _verbs.VerbBusyError as e:
        raise click.ClickException(f"{e} — ingest-gmd skipped (a second writer on "
                                   f"the live catalog is not an option)")
    except _verbs.VerbAbsentError:
        daemon_up = False
    if daemon_up:
        resp = daemon_mod.call(root, "ingest_gmd", {
            "targets": [str(p) for p in resolved],
            "verbose": verbose,
            "as_memory": as_memory,
            "memory_mtype": memory_mtype,
            "partition": partition,
        }, timeout=24 * 3600.0)
        if not resp.get("ok"):
            raise click.ClickException(resp.get("error", "daemon error"))
        rep = str(resp["result"]["report"])
        # The op RETURNS what the memory walk skipped; the caller prints it
        # (ch-bsd 26.1 #s-3: it used to land only in the daemon's stderr log).
        skipped_paths = list(resp["result"].get("skipped_paths") or [])
        skip_line = render_memory_skip_line(skipped_paths)
        if skip_line:
            rep = f"{rep}\n{skip_line}"
        if not with_stats:
            return rep
        st = dict(resp["result"].get("stats") or {})
        st["skipped"] = len(skipped_paths)
        st["skipped_paths"] = skipped_paths
        # The daemon already drained the memory vectors (bug-065); carry its
        # counts STRUCTURALLY rather than scraping them back out of `report`
        # (ch-bsd plan-5 #m-7).
        st["embed"] = resp["result"].get("embed")
        return rep, st
    s = _store_rw()
    try:
        return _ingest_gmd_in_process(s, root, resolved, as_memory=as_memory,
                                      memory_mtype=memory_mtype, verbose=verbose,
                                      partition=partition, with_stats=with_stats)
    finally:
        # Release the catalog when the in-process ingest is done (task 26.2,
        # 2026-11-10). The daemon-down bridge also runs inside long-lived
        # processes (save-state from the MCP server, `handoff`); an open writer
        # kept DuckDB's exclusive lock and an un-checkpointed WAL until that
        # process exited, so a daemon could not start and a copy of the catalog
        # (the AC-3 `--store-snapshot` measurement) missed the rows just
        # written. `close()` flushes fragments first; the atexit close is then
        # a no-op.
        s.close()


def _ingest_gmd_in_process(s: Store, root: Path, resolved: list[Path], *, as_memory: bool,
                           memory_mtype: str, verbose: bool, partition: str,
                           with_stats: bool):
    """The daemon-down body of `_ingest_gmd_sync` (the caller owns and closes `s`)."""
    from refmatrix.ingest_gmd import (collect_gmd_files, ingest_gmd_paths,
                                      render_ignored_line, render_memory_skip_line)
    # THE memory walk on the memory path (task 26.1 AC-2, ADR-0005 #one-walk);
    # every skip is counted and named in the report (ch-bsd 26.1 #s-3), and so
    # is every path the doc walk's ignore rules excluded (bug-216 R2)
    skipped_paths: list = []
    ignored_paths: list = []
    files = collect_gmd_files(resolved, as_memory=as_memory, skipped=skipped_paths,
                              ignored=ignored_paths)
    skip_line = render_memory_skip_line(skipped_paths)
    ign_line = render_ignored_line(ignored_paths)
    if ign_line:
        skip_line = f"{skip_line}\n{ign_line}" if skip_line else ign_line
    if not files:
        rep = "no candidate files found" + (f"\n{skip_line}" if skip_line else "")
        return (rep, {"skipped": len(skipped_paths),
                      "skipped_paths": [str(p) for p in skipped_paths]}) \
            if with_stats else rep
    if verbose:
        for f in files:
            console.print(f"  scan {f}")
    # In-process path: mirror the daemon partition routing so the
    # no-daemon fallback also lands --as-memory rows in the right slot.
    with s.with_partition(partition):
        stats = ingest_gmd_paths(
            s, files, verbose=verbose,
            as_memory=as_memory, memory_mtype_default=memory_mtype,
            marker_roots=resolved,
        )
    rep = stats.report()
    emb = None
    if as_memory:
        # The daemon-down twin of the drain `_run_ingest_gmd_body` does
        # (bug-065). Same function, same bound, same line — a rule that holds
        # only when a daemon happens to be up is not a rule.
        from refmatrix.daemon import _op_embed
        from refmatrix.ingest_gmd import (drain_memory_vectors,
                                          render_memory_embed_line)
        with _inproc_daemon(root, s) as d:
            emb = drain_memory_vectors(lambda a: _op_embed(d, a),
                                       partition=partition)
            memory_only = d.memory_only
        line = render_memory_embed_line(emb)
        if line:
            rep = f"{rep}\n{line}"
        # 19.4 R2's daemon-down twin (task 26.6): same helper, same marker gate.
        from refmatrix.ingest_gmd import (regenerate_memory_index_reported,
                                          render_memory_index_line)
        index = regenerate_memory_index_reported(root, files,
                                                 memory_only=memory_only)
        line = render_memory_index_line(index)
        if line:
            rep = f"{rep}\n{line}"
    if skip_line:
        rep = f"{rep}\n{skip_line}"
    if not with_stats:
        return rep
    st = stats.as_dict()
    st["embed"] = emb
    st["skipped"] = len(skipped_paths)
    st["skipped_paths"] = [str(p) for p in skipped_paths]
    return rep, st


def _sync_memory_dir(memdir: Path) -> dict:
    """The memory bridge: ingest the curated-memory dir (`~/.claude/projects/
    <slug>/memory/`) into the store as kind=memory rows, synchronously.

    Content-hash gated inside ingest-gmd, so unchanged files cost a parse +
    one lookup each. Returns {"memdir", "report", "error"}; never raises —
    save-state must finish its report even when the store is unreachable,
    but the failure is RETURNED, not swallowed, so the caller prints it.

    Why this exists (2026-09-14): save-state wrote the handoff + memory
    files to disk and its docstring promised "the SessionStart bridge
    ingests it" — but no hook ever ran that bridge. Ten days of memory
    files never reached the store, and `memory recall --session-start`
    reported "no memories in window" on a store that was simply behind
    disk. save-state now runs the bridge itself; the SessionStart hook
    runs it again, detached, as catch-up for files written outside
    save-state."""
    out: dict = {"memdir": str(memdir), "report": None, "error": None,
                 "skipped_non_gmd": 0, "skipped_unparseable": [], "skipped_index": [],
                 # what the memory walk did not take (ch-bsd 26.1 r2 #m-2)
                 "skipped": 0, "skipped_paths": [],
                 "waited": False, "waited_job": None,
                 # WHICH partition took the rows, and whether those rows got
                 # VECTORS (bug-065) — an as-memory ingest drains the memory
                 # embed queue itself, and its counts come back here.
                 "partition": None, "embed": None,
                 # task 26.2: refresh terms + refused duplicate ids (_bridge_stats)
                 "moved": 0, "stale_before": 0, "forced": 0, "moved_legacy": 0,
                 "skipped_unchanged": 0, "duplicate_ids": [],
                 # task 26.4 AC-1: save-states stored as session/recall-state
                 # against their frontmatter, `[id, from, to]` (_bridge_stats)
                 "mtype_normalised": [],
                 # bug-212 r6 (L98): set ONLY by `_bridge_wait_for_active_job` when the bridge
                 # is deferred behind another ingest job still running at the end of the wait:
                 # {"job", "reason"}. Not a failure, so `error` stays None.
                 "deferred": None}
    if not memdir.is_dir():
        out["error"] = f"memory dir not found: {memdir}"
        return out
    if not _partition_override and not os.environ.get("RMX_PARTITION"):
        partition = _memory_partition_default()
    else:
        partition = _resolve_partition()
    out["partition"] = partition
    try:
        rep, stats = _ingest_gmd_sync(
            [memdir.resolve()], as_memory=True, partition=partition, with_stats=True,
        )
        out["report"] = rep
        _bridge_stats(out, stats)
    except click.ClickException as e:
        if "ingest already active" not in str(e):
            out["error"] = f"{type(e).__name__}: {e}"
        else:
            _bridge_wait_for_active_job(memdir, partition, str(e), out)
    except Exception as e:  # noqa: BLE001 — reported, not hidden
        out["error"] = f"{type(e).__name__}: {e}"
    return out


def _bridge_stats(out: dict, stats: dict) -> None:
    """The counters, structurally (ch-bsd plan-5 #m-7: no report scraping)."""
    # Whether the rows the bridge wrote got VECTORS (bug-065). A memory the
    # bridge wrote and nothing embedded is durable and invisible to recall.
    out["embed"] = stats.get("embed")
    out["skipped_non_gmd"] = int(stats.get("skipped_non_gmd") or 0)
    out["skipped_unparseable"] = [{"path": p, "error": e}
                                  for p, e in (stats.get("skipped_unparseable") or [])]
    out["skipped_index"] = list(stats.get("skipped_index") or [])
    # What the memory walk did not take (dot-paths, symlinked folders, dangling
    # links, `.gmd`), counted and named for save-state and MCP to return --
    # `_ingest_gmd_sync` put them in its stats, and this copy was the missing
    # link (ch-bsd 26.1 r2 #m-2, 2026-11-09).
    out["skipped"] = int(stats.get("skipped") or 0)
    out["skipped_paths"] = [str(p) for p in (stats.get("skipped_paths") or [])]
    # bug-111 r1 #2: an --as-memory doc drop that failed (purge or vector delete).
    out["doc_drop_failed"] = [{"path": p, "error": e}
                              for p, e in (stats.get("doc_drop_failed") or [])]
    # Task 26.2: the path-aware gate's refresh terms (AC-3, the post-apply
    # comparison reads them structurally) and the refused duplicate ids (AC-4,
    # ch-bsd r1 #m5: this copy is what the waited-job branch returns too).
    for k in ("moved", "stale_before", "forced", "moved_legacy", "skipped_unchanged"):
        out[k] = int(stats.get(k) or 0)
    out["duplicate_ids"] = [[str(i), [str(p) for p in ps]]
                            for i, ps in (stats.get("duplicate_ids") or [])]
    # Task 26.4 AC-1 (ADR-0005 #authority, 2026-11-11): every save-state the
    # bridge stored as `session/recall-state` against its frontmatter. One copy
    # here serves all three legs -- in-process, daemon (`stats` = `as_dict()`)
    # and the waited job (ch-bsd r1 #m5) -- so none can drop it.
    out["mtype_normalised"] = [[str(i), str(f), str(t)]
                               for i, f, t in (stats.get("mtype_normalised") or [])]


def _bridge_wait_for_active_job(memdir: Path, partition: str, err: str, out: dict) -> None:
    """Two bridge runs overlapped (save-state's sync + the SessionStart
    catch-up, or a hook firing under a manual `ingest-gmd`): the daemon's
    single-active-ingest guard refused the second one. Instead of printing
    FAILED (plan-5 task 5.2, ch-bsd e2e #sk-2): find the running job, wait
    for it (bounded by RMX_BRIDGE_WAIT_S, 120 s); if its targets cover the
    memory dir its report IS ours, otherwise run our own ingest once it has
    finished. A wait that runs out is reported with the job id."""
    import re as _re
    import time as _time
    from refmatrix import daemon as daemon_mod
    root = _root()
    m = _re.search(r"job ([0-9a-f]+)", err)
    jid = m.group(1) if m else None
    out["waited"] = True
    out["waited_job"] = jid
    if jid is None:
        out["error"] = f"ClickException: {err}"
        return
    budget = float(os.environ.get("RMX_BRIDGE_WAIT_S", "120") or "120")
    t0 = _time.monotonic()
    job: dict = {}
    while True:
        try:
            resp = daemon_mod.call(root, "ingest_gmd_status", {"job_id": jid},
                                   timeout=10.0, retries=0)
        except Exception as e:  # noqa: BLE001 — the wait itself failed loudly
            out["error"] = f"waiting for ingest job {jid}: {type(e).__name__}: {e}"
            return
        job = (resp.get("result") or {}).get("job") or {} if resp.get("ok") else {}
        if not resp.get("ok"):
            out["error"] = f"waiting for ingest job {jid}: {resp.get('error')}"
            return
        if job.get("status") != "running":
            break
        if _time.monotonic() - t0 > budget:
            # DEFERRED, not failed (bug-212 r6, ch-bsd r5 m-2, L98, 2026-11-14): another ingest
            # job holds the single-active-ingest slot and is still working, so nothing was
            # refused and nothing broke -- the next save-state / SessionStart bridges the dir.
            # A typed field the callers read, never a message they pattern-match: save-state's
            # failure rule stays `sync.error`, and every other bridge failure still sets it.
            out["deferred"] = {
                "job": jid,
                "reason": (f"ingest job {jid} still running after {budget:g}s "
                           f"({job.get('files_done')}/{job.get('files_total')} files); the "
                           f"memory dir will be bridged by the next save-state / "
                           f"SessionStart, or run `rmx ingest-gmd --as-memory {memdir}`")}
            return
        _time.sleep(0.5)
    jargs = job.get("args") or {}
    targets = [str(Path(t).resolve()) for t in (jargs.get("targets") or [])]
    me = str(memdir.resolve())
    # Covered = the other job was THE bridge over this dir: same target, AS
    # MEMORY, same partition. A plain doc ingest over the memory dir is not
    # (ch-bsd plan-5 #s-3: its report said "ingested" and no memory landed).
    covered = (any(me == t or me.startswith(t.rstrip("/") + "/") for t in targets)
               and bool(jargs.get("as_memory")) and jargs.get("partition") == partition)
    if job.get("status") == "done" and covered:
        res = job.get("result") or {}
        out["report"] = str(res.get("report") if isinstance(res, dict) else res)
        if isinstance(res, dict):
            # The job carries its walk skips at the TOP level of its result
            # (`daemon._skip_fields`), not in `stats`; read them there, and say
            # them in the report the way the synchronous legs do (ch-bsd 26.1
            # r2 #m-2, 2026-11-09).
            st = dict(res.get("stats") or {})
            st["skipped"] = res.get("skipped") or 0
            st["skipped_paths"] = list(res.get("skipped_paths") or [])
            _bridge_stats(out, st)
            from refmatrix.ingest_gmd import render_memory_skip_line
            skip_line = render_memory_skip_line(st["skipped_paths"])
            if skip_line:
                out["report"] = f"{out['report']}\n{skip_line}"
        return
    if job.get("status") != "done" and covered:
        out["error"] = f"ingest job {jid} over {memdir} ended {job.get('status')}: {job.get('error')}"
        return
    # The other job did not cover our dir: now the slot is free, run ours.
    try:
        rep, stats = _ingest_gmd_sync([memdir.resolve()], as_memory=True,
                                      partition=partition, with_stats=True)
        out["report"] = rep
        _bridge_stats(out, stats)
    except Exception as e:  # noqa: BLE001
        out["error"] = f"{type(e).__name__}: {e}"


# ---- dense / Lance --------------------------------------------------------


_DEFAULT_EMBED_KINDS = ("code", "doc", "concept", "memory")
_VALID_EMBED_KINDS = frozenset(_DEFAULT_EMBED_KINDS)


def _split_csv(ctx, param, value):
    """Click callback: accepts either repeated `--flag X --flag Y` or
    comma-separated `--flag X,Y` (or any mix). Strips whitespace + dedupes.
    Does NOT validate token values — use this for free-form lists like
    mtype filters; `_split_kinds` is the validated form."""
    if not value:
        return ()
    out: list[str] = []
    for v in value:
        for tok in str(v).split(","):
            tok = tok.strip()
            if not tok:
                continue
            if tok not in out:
                out.append(tok)
    return tuple(out)


def _split_kinds(ctx, param, value):
    """Click callback: accepts either repeated `--kinds X --kinds Y` or
    comma-separated `--kinds X,Y` (or any mix). Strips whitespace, dedupes,
    validates each token against the known entity kinds."""
    if not value:
        return ()
    out: list[str] = []
    for v in value:
        for tok in str(v).split(","):
            tok = tok.strip()
            if not tok:
                continue
            if tok not in _VALID_EMBED_KINDS:
                raise click.BadParameter(
                    f"'{tok}' is not a valid kind; "
                    f"expected one of {sorted(_VALID_EMBED_KINDS)}"
                )
            if tok not in out:
                out.append(tok)
    return tuple(out)


@main.command("pagerank")
@click.option("--damping", default=0.85, show_default=True,
              help="PageRank damping factor (restart probability = 1-damping).")
@click.option("--link-weight", default=2.0, show_default=True,
              help="Transition-weight multiplier for typed linkage edges "
                   "(defines/calls/...) relative to bare co-mention edges.")
@click.option("--max-iter", default=100, show_default=True,
              help="Power-iteration cap (stops early on L1 convergence).")
@click.option("--top", default=10, show_default=True,
              help="Print the N most central nodes after computing.")
def pagerank_cmd(damping, link_weight, max_iter, top):
    """Recompute the global PageRank prior over the concept⇄entity graph.

    Stores a centrality ratio (`pr * N`; an average node ≈ 1.0, hubs > 1)
    per node in the `pagerank` sidecar for the active partition. The
    scan-prompt salience ranker reads it as a query-agnostic prior so
    central concepts outrank incidental ones. Run after a large ingest.

    Graph: bipartite concept⇄entity, undirected — mention edges from the
    `mentions` fragment plus typed `entity_links` edges (weighted heavier
    via --link-weight). Daemon-routed when up; in-proc fallback otherwise.
    """
    root = _root()
    result = _run_pagerank(
        root, _resolve_partition(), damping=damping, link_weight=link_weight,
        max_iter=max_iter, top=top)
    console.print(
        f"[green]pagerank[/] partition={result.get('partition')} "
        f"nodes={result.get('nodes')}")
    for row in result.get("top", []):
        console.print(
            f"  {row['ratio']:6.2f}  [{row['kind']}] {row['name']}")


def _run_pagerank(root: Path, partition: str, *, damping: float = 0.85,
                  link_weight: float = 2.0, max_iter: int = 100,
                  top: int = 10) -> dict:
    """Compute + persist the PageRank prior for one partition. Daemon-routed
    when up, in-proc otherwise. Shared by `rmx pagerank` and `rmx reingest`."""
    from refmatrix import daemon as daemon_mod
    args = {
        "partition": partition, "damping": damping,
        "link_weight": link_weight, "max_iter": max_iter, "top": top,
    }
    if daemon_mod.ping(root):
        resp = daemon_mod.call(root, "pagerank_compute", args, timeout=600.0)
        if not resp.get("ok"):
            raise click.ClickException(resp.get("error", "daemon error"))
        return resp["result"]
    from refmatrix.daemon import _op_pagerank
    with _inproc_daemon(root, _store()) as d:
        return _op_pagerank(d, args)


# Consecutive all-changed batches `rmx embed` retries before it calls the pass
# partial: a row rewritten on every pass must not spin the loop forever.
EMBED_CHANGED_RETRIES = 3


def _embed_batch_verdict(result: dict, *, changed_streak: int) -> str:
    """What one `embed` batch means for the loop: "again", "complete", or
    "partial" (stop, and do NOT stamp the derive pass).

    The loop used to stop on `embedded == 0` and stamp a complete pass. Since
    the encode runs outside the store lock (ch-bsd r9 #s-1), a batch whose rows
    ALL changed while the model ran returns `embedded=0` with rows pending, and
    that exit recorded a complete embed over a partition with rows left (ch-bsd
    r10 #m-1). `changed_while_encoding` is what tells the two apart."""
    embedded = int(result.get("embedded", 0))
    remaining = int(result.get("remaining", 0))
    if remaining == 0:
        return "complete"
    if embedded:
        return "again"
    if result.get("changed_while_encoding") and changed_streak < EMBED_CHANGED_RETRIES:
        return "again"
    return "partial"


def _stamp_derive_pass(root: Path, partition: str, pass_name: str, *,
                       duration_s: "float | None" = None) -> None:
    """Record that `pass_name` finished deriving `partition` (task 15.4).

    Daemon-routed when one is up, in-proc otherwise — the same shape as
    `_run_pagerank`, and for the same reason: the daemon owns the writer, so a
    CLI pass that completes in the CLI (`embed` loops over daemon-routed
    batches; the sessions pass walks JSONLs then indexes the cards) cannot open
    the active slot to stamp itself.

    Failure is SAID and the pass still counts as done. A stamp is a RECORD of a
    derive; losing the record is bad, and losing the derive to protect the
    record would be worse. Silence is the one option this path does not have —
    a store that quietly stopped stamping is bug-039 rebuilt.
    """
    from refmatrix import daemon as daemon_mod

    args = {"pass_name": pass_name, "partition": partition,
            "duration_s": duration_s}
    try:
        if daemon_mod.ping(root):
            # retries=0 because this is a WRITE (ch-bsd r1 #s-2).
            # `daemon.call`'s default retries=2 triples the budget AND
            # re-sends the op: `_op_derive_stamp` appends a
            # `derive_history` row per call, so a client-side timeout on
            # a stamp the daemon DID apply would record the same derive
            # two or three times and corrupt the history this plan added.
            # The other three new call sites are reads and already pass it.
            resp = daemon_mod.call(root, "derive_stamp", args,
                                   timeout=30.0, retries=0)
            if not resp.get("ok"):
                raise RuntimeError(resp.get("error", "daemon error"))
            return
        from refmatrix.daemon import _op_derive_stamp
        with _inproc_daemon(root, _store(write=True)) as d:
            try:
                result = _op_derive_stamp(d, args)
            finally:
                # Released now (task 3.7), not at exit: see `init` — a held in-process
                # writer breaks every later read-only open of this catalog in the process.
                if isinstance(d.store, Store):
                    d.store.close()
        if result.get("ok") is False:
            raise RuntimeError(result.get("error", "stamp failed"))
    except Exception as exc:        # noqa: BLE001 — said, never mute
        console.print(f"[yellow]warning: derive stamp `{pass_name}` for "
                      f"{partition} failed: {type(exc).__name__}: {exc}[/]")


def _derive_status_for(root: Path, partition: str) -> dict:
    """`derive_status` for ONE named partition, daemon-first.

    The daemon owns the writer, so a CLI asking a partition it is not bound to
    has to say which one it means — the no-argument op answers for the daemon's
    ambient partition, and `reingest` touches three.
    """
    from refmatrix import daemon as daemon_mod

    if daemon_mod.ping(root):
        resp = daemon_mod.call(root, "derive_status", {"partition": partition},
                               timeout=10.0, retries=0)
        if resp.get("ok"):
            return resp["result"]
    s = _reader_store() or _store()
    with s.with_partition(partition):
        return s.derive_status()


def _degraded_embed_line(counts: dict) -> str:
    """Render the degraded-extraction summary for `rmx embed`, or '' when the
    run was clean.

    A degraded row still embeds -- it just embeds the WRONG text (an entity's
    slug instead of its body when the memory_content sidecar is missing, or
    un-substituted content when coref resolutions fail). Nothing raises and the
    vector count looks healthy, so without this line the run reports success
    while seeding bad neighbors. Task 6.1, 2026-09-16.
    """
    if not counts:
        return ""
    total = sum(int(v) for v in counts.values())
    detail = ", ".join(f"{k}={int(v)}" for k, v in sorted(counts.items()))
    return (
        f"[yellow]{total} row(s) embedded from degraded text ({detail}) — "
        f"their vectors describe a slug or unresolved content, not the body[/]"
    )


@main.command("embed")
@click.option(
    "--kinds", "-k", multiple=True, callback=_split_kinds,
    help="Entity kinds to embed. Repeat the flag (`-k a -k b`) or pass "
         "a comma-separated list (`-k a,b`). Default: all four "
         "(code / doc / concept / memory).",
)
@click.option(
    "--batch", default=256, show_default=True,
    help="Rows per daemon round-trip; daemon stays responsive between batches.",
)
@click.option(
    "--rebuild", is_flag=True,
    help="Re-embed every row of the selected kinds, ignoring "
         "vectors_updated_at. Use after switching embedding models.",
)
@click.option(
    "--max-batches", default=0, show_default=True,
    help="Cap on iterations (0 = unlimited). Useful for partial runs.",
)
@click.option(
    "--gc", "gc_mode", is_flag=True,
    help="GC-only mode: drop lance vectors whose entity_id is absent "
         "from the catalog for the (partition, kind) pair. Pairs with "
         "prior `memory forget` / `purge` ops that left orphans behind "
         "in the dense layer (recall returns them with no resolvable "
         "name and JSON output silently filters to empty). Does not "
         "embed.",
)
@click.option(
    "--dry-run", is_flag=True,
    help="With --gc, report what would be dropped without writing.",
)
def embed_cmd(kinds, batch, rebuild, max_batches, gc_mode, dry_run):
    """Embed entities into Lance for dense ANN retrieval.

    Walks `entities.vectors_updated_at` for the active partition, runs
    per-kind text extractors, sends them through the sentence-
    transformers model, and upserts the float32 vectors into
    `.refmatrix/vectors/<partition>/<kind>.lance`.

    Incremental by default: rows whose `vectors_updated_at >=
    updated_at` are skipped. `--rebuild` forces full re-embed.

    Requires the [dense] extra (pylance + sentence-transformers).
    Operates through the daemon when one is up so the model stays
    loaded across calls; falls back to direct in-process work
    otherwise.
    """
    from refmatrix import daemon as daemon_mod

    root = _root()
    selected = list(kinds) if kinds else list(_DEFAULT_EMBED_KINDS)

    if gc_mode:
        args = {
            "kinds": selected if kinds else None,
            "dry_run": dry_run,
            "partition": _resolve_partition(),
        }
        if daemon_mod.ping(root):
            resp = daemon_mod.call(root, "embed_gc", args, timeout=300.0)
            if not resp.get("ok"):
                raise click.ClickException(resp.get("error", "daemon error"))
            result = resp["result"]
        else:
            from refmatrix.daemon import _op_embed_gc
            with _inproc_daemon(root, _store()) as d:
                result = _op_embed_gc(d, args)
            if result.get("ok") is False:
                raise click.ClickException(result.get("error", "gc failed"))
        by_kind = result.get("by_kind", {})
        if not by_kind:
            console.print("[yellow]no lance datasets found[/]")
            return
        total_orphans = sum(r["orphans"] for r in by_kind.values())
        total_missing = sum(r.get("missing", 0) for r in by_kind.values())
        tag = "would drop" if dry_run else "dropped"
        for kind, r in sorted(by_kind.items()):
            console.print(
                f"  {kind}: {tag}={r['orphans']} kept={r['kept']} "
                f"re-queued={r.get('missing', 0)}"
            )
        console.print(
            f"[{'yellow' if dry_run else 'green'}]total {tag}: "
            f"{total_orphans}[/]"
        )
        if total_missing:
            # The inverse leak: rows claiming a vector Lance never had. They
            # are invisible to `embed` until the stamp is cleared, so say it
            # out loud and name the follow-up rather than fixing it silently.
            console.print(
                f"[{'yellow' if dry_run else 'green'}]{total_missing} row(s) "
                f"claimed a vector that is absent from lance"
                f"{' — would be' if dry_run else ''} re-queued; "
                f"run `rmx embed` to fill them[/]"
            )
        return

    # Memory nodes live in the memory partition (`memory-<project>` pre-merge,
    # else the project partition); every other kind lives in the project
    # partition. embed used to send ALL kinds to `_resolve_partition()`, so
    # `rmx embed --kinds memory` scanned the *code* partition and never built
    # the memory vectors — dense recall came up empty on every prompt and the
    # recall hook nagged "rmx embed --kinds memory" (the command that didn't
    # work). Route per kind, matching `reingest`'s graph_parts loop and the
    # partition recall actually reads.
    mem_kinds = [k for k in selected if k == "memory"]
    other_kinds = [k for k in selected if k != "memory"]
    plan: list[tuple[str, list[str]]] = []
    if other_kinds:
        plan.append((_resolve_partition(), other_kinds))
    if mem_kinds:
        # Explicit -p / RMX_PARTITION wins for the memory kind too --
        # mirroring the as-memory ingest rule. Without this, an eval store
        # whose dir name differs from its pinned partition (memaware-coref
        # pinned to `memaware`) gets `embed --kinds memory` walking the
        # dir-named partition: 0 rows, exit 0, "done embedded=0" -- a no-op
        # wearing a success suit, and dense recall silently empty.
        if _partition_override or os.environ.get("RMX_PARTITION"):
            mp = _resolve_partition()
        else:
            mp = _memory_partition_default()
        # On a post-merge host the memory partition IS the project partition;
        # fold rather than embed the same partition twice.
        folded = next((i for i, (p, _) in enumerate(plan) if p == mp), None)
        if folded is not None:
            plan[folded] = (mp, plan[folded][1] + mem_kinds)
        else:
            plan.append((mp, mem_kinds))

    if not daemon_mod.ping(root):
        console.print(
            "[yellow]no daemon up — embed runs faster through `rmx daemon start` "
            "so the model stays loaded between calls.[/]"
        )

    total_embedded = 0
    total_degraded: dict[str, int] = {}
    for part, part_kinds in plan:
        console.print(
            f"[dim]embedding kinds={','.join(part_kinds)} partition={part} "
            f"(batch={batch}); the first batch warms the model (~134MB)…[/]"
        )
        iters = 0
        changed_streak = 0
        completed = False
        while True:
            iters += 1
            args = {
                "kinds": part_kinds, "limit": batch,
                "rebuild": rebuild and iters == 1,
                # Daemon is bound to its startup partition; without this
                # the embed lands in `<root>/vectors/<daemon-partition>/...`
                # regardless of -p, so memory recall against memory-<project>
                # comes up empty even after a "successful" rebuild.
                "partition": part,
            }
            if daemon_mod.ping(root):
                resp = daemon_mod.call(root, "embed", args, timeout=600.0)
                if not resp.get("ok"):
                    raise click.ClickException(resp.get("error", "daemon error"))
                result = resp["result"]
            else:
                # Direct path: open the Store ourselves and run the same
                # logic the op handler runs. Worse latency (cold model
                # each call), but works without a daemon.
                from refmatrix.daemon import _op_embed
                with _inproc_daemon(root, _store()) as d:
                    result = _op_embed(d, args)
            if result.get("ok") is False:
                raise click.ClickException(result.get("error", "embed failed"))
            embedded = int(result.get("embedded", 0))
            remaining = int(result.get("remaining", 0))
            for reason, n in (result.get("degraded") or {}).items():
                total_degraded[reason] = total_degraded.get(reason, 0) + int(n)
            total_embedded += embedded
            console.print(
                f"[dim]  ⋯ embed batch {iters}: +{embedded} "
                f"({total_embedded} done, {remaining} left)[/]"
            )
            verdict = _embed_batch_verdict(result, changed_streak=changed_streak)
            changed_streak = (changed_streak + 1
                              if result.get("changed_while_encoding") and not embedded
                              else 0)
            if verdict == "complete":
                completed = True
                break
            if verdict == "partial":
                # No progress with rows still pending is NOT a complete pass:
                # the old `embedded == 0` exit stamped one (ch-bsd r10 #m-1).
                console.print(
                    f"[yellow]  {remaining} row(s) still pending in {part}; the "
                    f"embed pass is NOT recorded complete[/]")
                completed = False
                break
            if max_batches and iters >= max_batches:
                # A CAPPED run is a partial derive (task 15.4). Stamping it
                # would record a complete `embed` pass over a partition that
                # still has rows pending, which is the exact claim this task
                # exists to stop a store from making.
                completed = False
                break
        if completed:
            _stamp_derive_pass(root, part, "embed")

    console.print(
        f"[green]done[/] embedded={total_embedded} kinds={','.join(selected)}"
    )
    line = _degraded_embed_line(total_degraded)
    if line:
        console.print(line)


@main.command("search-dense")
@click.argument("query")
@click.option("-k", "--k", default=10, show_default=True, help="Top-k hits.")
@click.option(
    "--kinds", "-K", multiple=True, callback=_split_kinds,
    help="Restrict to kinds. Repeat the flag or pass a comma-separated "
         "list (`-K memory,doc`). Default: all kinds with vectors.",
)
def search_dense_cmd(query, k, kinds):
    """Dense ANN search via Lance. Embeds QUERY with the same model
    used at index time, then returns top-k entities sorted by L2
    distance ascending."""
    res = _graph_verb(action="dense", query=query, k=k, kinds=list(kinds) or None)
    for w in res.get("warnings") or []:
        click.echo(f"rmx search-dense: {w}", err=True)
    hits = res.get("hits") or []
    if not hits:
        console.print("[yellow]no hits[/]")
        return
    # A reranked answer carries a cross-encoder `score`, not an L2 `distance` (bug-089).
    reranked = any(h.get("reranked") for h in hits)
    table = Table(show_header=True, header_style="bold")
    table.add_column("rank", justify="right")
    table.add_column("rerank score" if reranked else "distance", justify="right")
    table.add_column("id", justify="right")
    table.add_column("kind")
    table.add_column("name")
    for h in hits:
        dist = h.get("score") if reranked else h.get("distance")
        table.add_row(str(h["rank"]), f"{float(dist or 0.0):.3f}", str(h["id"]),
                      h.get("kind") or "?", h.get("name") or "?")
    console.print(table)


@main.command("recall")
@click.argument("query")
@click.option("-k", "--k", default=10, show_default=True, help="Top-k hits.")
@click.option(
    "--kinds", "-K", multiple=True, callback=_split_kinds,
    help="Restrict to kinds. Repeat the flag or pass a comma-separated "
         "list (`-K memory,doc`). Default: all kinds with vectors.",
)
@click.option(
    "--concept", "-c", multiple=True,
    help="Concept name(s) for bitmap pre-filter. Each concept's "
         "`mentions` bitmap is OR'd to narrow the ANN candidate set.",
)
@click.option(
    "--symbolic", "-s", multiple=True,
    help="Symbolic-side ranked ids (best-first). Repeat the flag in "
         "rank order. RRF-fuses with the dense side.",
)
@click.option(
    "--json", "as_json", is_flag=True,
    help="Emit ranked hits as JSON (rank/id/score/kind/name/path). Parity "
         "with context / memory recall / scan-prompt.",
)
@click.option(
    "--no-dense", is_flag=True,
    help="Skip the dense side entirely. Just returns the symbolic list "
         "(or empty if no --symbolic given). Use when [dense] isn't "
         "installed.",
)
def recall_cmd(query, k, kinds, concept, symbolic, as_json, no_dense):
    """Hybrid retrieval: bitmap-prefiltered Lance ANN + RRF fusion
    with an optional symbolic ranking.

    Common shapes:
        rmx recall "explain the parser"
            -- pure dense ANN over every kind that has vectors.
        rmx recall "parser entrypoint" -c parser -c lexer
            -- bitmap-narrow to entities that mention either concept,
               then ANN-rank within that subset.
        rmx recall "parser" -s 42 -s 17 -s 88
            -- fuse a symbolic top-3 with the dense side via RRF.

    The daemon embeds and ranks (`graph_recall`); with no daemon the same
    algorithm runs here (task 3.7 #fam-graph-read-recall).
    """
    res = _graph_verb(action="recall", query=query, k=k, kinds=list(kinds) or None,
                      concept=list(concept) or None, symbolic=list(symbolic) or None,
                      no_dense=no_dense)
    for w in res.get("warnings") or []:
        click.echo(f"rmx recall: {w}", err=True)
    hits = res.get("hits") or []
    if as_json:
        # Emitted before the empty check so "no hits" is a parseable [].
        click.echo(json.dumps(hits))
        return
    if not hits:
        console.print("[yellow]no hits[/]")
        return
    table = Table(show_header=True, header_style="bold")
    table.add_column("rank", justify="right")
    table.add_column("score", justify="right")
    table.add_column("id", justify="right")
    table.add_column("kind")
    table.add_column("name")
    for h in hits:
        table.add_row(str(h["rank"]), f"{float(h['score']):.4f}", str(h["id"]),
                      h.get("kind") or "?", h.get("name") or "?")
    console.print(table)


# ---------- intuition memory layer (ADR-0001, Phase B) -----------------------
#
# Every `rmx memory` subcommand persists a "phase: start" record to
# .refmatrix/cli.log BEFORE touching the daemon or the store. This survives
# a daemon SIGABRT mid-op so we can always reconstruct what was attempted.
# The existing cli_entry wrapper writes the matching end-of-run record in
# its finally block.

def _memory_intent(op: str, *, partition_timeout: "float | None" = None) -> None:
    """First-line setup for every rmx memory subcommand:
    (1) Persist intent to cli.log BEFORE the store/daemon is touched so
        a crash leaves a recoverable record of what was attempted.
    (2) Pin the partition default to 'intuition' unless the user already
        chose one explicitly (-p flag or RMX_PARTITION env var).
    Order: intent first — _root() doesn't depend on partition, so the
    log always lands even if partition resolution explodes later."""
    from refmatrix.telemetry import log_cli_intent
    log_cli_intent(_root(), op=op, argv=list(sys.argv[1:]), pid=os.getpid())
    _apply_memory_partition_default(timeout=partition_timeout)


# Memory commands default to a project-scoped partition
# `memory-<project>` so each project's observations stay isolated
# from other projects'. ADR-0001 originally landed everything in a
# shared `intuition` partition but per-project memory turned out to
# be the saner default — co-mingling 866 viascope memories with rmx
# work was already producing recall noise.
#
# Project name = the basename of the .refmatrix root's parent dir
# (so `<project>/.refmatrix/` -> partition `memory-<project>`).
# User-supplied -p / RMX_PARTITION / .refmatrix/partition still win,
# matching _resolve_partition's chain.
# The replica recall leg's rerank knobs live with the leg in `recall.py` (task 25.1 R5 moved
# it out of this module); re-exported because they are CLI vocabulary in the hook docs.
from refmatrix.recall import (RERANK_DOC_CHARS, RERANK_MIN_S,  # noqa: E402,F401
                              RERANK_PROBE_S)
# In the hook modes, how long the recent/subject recall waits on the daemon
# before the lock-free replica answers instead (only when a replica exists).
RECALL_DAEMON_SLICE_S = float(os.environ.get("RMX_RECALL_DAEMON_SLICE_S", "1.5") or "1.5")
# `memory get --degree N`: the context bundle is a tail on a command whose
# body has already been printed, so it gets its own bound rather than the
# bundle op's 120 s × 3 (ch-bsd plan-3 r6 #b-1). Under 120 s
# `verbs.attach_context` also drops the library's two retries.
MEMORY_CONTEXT_TAIL_S = float(
    os.environ.get("RMX_MEMORY_CONTEXT_TAIL_S", "30") or "30")


# Canonical in `store.py` (task 15.4): `derive_status` classifies a partition
# by these prefixes and cannot import the CLI. Re-exported here because the
# name is CLI vocabulary and `tests/test_session_cli.py` imports it.
MEMORY_PARTITION_PREFIX = _store_mod.MEMORY_PARTITION_PREFIX


def _memory_partition_default(*, timeout: float = 10.0) -> str:
    """Resolve the memory partition for the active CLI invocation.

    Post-0.5.0 default: project partition (`default_partition_name`),
    NOT `memory-<project>`. The split that existed for ADR-0001 Phase
    B → Phase C made cross-partition wikilinks unresolvable so
    memory→memory rel: edges from sync-disk silently dropped. Recall's
    existing kind=memory filter already separates memory results at
    query time, so the noise concern the split addressed is handled
    without the split.

    Migration auto-detect: if the legacy `memory-<project>` partition
    still exists (a host that hasn't run `rmx partition merge`), keep
    routing to it so existing data stays reachable.

    ONE resolver (task 3.6 #r10-amend S1, ch-bsd plan-3 r10 #s-1,
    2026-10-19): this used to run its own detector
    (`_legacy_memory_partition_exists`, with a process cache) and
    disagreed with `verbs.memory_partition` on a never-snapshotted
    pre-merge store — CLI `memory add` landed in `memory-p`, MCP
    `rmx_memory_add` in `p`. It now asks the verb, which reads the
    replica, then the daemon, then (no daemon) the shared closed-after
    detector `verbs.legacy_memory_partition_exists`. A probe that fails
    keeps the CLI's long-standing behaviour: warn, and use the project
    partition for THIS command only (nothing is cached)."""
    from refmatrix import verbs as _verbs
    from refmatrix.store import default_partition_name
    try:
        root = _root()
    except Exception:
        return f"{MEMORY_PARTITION_PREFIX}default"
    try:
        return _verbs.memory_partition(root, timeout=timeout)
    except _verbs.VerbError as e:
        click.echo(f"# rmx: warning: memory-partition probe failed ({e}); "
                   f"assuming the project partition for THIS command only", err=True)
        return default_partition_name(root)


def _memory_daemon_call(op: str, args: dict, *, timeout: float = 60.0,
                        retries: int = 2):
    """Daemon call helper for memory ops. Auto-injects the active
    partition so memory commands don't have to know that the daemon
    might be bound to a different partition than the one we're
    writing/reading. Special-case callers can still override by
    setting `args['partition']` explicitly before the call. `retries=0`
    for hook-bounded calls: `daemon.call` retries on timeout, so a 5 s
    bound with the default retries is a 15 s wait."""
    from refmatrix import daemon as daemon_mod
    if "partition" not in args:
        args = {**args, "partition": _resolve_partition()}
    return daemon_mod.call(_root(), op, args, timeout=timeout, retries=retries)


def _memory_write(action: str, local: "Callable[[], dict]", **kw) -> dict:
    """One `rmx memory` WRITE through the `rmx_memory` verb, with the store's
    own method as the no-daemon bootstrap.

    Why (task 3.4 R3, ch-bsd plan-3 r8 #t34-build, 2026-10-19): `forget`,
    `reclassify`, `retag`, `link`, `score`, `bulk-forget` and `dedup` each built
    their own daemon payload behind a bare `ping` gate, so the CLI implemented
    what the verb already did ("CLI and MCP expose it, never implement it"),
    and a held writer — which answers ping — took the daemon branch with no
    typed busy. Now the verb classifies the daemon:

    - up     → the verb's op; its result is what the command renders.
    - absent (`VerbAbsentError`) → `local()`, the in-process store, exactly as
      these commands did with no daemon. ONLY absent: opening the writer slot
      under a live daemon is the 2026-09-14 lock crash (Q11, r2 #b-2).
    - busy or an answered error (`VerbBusyError` / `VerbError`) → a
      ClickException with the verb's words; never a fallback.

    `local` returns the daemon op's result shape, so one render path serves
    both branches."""
    from refmatrix import verbs as _verbs
    try:
        return _verbs.memory(_root(), action=action, partition=_resolve_partition(), **kw)
    except _verbs.VerbAbsentError:
        return local()
    except _verbs.VerbError as e:
        raise click.ClickException(str(e))


def _apply_memory_partition_default(timeout: "float | None" = None) -> None:
    """If the user did not explicitly pick a partition (no -p on the rmx
    group, no RMX_PARTITION env var), pin this invocation to a project-
    scoped memory partition (`memory-<project>`) for the duration of
    the memory subcommand.

    Skips the .refmatrix/partition file check: that file binds the
    code/doc tree to its own partition, but memories deserve their own
    partition so they don't pollute the symbolic index. If a project
    wants memories in a different partition, pass
    `rmx -p <name> memory add ...` explicitly."""
    global _partition_override
    if _partition_override:
        return
    if os.environ.get("RMX_PARTITION"):
        return
    # `timeout` bounds the legacy-partition probe (it takes the writer lock
    # daemon-side); the recall hooks pass their budget (bsd-plan2-r5 #b-1).
    _partition_override = _memory_partition_default(
        timeout=timeout if timeout is not None else 10.0)


@main.group("taxonomy")
def taxonomy_grp():
    """Shared memory-tag vocabulary (~/.refmatrix/taxonomy.json). Validation is
    soft — off-vocabulary tags warn, never block."""


def _taxonomy_verb(**kw) -> dict:
    """One `rmx_taxonomy` call (task 3.7 #fam-taxonomy, C2); a corrupt vocabulary file
    or a missing argument is a ClickException with the verb's words."""
    from refmatrix import verbs as _verbs
    try:
        return _verbs.taxonomy(_root(), **kw)
    except _verbs.VerbError as e:
        raise click.ClickException(str(e)) from e


@taxonomy_grp.command("list")
def taxonomy_list():
    """Show the tag vocabulary grouped by category."""
    res = _taxonomy_verb(action="list")
    for w in res.get("warnings") or []:
        click.echo(f"rmx taxonomy: {w}", err=True)
    cats = res.get("categories") or {}
    if not cats:
        console.print("[yellow]empty taxonomy[/]")
        return
    for cat_name, cat in cats.items():
        console.print(f"[bold]{cat_name}[/]  [dim]{cat.get('description','')}[/]")
        for tag, meta in (cat.get("tags") or {}).items():
            console.print(f"  • {tag}  [dim]{meta.get('description','')}[/]")
    console.print(f"\n[dim]{res.get('path')}[/]")


@taxonomy_grp.command("add")
@click.argument("category")
@click.argument("tag")
@click.option("--desc", default="", help="Tag description.")
@click.option("--color", default="#64748b", help="Hex color for the UI.")
def taxonomy_add(category, tag, desc, color):
    """Add (or update) a tag under a category."""
    res = _taxonomy_verb(action="add", category=category, tag=tag, desc=desc, color=color)
    console.print(f"[green]added[/] {res.get('tag')} → {res.get('category')}")


@taxonomy_grp.command("remove")
@click.argument("tag")
def taxonomy_remove(tag):
    """Remove a tag from the vocabulary."""
    res = _taxonomy_verb(action="remove", tag=tag)
    if res.get("removed"):
        console.print(f"[green]removed[/] {res.get('tag')}")
    else:
        console.print(f"[yellow]not in taxonomy:[/] {res.get('tag')}")


@main.group("memory")
def memory_grp():
    """Intuition memory layer (ADR-0001). add / get / search / recall /
    link / forget. All ops route through the daemon when one is up;
    in-process fallback otherwise."""


@memory_grp.command("add")
@click.argument("name")
@click.option("--content", "-c", required=True,
              help="Memory body. Use - to read from stdin.")
@click.option("--type", "mtype", default="observation", show_default=True,
              help="Memory subtype: observation / note / decision / feedback / ...")
@click.option("--tags", "-t", multiple=True, help="Repeatable.")
@click.option("--meta", default=None, help="JSON metadata.")
@click.option("--protect", is_flag=True,
              help="Pin against vacuum/prune-noise.")
@click.option("--global", "is_global", is_flag=True,
              help="Write to the shared cross-project global behavior store "
                   "(~/.refmatrix/global) instead of this project.")
def memory_add(name, content, mtype, tags, meta, protect, is_global):
    """Add or update a memory entity."""
    _memory_intent("memory_add")
    if content == "-":
        content = sys.stdin.read()
    meta_d = json.loads(meta) if meta else None
    tags_l = list(tags) if tags else None
    if tags_l:
        # The same note the `memory_add` verb returns as `tag_warnings` (task 3.7 r1 M6),
        # printed before the write so the no-daemon bootstrap path shows it too.
        from refmatrix import taxonomy as _tax
        for w in _tax.tag_warnings(tags_l):
            console.print(f"[yellow]note:[/] {w}", markup=False)
    from refmatrix import verbs as _verbs
    root = _root()
    try:
        res = _verbs.memory_add(root, name, content, mtype=mtype, tags=tags_l,
                                metadata=meta_d, protect=protect, to_global=is_global)
        eid = res.get("id")
    except _verbs.VerbAbsentError as e:
        if is_global:
            raise click.ClickException(str(e))
        # Bootstrap exception (same as the MCP tool): a fresh store has NO
        # daemon and the first memory must still land. ABSENT only — a busy
        # daemon (VerbBusyError) holds the writer; opening the slot under it
        # is the 2026-09-14 lock crash (ch-bsd plan-3 r2 #b-2).
        s = _store()
        eid = s.add_memory(name=name, content=content, mtype=mtype, tags=tags_l,
                           metadata=meta_d, protected=protect)
    except _verbs.VerbError as e:
        raise click.ClickException(str(e))
    label = "global memory" if is_global else "memory"
    console.print(f"[green]{label}[/] {name} (id={eid}) {mtype}")


@memory_grp.command("get")
@click.argument("name_or_id")
@click.option("--degree", default=0, type=int,
              help="When >0, ALSO render the context bundle for this memory "
                   "(anchor + one-hop neighbors + their bodies). Same shape "
                   "as `rmx context`. Lets a single `memory get` call return "
                   "body + graph instead of forcing two commands.")
@click.option("--scope", type=click.Choice(["project", "global"]), default="project",
              show_default=True,
              help="global: read the shared behavior store (the pointer a packed recall "
                   "prints for a global hit); never returns a same-named project row.")
def memory_get(name_or_id, degree, scope):
    """Fetch a memory by name (current partition) or id (any partition)."""
    if scope == "global":
        _memory_get_global(name_or_id, degree)
        return
    # ONE budget over the partition probe and the read (bsd-plan3-r4 #b-2:
    # the probe and the verb's own probe stacked to 20 s on a held writer
    # before the replica fallthrough below was reached).
    import time as _time
    from refmatrix import verbs as _verbs
    _t0 = _time.monotonic()
    _budget = _verbs.MEMORY_READ_BUDGET_S
    _memory_intent("memory_get", partition_timeout=min(5.0, _budget))
    root = _root()
    target = int(name_or_id) if name_or_id.isdigit() else name_or_id
    served_by_replica = False
    try:
        m = _verbs.memory(root, action="get", partition=_resolve_partition(),
                          timeout=max(0.5, _budget - (_time.monotonic() - _t0)),
                          **({"id": target} if isinstance(target, int)
                             else {"name": target}))["memory"]
    except (_verbs.VerbAbsentError, _verbs.VerbBusyError) as e:
        # Daemon down OR busy: the lock-free replica reader serves the READ
        # (a CLI courtesy the daemon-routed verb does not offer; ch-bsd
        # plan-3 r3 #m-5). Said on stderr — AFTER the replica opened, so a
        # store with no replica yet gets one read-worded error, not two
        # lines that contradict each other (r4 #m-6).
        s = _read_store()
        click.echo(f"# rmx: {e}; reading the replica", err=True)
        m = s.get_memory(target)
        served_by_replica = True
        if m is not None and not isinstance(target, int):
            # R12 `memory_get_by_name` on the replica fall-through too (the verb path
            # emits inside `verbs.memory`): the same helper, so the rule is one rule.
            _verbs.emit_memory_get_used(root, target)
    except _verbs.VerbError as e:
        raise click.ClickException(str(e))
    if m is None:
        raise click.ClickException(f"no memory matching {name_or_id!r}")
    _render_memory_row(m)
    if degree > 0:
        # Render the context bundle alongside the body so a `memory get
        # --degree 1` call covers both surfaces in one shot. THE bundle is a
        # verb — `attach_context`, the one the recall twin calls. A second
        # hand-rolled daemon call here is what broke it: the r5 remedy
        # rewrote the body above and deleted the function-local
        # `daemon_mod` import, thirty lines above a surviving
        # `daemon_mod.ping`, so EVERY `--degree` invocation printed the body
        # and then died with a bare NameError on the deployed build, in
        # every daemon state, with no test on the flag (bug-026).
        from refmatrix.context import build_context, render_text
        console.print()
        console.print("[bold]--- context ---[/]")
        row = None
        if not served_by_replica:
            # The read leg already proved the daemon answers. Bounded and
            # single-attempt (`attach_context` drops the library's retries
            # under 120 s): a daemon that stalls here must not add three
            # more minutes to a command whose body is already rendered.
            warns: list[str] = []
            row = _verbs.attach_context(
                root, [{"name": m["name"]}], degree,
                partition=_resolve_partition(), warnings=warns,
                timeout=MEMORY_CONTEXT_TAIL_S,
            )[0]
            for w in warns:
                click.echo(f"# rmx: {w}", err=True)
        if row is not None and row.get("context"):
            click.echo(row["context"])
        else:
            # No daemon, busy, or a bundle that failed: the replica renders
            # it locally rather than leaving the flag with nothing to show.
            s = _read_store()
            click.echo(render_text(
                build_context(
                    s, m["name"], degree=degree,
                    _entities_explicit=False, _tokens_explicit=False,
                )
            ))


def _render_memory_row(m: dict) -> None:
    console.print(f"[bold]{m['name']}[/]  id={m['id']}  mtype={m['mtype']}")
    if m["tags"]:
        console.print(f"  tags: {', '.join(m['tags'])}")
    if m["metadata"]:
        console.print(f"  meta: {m['metadata']}")
    console.print()
    # `click.echo`, NOT `console.print`: Rich's markup parser eats `[[name]]` wikilinks.
    click.echo(m["content"] or "")


def _memory_get_global(name_or_id: str, degree: int) -> None:
    """`rmx memory get X --scope global` (task 25.1 R6, AC-11): the GLOBAL store's row through
    the `rmx_memory` verb's get action, which routes to the global daemon. No replica
    fall-through and no project fallback: a global pointer that cannot be served says why."""
    from refmatrix import verbs as _verbs
    _memory_intent("memory_get", partition_timeout=min(5.0, _verbs.MEMORY_READ_BUDGET_S))
    if degree > 0:
        raise click.ClickException("--degree reads the project graph; it does not combine "
                                   "with --scope global")
    target = int(name_or_id) if name_or_id.isdigit() else name_or_id
    try:
        m = _verbs.memory(_root(), action="get", scope="global",
                          **({"id": target} if isinstance(target, int)
                             else {"name": target}))["memory"]
    except _verbs.VerbError as e:
        raise click.ClickException(str(e))
    if m is None:
        raise click.ClickException(f"no global memory matching {name_or_id!r}")
    _render_memory_row(m)


@memory_grp.command("promote")
@click.argument("name_or_id")
def memory_promote(name_or_id):
    """Copy a project memory into the shared global behavior store. Both reads
    and the write route through daemons (no direct Store opens)."""
    # The memory group's THIRD read path. `list` and `search` were bounded
    # through the verb in round 6 because a held writer answers ping; this
    # one kept the bare ping gate and `_memory_daemon_call`'s 60 s × 3, so a
    # held writer cost 180.2 s and exit 1 with an EMPTY message — an
    # unhandled TimeoutError, a raw traceback in a terminal (bug-027).
    # ONE budget over the probe AND the read, like the three sibling twins
    # (`get`/`list`/`search` all pass `max(0.5, _budget - elapsed)`). promote was
    # the one that passed the whole budget, so the partition probe was spent
    # twice over: 15.0 s measured against a stated 10 s, and only in the
    # `[ping/replica=False]` state — with a replica on disk the probe is
    # answered from it and the defect is invisible (ch-bsd plan-3 r7 #m-5).
    import time as _time
    from refmatrix import verbs as _verbs
    _t0 = _time.monotonic()
    _budget = _verbs.MEMORY_READ_BUDGET_S
    _memory_intent("memory_get", partition_timeout=min(5.0, _budget))
    root = _root()
    target = int(name_or_id) if name_or_id.isdigit() else name_or_id
    key = {"id": target} if isinstance(target, int) else {"name": target}
    try:
        res = _verbs.memory(root, action="promote",
                            partition=_resolve_partition(),
                            timeout=max(0.5, _budget - (_time.monotonic() - _t0)),
                            **key)
    except (_verbs.VerbBusyError, _verbs.VerbAbsentError) as e:
        # NO replica fallthrough here, unlike the read twins: promote WRITES
        # what it read into the global store, and the replica is a lagging
        # snapshot. A stale body promoted into the shared behavior store is
        # worse than a command that says why it stopped.
        raise click.ClickException(str(e))
    except _verbs.VerbError as e:
        raise click.ClickException(str(e))
    console.print(f"[green]promoted to global[/] {name_or_id} "
                  f"(global id={res.get('id')})")


@memory_grp.command("reclassify")
@click.option("--to", "to_mtype", required=True, help="New mtype to set.")
@click.option("--like", default=None,
              help="Glob on memory name (e.g. '*save_state*'). * → SQL %.")
@click.option("--from", "from_mtype", default=None,
              help="Only reclassify memories currently of this mtype.")
@click.option("--name", "names", multiple=True, help="Explicit name (repeatable).")
@click.option("--dry-run", is_flag=True, help="Show matches without changing.")
@click.option("-y", "--yes", is_flag=True, help="Skip confirmation.")
def memory_reclassify(to_mtype, like, from_mtype, names, dry_run, yes):
    """Bulk-change the mtype of memories (selector: --like / --from / --name).

    e.g. `rmx memory reclassify --like '*save_state*' --from project --to session-state`"""
    _memory_intent("memory_reclassify")
    if not (like or names):
        raise click.ClickException("need --like or --name to select memories")
    # Preview then write, BOTH through the `rmx_memory` verb (task 3.4 R3);
    # the in-process store only when no daemon exists (`_memory_write`).
    sel = {"to_mtype": to_mtype, "like": like, "from_mtype": from_mtype,
           "names": list(names) or None}
    _local: list = []

    def _reclassify(dry: bool) -> dict:
        def local() -> dict:
            if not _local:
                _local.append(_store())
            return _local[0].reclassify_memories(**sel, dry_run=dry)
        return _memory_write("reclassify", local, **sel, dry_run=dry)
    prev = _reclassify(True)
    n = prev["matched"]
    if n == 0:
        console.print("[yellow]no memories matched[/]")
        return
    console.print(f"[bold]{n}[/] memories → mtype [cyan]{to_mtype}[/]")
    for nm in prev["names"][:10]:
        console.print(f"  {nm}")
    if n > 10:
        console.print(f"  … +{n - 10} more")
    if dry_run:
        return
    if not yes and not click.confirm(f"reclassify {n} memories?"):
        return
    res = _reclassify(False)
    console.print(f"[green]reclassified[/] {res['changed']} → {to_mtype}")


@memory_grp.command("retag")
@click.argument("name_or_id")
@click.option("--add", "add_tags", multiple=True, help="Tag to add (repeatable).")
@click.option("--remove", "rm_tags", multiple=True, help="Tag to remove (repeatable).")
@click.option("--set", "set_tags", multiple=True,
              help="Replace ALL tags with these (overrides --add/--remove).")
def memory_retag(name_or_id, add_tags, rm_tags, set_tags):
    """Add/remove/replace a memory's tags."""
    _memory_intent("memory_retag")
    add_l = list(add_tags) or None
    rm_l = list(rm_tags) or None
    set_l = list(set_tags) if set_tags else None
    check = set_l if set_l is not None else (add_l or [])
    if check:
        from refmatrix import taxonomy as _tax
        for w in _tax.tag_warnings(check):
            console.print(f"[yellow]note:[/] {w}", markup=False)
    target = int(name_or_id) if name_or_id.isdigit() else name_or_id
    key = {"id": target} if isinstance(target, int) else {"name": target}
    new = _memory_write(
        "retag",
        lambda: {"tags": _store().retag_memory(target, add=add_l, remove=rm_l,
                                               replace=set_l)},
        **key, add=add_l, remove=rm_l, replace=set_l)["tags"]
    if new is None:
        raise click.ClickException(f"no memory matching {name_or_id!r}")
    console.print(f"[green]retagged[/] {name_or_id}: {', '.join(new) if new else '(none)'}")


@memory_grp.command("list")
@click.option("--type", "mtype", default=None,
              help="Filter by mtype.")
@click.option("--tag", "tags", multiple=True,
              help="Filter by tag (repeatable). AND by default; --tag-any for OR.")
@click.option("--tag-any", "tag_any", is_flag=True, default=False,
              help="Match ANY of --tag instead of ALL.")
@click.option("--limit", "-n", type=int, default=20, show_default=True)
def memory_list(mtype, tags, tag_any, limit):
    """List memories in the active partition."""
    # ONE budget over the probe and the read, through the verb that bounds
    # it (bsd-plan3-r5 #b-1: a bare `ping` gate picked the daemon branch on
    # a held writer — a held writer answers ping — and `_memory_daemon_call`
    # then waited 60 s × 3 = 190 s while the replica held the rows; the
    # constant naming `list` bounded the verb this twin never called).
    import time as _time
    from refmatrix import verbs as _verbs
    _t0 = _time.monotonic()
    _budget = _verbs.MEMORY_READ_BUDGET_S
    _memory_intent("memory_iter", partition_timeout=min(5.0, _budget))
    root = _root()
    tags = list(tags) or None
    tags_match = "any" if tag_any else "all"
    try:
        rows = _verbs.memory(root, action="list", partition=_resolve_partition(),
                             timeout=max(0.5, _budget - (_time.monotonic() - _t0)),
                             mtype=mtype, limit=limit, tags=tags,
                             tags_match=tags_match)["rows"]
    except (_verbs.VerbAbsentError, _verbs.VerbBusyError) as e:
        # Daemon down OR busy: the lock-free replica serves the READ, said
        # AFTER it opened (`_read_store` raises the one read-worded error
        # when there is none — #s-2).
        s = _read_store()
        click.echo(f"# rmx: {e}; reading the replica", err=True)
        rows = list(s.iter_memories(
            mtype=mtype, limit=limit, tags=tags, tags_match=tags_match))
    except _verbs.VerbError as e:
        raise click.ClickException(str(e))
    if not rows:
        console.print("[yellow]no memories[/]")
        return
    # Task 26.6 R-D / 19.4 R5 (2026-11-09): a compiled subject left with no
    # members is KEPT and marked stale, and the listing says which, so the CLI
    # and the `rmx_memory` list (which returns the metadata) agree. The column
    # appears only when the listing holds a subject.
    with_state = any(m.get("mtype") == "subject" for m in rows)
    cols = ["id", "name", "mtype", "content", "tags"] + (["state"] if with_state else [])
    t = Table(*cols)
    for m in rows:
        cells = [
            str(m["id"]), m["name"], m["mtype"] or "",
            (m["content"] or "")[:60],
            ", ".join(m["tags"]) if m["tags"] else "",
        ]
        if with_state:
            cells.append(_subject_state(m))
        t.add_row(*cells)
    console.print(t)


def _subject_state(m: dict) -> str:
    """`stale since <date>` for a stale-marked subject row, else ""."""
    meta = m.get("metadata") or {}
    if isinstance(meta, str):
        try:
            meta = json.loads(meta)
        except ValueError:
            meta = {}
    if not (isinstance(meta, dict) and meta.get("stale")):
        return ""
    since = meta.get("stale_since")
    if isinstance(since, (int, float)):
        return f"stale since {time.strftime('%Y-%m-%d', time.localtime(since))}"
    return f"stale since {since}" if since else "stale"


@memory_grp.command("search")
@click.argument("query")
@click.option("--tag", "tags", multiple=True,
              help="Filter by tag (repeatable). AND by default; --tag-any for OR.")
@click.option("--tag-any", "tag_any", is_flag=True, default=False,
              help="Match ANY of --tag instead of ALL.")
@click.option("--limit", "-n", type=int, default=20, show_default=True)
def memory_search(query, tags, tag_any, limit):
    """Case-insensitive substring search over memory name + content.
    Returns matching rows newest-first. For dense / hybrid retrieval,
    use `rmx memory recall`."""
    # The `list` twin's shape (bsd-plan3-r5 #b-1): the verb bounds the read.
    import time as _time
    from refmatrix import verbs as _verbs
    _t0 = _time.monotonic()
    _budget = _verbs.MEMORY_READ_BUDGET_S
    _memory_intent("memory_search", partition_timeout=min(5.0, _budget))
    root = _root()
    tags = list(tags) or None
    tags_match = "any" if tag_any else "all"
    try:
        rows = _verbs.memory(root, action="search", partition=_resolve_partition(),
                             timeout=max(0.5, _budget - (_time.monotonic() - _t0)),
                             query=query, limit=limit, tags=tags,
                             tags_match=tags_match)["rows"]
    except (_verbs.VerbAbsentError, _verbs.VerbBusyError) as e:
        s = _read_store()
        click.echo(f"# rmx: {e}; reading the replica", err=True)
        rows = s.search_memories(query, limit=limit, tags=tags, tags_match=tags_match)
    except _verbs.VerbError as e:
        raise click.ClickException(str(e))
    if not rows:
        console.print("[yellow]no matches[/]")
        return
    t = Table("id", "name", "mtype", "content")
    for m in rows:
        t.add_row(
            str(m["id"]), m["name"], m["mtype"] or "",
            (m["content"] or "")[:80],
        )
    console.print(t)


_DURATION_UNITS = {"s": 1, "m": 60, "h": 3600, "d": 86400, "w": 604800}


def _ann_similarity(distance: float) -> float:
    """Single-sourced in verbs.ann_similarity (plan-3 r1 #sk-4)."""
    from refmatrix.verbs import ann_similarity
    return ann_similarity(distance)


def _recall_display_score(h: dict) -> "float | None":
    """Display score (higher = better, agrees with rank order) for a recall
    hit. A fused hit carries an RRF `score` — use it directly. A pure-dense
    hit carries an L2 `distance` — convert to cosine similarity."""
    from refmatrix.verbs import display_score
    return display_score(h)


def _global_recall_rows(q, *, k, recent, since_s, timeout=30.0, retries=2):
    """Single-sourced in verbs.global_recall_rows (plan-3)."""
    from refmatrix.verbs import global_recall_rows
    return global_recall_rows(q, k=k, recent=recent, since_s=since_s,
                              timeout=timeout, retries=retries)


def _merge_scope(project_rows, global_rows, k, scope):
    """Single-sourced in verbs.merge_scope (plan-3)."""
    from refmatrix.verbs import merge_scope
    return merge_scope(project_rows, global_rows, k, scope)


def _render_memory_gmd(rows, *, query: str | None = None,
                       mode: str | None = None,
                       partition: str | None = None) -> str:
    return _render_memory_gmd_spans(rows, query=query, mode=mode, partition=partition)[0]


def _render_memory_gmd_spans(rows, *, query: str | None = None,
                             mode: str | None = None, partition: str | None = None
                             ) -> "tuple[str, list[tuple[int, int] | None]]":
    """Render memory recall hits as a single GMD document.

    Each row becomes an H2 node with `{#id}` anchor; the whole doc gets
    a `gmd: "0.1"` frontmatter envelope with a deterministic doc id.
    `rel:` edges are derived from row tags (session-id) and the
    partition. Content is rendered as a markdown blockquote so newlines
    inside the body don't break the GMD shape.

    Also returns, per row, the byte span of its name in its own `## <name>` heading (None
    for a nameless row): the recall channel's delivered spans come from where the renderer
    put each name, never from searching the text (21.1 ch-bsd r2 #m1, 2026-10-19).
    """
    import hashlib as _h
    import time as _t

    ts_iso = _t.strftime("%Y-%m-%dT%H-%M-%S")
    seed = f"{query or ''}|{mode or ''}|{ts_iso}"
    doc_hash = _h.sha1(seed.encode()).hexdigest()[:8]
    doc_id = f"recall-{ts_iso}-{doc_hash}"

    title_q = (query or "").replace('"', "'")
    if len(title_q) > 60:
        title_q = title_q[:57] + "..."
    title = (
        f"recall: {title_q}" if query else f"recall: {mode or 'memory'}"
    )

    lines: list[str] = [
        "---",
        'gmd: "0.1"',
        f"id: {doc_id}",
        f'title: "{title}"',
    ]
    if query:
        lines.append(f'query: "{title_q}"')
    if mode:
        lines.append(f"mode: {mode}")
    if partition:
        lines.append(f"partition: {partition}")
    lines.append("tags: [recall, memory]")
    lines.append("---")
    lines.append("")
    lines.append("# recall {#root}")
    lines.append("")

    marks: "list[int | None]" = []
    for m in rows:
        anchor = m.get("name") or f"memory-{m.get('id')}"
        score = m.get("score")
        mtype = m.get("mtype") or "memory"
        created = m.get("created_at")
        when = ""
        if created:
            try:
                when = " · when: " + _t.strftime(
                    "%Y-%m-%dT%H:%MZ", _t.gmtime(float(created))
                )
            except Exception:
                pass
        if isinstance(score, (int, float)):
            score_str = f" · score: {score:.3f}"
        else:
            score_str = ""

        marks.append(len(lines) if m.get("name") else None)
        lines.append(f"## {anchor} {{#{anchor}}}")
        lines.append(f"mtype: {mtype}{score_str}{when}")

        content = (m.get("content") or "").strip()
        if content:
            if len(content) > 2000:
                content = content[:2000].rstrip() + " …"
            for cl in content.splitlines():
                lines.append(f"> {cl}")

        # When --degree>0 attached a context bundle to this row, fold
        # it into the GMD as a fenced block so prompt-injection
        # consumers see graph + body inline instead of having to
        # re-fetch.
        ctx = (m.get("context") or "").strip()
        if ctx:
            lines.append("")
            lines.append("```")
            for cl in ctx.splitlines():
                lines.append(cl)
            lines.append("```")

        # Provenance: session-derived memories point back via the
        # standard GMD `derives-from` verb. `part-of` ties every hit
        # to the synthesized root so a reader can enumerate the doc's
        # contents as a single subgraph.
        for t in (m.get("tags") or []):
            if isinstance(t, str) and t.startswith("session:"):
                sess = t[len("session:"):]
                short = sess[:8] if sess else "unknown"
                lines.append(
                    f"rel: derives-from -> [[session-{short}]]"
                )
                break
        lines.append("rel: part-of -> [[#root]]")
        lines.append("")

    text = "\n".join(lines).rstrip() + "\n"
    starts, pos = [], 0
    for ln in lines:
        starts.append(pos)
        pos += len(ln.encode("utf-8")) + 1
    spans = [(starts[li] + len("## "), len(str(rows[i]["name"]).encode("utf-8")))
             if li is not None else None for i, li in enumerate(marks)]
    return text, spans


def _parse_duration(text: str) -> float:
    """Parse `30m`, `1h`, `7d`, `2w` (or bare seconds) → seconds. The parser
    lives in verbs (the MCP tool accepts the same spellings); this wrapper
    only translates the error into click's."""
    from refmatrix.verbs import VerbError, parse_duration
    try:
        return parse_duration(text)
    except VerbError as e:
        raise click.BadParameter(str(e)) from e


@memory_grp.command("recall")
@click.argument("query", required=False)
@click.option("--prompt", "prompt_query", default=None,
              help="Alias for the positional query. Convenience for "
                   "hook payloads that resolve the prompt themselves.")
@click.option("--text", "text", default=None,
              help="Alias of the positional query / --prompt, for parity "
                   "with context / scan-prompt.")
@click.option("--stdin-json", "stdin_json", is_flag=True,
              help="Read a Claude Code UserPromptSubmit JSON envelope "
                   "from stdin and use its `.prompt` field as the "
                   "query. Drop-in for the UserPromptSubmit hook.")
@click.option("--k", "-k", type=int, default=10, show_default=True)
@click.option("--recent", is_flag=True,
              help="Phase C2: return the most recent memories by "
                   "entities.created_at DESC (no dense embedder needed). "
                   "Pair with --since to bound the window.")
@click.option("--since", default=None,
              help="With --recent, time window (e.g. 30m, 1h, 7d). "
                   "Default: all memories.")
@click.option("--session-start", "session_start", is_flag=True,
              help="Phase C2: shorthand for `--recent --since 7d` — "
                   "the top-k recent memories suitable for injecting "
                   "into a fresh session's context.")
@click.option("--json", "as_json", is_flag=True,
              help="Emit JSON instead of a Rich table — friendlier "
                   "for hook scripts piping the output into a prompt.")
@click.option("--gmd", "as_gmd", is_flag=True,
              help="Emit a GMD document (gmd:\"0.1\" frontmatter + one "
                   "H2 node per hit with rel: edges). Use as drop-in "
                   "graph-shaped context for prompt injection — readers "
                   "can `[[memory-id]]` cite hits without grepping. "
                   "Mutually exclusive with --json.")
@click.option("--kinds", "-K", "kinds", multiple=True, callback=_split_kinds,
              help="Entity kinds to recall from. Repeat the flag or pass "
                   "a comma-separated list (`-K memory,doc`). Use this to "
                   "include curated `.md` memory files ingested as kind=doc "
                   "alongside intuition observations (kind=memory). "
                   "Default: memory.")
@click.option("--exclude-mtype", "exclude_mtype", multiple=True,
              callback=_split_csv,
              help="Filter out memories whose mtype matches any of the "
                   "given values. Repeat the flag or pass a comma-separated "
                   "list (`--exclude-mtype session-request,session-milestone`). "
                   "Glob patterns supported (fnmatch), so namespaced mtypes "
                   "filter by prefix: `--exclude-mtype 'session/*'` hides "
                   "session/recall-state + session/digest in one value. "
                   "Filter is applied client-side after the recall RPC "
                   "returns.")
@click.option("--include-subjects", "include_subjects", is_flag=True, default=False,
              help="Opt back into live subject rows (a subject is a compile artefact: "
                   "its members are the hits, so it is hidden by default). A subject "
                   "marked stale stays hidden.")
@click.option("--pack", "pack", is_flag=True, default=False,
              help="Emit the pointer-first pack (task 25.1): a header, one "
                   "`- <name> — <title> — <hook>  (rmx memory get …)` line per hit, whole "
                   "bodies while they fit, and a `+N more: <cmd>` trailer, within "
                   "--max-bytes UTF-8 bytes. What the generated hooks print.")
@click.option("--max-bytes", "max_bytes", type=int, default=None,
              help="UTF-8 byte budget of --pack. Default: the hook channel's entry in "
                   "refmatrix.hook_budget (RMX_HOOK_BUDGET_BYTES overrides every channel).")
@click.option("--include-session", is_flag=True, default=False,
              help="Opt back into session/* memories (save-state handoffs, "
                   "STM digests) in the always-on hook modes (--session-start / "
                   "--stdin-json), which exclude them by default. Their multi-KB "
                   "bodies otherwise dominate the per-prompt injection budget; "
                   "`rmx recall-state` surfaces the latest handoff on demand.")
@click.option("--degree", default=0, type=int,
              help="When >0, attach a context bundle (body + one-hop "
                   "neighbors with their bodies) to each hit. JSON output "
                   "gains a `context` field per row; table output appends "
                   "the rendered context block under each row. Cost is N "
                   "extra daemon context calls; keep low for hook latency.")
@click.option("--rerank/--no-rerank", "rerank", default=None,
              help="Cross-encoder rerank of the dense/fused shortlist "
                   "(daemon-side, subprocess model). Default: RMX_RERANK. "
                   "Reorders only \u2014 it cannot surface a memory retrieval "
                   "missed, so raise -k if recall is the problem. Note the "
                   "score column then shows cross-encoder logits, not cosine "
                   "similarity: comparable within one result set, not across.")
@click.option("--fuse/--no-fuse", "fuse", default=False, show_default=True,
              help="--fuse (opt-in): RRF-fuse dense ANN with symbolic "
                   "content_rank (BM25), so rare-keyword queries surface the "
                   "lexically-exact memory dense alone misses. The lexical win "
                   "is a scale effect; on small memory sets it is muted/mixed, "
                   "so it stays opt-in until a labeled memory-recall eval tunes "
                   "rrf_k. Default = pure dense ANN.")
@click.option("--scope", type=click.Choice(["project", "global", "both"]),
              default="project", show_default=True,
              help="project: this store only. global: the shared cross-project "
                   "behavior store only. both: round-robin merge so global "
                   "behavior memories surface alongside project hits (what the "
                   "recall hook uses).")
@click.option("--subject", default=None,
              help="Recall the memories filed under a SUBJECT (ADR-0002): walk "
                   "the `part-of` index for this subject (id, `subject_<slug>` "
                   "name, or bare label), newest first. Composes with "
                   "--exclude-mtype / -k. The cross-session 'everything on X'.")
@click.option("--verbose", "verbose", is_flag=True, default=False,
              help="Also say on stderr which leg served the recall (replica snapshot or "
                   "daemon RPC, and which embedder). Never changes the rows.")
@click.option("--timeout", "timeout", type=float, default=30.0, show_default=True,
              help="Budget in seconds for the WHOLE recall (partition probe, "
                   "recall, per-hit fetch, global store, rerank, context) — the "
                   "same default the verb and the MCP tool use; the generated "
                   "hooks pass their own (5 per prompt, 10 at SessionStart, 30 "
                   "at PreCompact). In the hook modes a busy daemon past the "
                   "budget is a stderr warning + an empty result + exit 0 — a "
                   "hook may shout, it may not hold the turn for the store.")
def memory_recall(query, prompt_query, text, stdin_json, k, recent, since,
                  session_start, as_json, as_gmd, kinds, exclude_mtype,
                  include_subjects, pack, max_bytes,
                  include_session, degree, fuse, scope, subject, rerank, verbose, timeout):
    """Memory retrieval. Three modes:

    Dense (default): pure dense ANN (cosine over bge-small vectors) on the
    memory partition. Requires the [dense] extra + embedded memories
    (rmx embed --kinds memory).

    Hybrid (--fuse, opt-in): RRF fusion of dense ANN with symbolic
    content_rank (BM25 over the mentions index). content_rank rewards rare
    exact query terms that a 384-dim dense vector dilutes into topical space,
    so a rare-keyword query surfaces the lexically-exact memory dense alone
    ranks far down. The win is a scale effect — muted/mixed on small memory
    sets — so it is opt-in until a labeled memory-recall eval tunes rrf_k.

    Recent (--recent): newest-first ordering by created_at; no dense
    embedder needed. Pair with --since 1h / 7d to bound the window.

    Session-start (--session-start): shorthand for `--recent --since 7d`,
    the SessionStart hook's preferred mode per ADR-0001 Phase C."""
    # Task 21.1 R3/R4/R11: ONE `kind=recall` query.log row per call on every exit — a hook
    # that degrades past its budget writes its row too (outcome `skipped_budget` / `error`),
    # so a skipped prompt is never read as "recall ran and delivered 0" — and ONE emission
    # of the call's recall events, after its payload is written.
    rec = _RecallCall(stdin_json=bool(stdin_json), session_start=bool(session_start),
                      recent=bool(recent or session_start))
    with log_query(None, kind="recall", body="", source="memory-recall", root=_root,
                   budget_s=float(timeout)) as tlog:
        rec.tlog = tlog
        try:
            _memory_recall_impl(query, prompt_query, text, stdin_json, k, recent, since,
                                session_start, as_json, as_gmd, kinds, exclude_mtype,
                                include_session, degree, fuse, scope, subject, rerank,
                                timeout, rec=rec, include_subjects=include_subjects,
                                pack=pack, max_bytes=max_bytes, verbose=verbose)
        finally:
            rec.close_row()
    rec.emit()


def _memory_recall_impl(query, prompt_query, text, stdin_json, k, recent, since,
                        session_start, as_json, as_gmd, kinds, exclude_mtype,
                        include_session, degree, fuse, scope, subject, rerank, timeout,
                        *, rec: "_RecallCall", include_subjects: bool = False,
                        pack: bool = False, max_bytes: "int | None" = None,
                        verbose: bool = False):
    """The body of `rmx memory recall`; `rec` records the query, the payload, the retrieved
    and delivered items and a degrade for the wrapper's row and events."""
    # The budget clock starts HERE, before the partition probe: the probe
    # used to spend its own 5 s and the recall then started at zero
    # (bsd-plan2-r6 #b-1: wall = 2× budget on a held writer).
    import time as _time
    budget = float(timeout)
    _t_start = _time.monotonic()
    _memory_intent("memory_recall", partition_timeout=min(5.0, budget))
    if sum(bool(x) for x in (as_json, as_gmd, pack)) > 1:
        raise click.ClickException(
            "--json, --gmd and --pack are mutually exclusive"
        )
    if session_start:
        recent = True
    # The 21.1 channel this call serves, and (task 25.1 R1) the pack's byte budget resolved
    # NOW, before any leg can degrade: a non-integer RMX_HOOK_BUDGET_BYTES is a configuration
    # error that exits non-zero naming the variable, never a silent `[]`.
    from refmatrix import telemetry as _tel_mod
    rec_channel = _tel_mod.recall_channel(session_start=bool(session_start),
                                          stdin_json=bool(stdin_json), recent=bool(recent),
                                          invocation=rec.invocation)
    pack_bytes = None
    if pack:
        from refmatrix import hook_budget as _hb
        _mode = ("session-start" if session_start else "recent" if recent else
                 "subject" if subject else "dense")
        # The mode → channel map is the verb's, one copy (bsd-cah confirm-lite #s-3, L208).
        from refmatrix.verbs import _PACK_CHANNEL_OF_MODE
        _key = rec_channel if rec_channel in _hb.CHANNEL_BUDGET_BYTES else \
            _PACK_CHANNEL_OF_MODE.get(_mode, "prompt_recall")
        try:
            pack_bytes = _hb.resolve(_key, max_bytes)
        except ValueError as e:
            raise click.ClickException(str(e)) from e
        rec.pack, rec.pack_bytes = True, pack_bytes
    elif max_bytes is not None:
        raise click.ClickException("--max-bytes bounds the --pack payload; pass --pack")
    # Uniform resolution: positional query > --text > --prompt > --stdin-json
    # envelope. read_stdin=False so --recent doesn't consume an unrelated pipe;
    # an explicit --stdin-json still reads + parses (raising on bad JSON).
    q, _envelope = _resolve_query_env(query, text, prompt_query, stdin_json=stdin_json,
                                      read_stdin=False)
    rec.set_query(q, _envelope)
    if stdin_json and not q:
        # UserPromptSubmit hook fired with an empty prompt (slash command,
        # /clear, /resume etc): non-fatal — emit a parseable empty artifact so
        # the hook can detect "no recall" deterministically, and exit 0.
        rec.nothing_asked = True
        if pack:
            return              # a pack of nothing is nothing: the hook injects no context
        if as_json:
            click.echo("[]")
        elif as_gmd:
            click.echo(_render_memory_gmd(
                [], query=None, mode="empty",
                partition=_resolve_partition(),
            ))
        return
    if not recent and not q and not subject:
        raise click.ClickException(
            "rmx memory recall needs a QUERY (or --text / --prompt / "
            "--stdin-json), --recent, --session-start, or --subject"
        )

    exclude_mtypes = set(exclude_mtype) if exclude_mtype else set()
    # Always-on injection hooks (SessionStart --session-start, UserPromptSubmit
    # --stdin-json) must NOT re-dump save-state / STM-digest bodies every prompt:
    # they're multi-KB each and at -k 5 blow the injection budget → "Output too
    # large" truncation (cliquedb UX report 2026-07-09). Exclude the session/*
    # mtype family by default in these modes; --include-session opts back in.
    # The latest handoff still surfaces on demand via `rmx recall-state`
    # (handoff.compose_recall_state — a different path from this recall).
    # The verb hides session/* unless told otherwise; the CLI's non-hook
    # modes (`--recent`, a query, `--subject`) SHOW them — an operator
    # affordance, stated as a named parameter (ch-bsd plan-3 #sk-5) rather
    # than an empty exclude list. --exclude-mtype always wins.
    # RMX_INVOCATION_SOURCE=hook is exported by every generated hook command
    # (HOOK_ENV), so the PreCompact `--recent` recall degrades like the other
    # two instead of failing the hook (bsd-plan2-r6 #m-3).
    hook_mode = bool(session_start or stdin_json
                     or os.environ.get("RMX_INVOCATION_SOURCE") == "hook")
    if hook_mode and not include_session:
        exclude_mtypes.add("session/*")
    # Task 25.1 R2 (19.1 R2): a subject row is not a hit unless asked for; the patterns the
    # replica fall-through below filters with are the verb's own.
    from refmatrix import verbs as _verbs_mod
    _filter_patterns = _verbs_mod.recall_patterns(sorted(exclude_mtypes),
                                                  include_session=True,
                                                  include_subjects=include_subjects)
    verb_include_session = include_session or not hook_mode
    verb_exclude = sorted(exclude_mtypes) or None
    # The budget (ch-bsd plan-2 r5 #b-1: the per-prompt hook held the turn
    # ~20 s p50 live, unbounded). Hook modes: 5 s; a busy daemon past it is a
    # warning + empty answer + exit 0, never exit 2 (that erases the prompt).
    def _left(default: float) -> float:
        rem = budget - (_time.monotonic() - _t_start)
        if rem <= 0:
            raise _verbs.VerbBusyError(
                f"recall not confirmed within {budget:g}s — daemon busy; "
                f"the hook skipped this turn")
        return min(default, rem)

    def _degrade_or_raise(e: Exception):
        """Hook modes degrade loudly; interactive use fails loudly.

        A raw transport error (the dense leg's `memory_recall` dial) is typed
        and worded by THE classifier (task 3.6 #r10-amend S2, ch-bsd plan-3
        r10 #s-2, 2026-10-19): it used to call a refused socket "daemon busy
        (recall not confirmed …)". An already-typed `VerbError` keeps its words."""
        from rich.markup import escape as _escape
        if isinstance(e, _verbs.VerbError):
            c = e
        else:
            c = _verbs.classify_transport_error(e, op="memory_recall", root=_root(),
                                                timeout=budget)
        if not hook_mode:
            raise click.ClickException(f"{c}")
        # R4 (21.1): classified by exception TYPE under the hook's budget (a refused or reset
        # connection degrades too, and is an `error`, not a budget skip). The recorder gets the
        # RAW exception; the words are the classifier's (plan-3 task 3.6 S2). Since task 25.1
        # R5 the dial happens inside the verb, so the raw exception is the transport CAUSE of
        # the verb's typed error (`raise … from e`): a refused connect stays
        # `ConnectionRefusedError` and a mid-answer close `JSONDecodeError` (both `error`),
        # never the busy wrapper's `skipped_budget` (2026-11-13).
        rec.degraded(_raw_transport_cause(e))
        click.echo(f"# rmx: warning: recall skipped: {c}", err=True)
        if pack:
            return              # d8: nothing on stdout -- the hook injects no context
        if as_json:
            click.echo("[]")
        elif as_gmd:
            click.echo(_render_memory_gmd([], query=q, mode="skipped",
                                          partition=_resolve_partition()))
        else:
            console.print(f"[yellow]recall skipped[/] ({_escape(str(c))})")

    from refmatrix import verbs as _verbs

    def _warn(msg: str) -> None:
        click.echo(f"# rmx: warning: {msg}", err=True)

    def _say_verb_warnings(res: dict) -> None:
        """The verb's `warnings`, said on stderr. A `recall leg: …` line names the leg that
        SERVED; it is not a warning (task 25.1 rev 7 F6, 2026-11-13: every recall, the
        per-prompt hook included, printed it under `warning:`). It stays in the verb's
        `warnings` (R5: MCP callers read it there) and is printed only under `--verbose`."""
        for w in res.get("warnings") or []:
            if _verbs.is_recall_leg_line(w):
                if verbose:
                    click.echo(f"# rmx: {w}", err=True)
            else:
                _warn(w)

    def _global_rows(qq, *, recent_flag, since):
        """Global-store rows for the --scope both/global merge, with the SAME
        exclusion applied as the project side (2026-07-09: without it global
        save-state / digest rows leaked past the filter). Over-fetch when
        filtering so the merge still has k. A global store that does not
        answer is a stderr warning on `both`, fatal on `global`."""
        gk = k * 10 if exclude_mtypes else k
        try:
            # under the SAME deadline, one attempt (bsd-plan2-r6 #b-1: the
            # dense path's global leg carried no budget at all — 30 s × 3)
            grows = _global_recall_rows(qq, k=gk, recent=recent_flag, since_s=since,
                                        timeout=_left(30.0), retries=0)
        except _verbs.VerbError as e:
            # VerbBusyError included: a budget spent before this leg (live
            # 2026-09-15: the rerank ate it) must not throw the project rows
            # away with a traceback — the global rows are omitted and said.
            if scope == "global":
                raise click.ClickException(str(e))
            _warn(f"global rows omitted: {e}")
            grows = []
        return _verbs.recall_rows_filter(grows, _filter_patterns)

    def _attach_context(rows: list[dict]) -> list[dict]:
        """--degree>0: context bundle per row. Daemon up → the shared
        verbs.attach_context (same `context` op as `rmx context`). Daemon
        down → degraded in-process build on the lock-free reader, a CLI-only
        courtesy the daemon-routed verb does not offer."""
        if degree <= 0:
            return rows
        from refmatrix import daemon as daemon_mod
        root = _root()
        if daemon_mod.ping(root):
            ws: list[str] = []
            rows = _verbs.attach_context(root, rows, degree, _resolve_partition(), ws)
            for w in ws:
                _warn(w)
            return rows
        from refmatrix.context import build_context, render_text
        rs = _read_store()
        for row in rows:
            try:
                b = build_context(rs, row["name"], degree=degree,
                                  _entities_explicit=False, _tokens_explicit=False)
                row["context"] = render_text(b)
            except Exception as e:  # noqa: BLE001 — named on the row + stderr
                row["context"] = None
                row["context_error"] = str(e)
                _warn(f"context for {row.get('name')!r}: {e}")
        return rows

    if subject or recent:
        # ONE implementation of "which rows" (verbs.memory_recall): the
        # session-start 7d default + widen-when-empty, the session/*
        # exclusion, the scope merge, and subject leaves. This command only
        # renders. Daemon down: the verb refuses (it is daemon-routed); the
        # CLI degrades to the lock-free replica for the recent modes and says
        # so on stderr — never a silent empty answer, never the writer slot.
        widened = False
        # Hook mode with a lock-free replica on disk: the daemon gets a short
        # slice, then the replica answers — a watcher flush of ONE edited file
        # held the writer lock for seconds and every hook answered `[]` for
        # the whole budget (live 2026-09-15 03:36). Without a replica the
        # hook still degrades to `[]` (never the writer slot, never the turn).
        _replica = _reader_store() if hook_mode else None
        try:
            # `_left` raises past the deadline — inside the try, so a probe
            # that spent the budget degrades like every other busy leg
            _verb_timeout = (_left(budget) if _replica is None
                             else min(_left(budget), RECALL_DAEMON_SLICE_S))
            _recall_trace: list = []
            res = _verbs.memory_recall(
                _root(), k=k, scope=scope, since=since, trace=_recall_trace,
                recent=bool(recent), session_start=bool(session_start),
                exclude_mtype=verb_exclude, include_session=verb_include_session,
                # the REMAINING budget: the verb starts its own clock, and the
                # probe above already spent part of ours (r7: 2× budget)
                subject=subject, degree=0 if pack else degree, timeout=_verb_timeout,
                # resolved once above, under this budget (bsd-plan3-r5 #m-4)
                partition=_resolve_partition(),
                include_subjects=include_subjects, pack=pack, max_bytes=pack_bytes,
                channel=rec_channel)
            rows = res["memories"]
            packed = res if pack else None
            rec.supersede = res.get("supersede")
            rec.retrieved = list(_recall_trace) or list(rows)
            widened = bool(res.get("widened"))
            _say_verb_warnings(res)
        except (_verbs.VerbBusyError, _verbs.VerbAbsentError) as e:
            rs = _replica if _replica is not None else (
                _reader_store() if isinstance(e, _verbs.VerbBusyError) else None)
            if rs is None:
                if isinstance(e, _verbs.VerbBusyError) and hook_mode:
                    _degrade_or_raise(e)          # busy and nothing lock-free to read
                    return
                # Absent → in-process; busy without a replica → a read-worded
                # error (r4 #m-6), never the writer slot.
                rs = _read_store()
            # The lock-free replica reader serves the READ, and says so
            # (ch-bsd plan-3 r3 #m-5) — after it opened.
            since_s = _parse_duration(since) if since else (
                7 * 86400.0 if session_start else None)
            click.echo(f"# rmx: {e}; reading the replica", err=True)
            if subject:
                rows = _verbs.recall_rows_filter(rs.subject_leaves(subject),
                                                 _filter_patterns)[:k]
            else:
                # The SAME rule as the verb (verbs.recent_rows): over-fetch,
                # filter, widen a DEFAULT window when empty.
                rows, widened = _verbs.recent_rows(
                    lambda since_secs, limit: _verbs.recall_rows_filter(
                        rs.recent_memories(since_seconds=since_secs, limit=limit), []),
                    k=k, patterns=_filter_patterns, since_seconds=since_s,
                    widen_if_empty=bool(session_start and since is None))
                if widened:
                    since_s = None
            rec.retrieved = list(rows)
            from refmatrix import supersede as _supersede
            if rec_channel in _supersede.HOOK_CHANNELS and scope != "global" and rows:
                # bug-325 (bsd-325 r1 S1): the replica fall-through bypasses the verb, so the
                # hook's live-successor step runs here, on the same replica, said and counted.
                _sws: list[str] = []
                rows, rec.supersede = _supersede.live_rows(
                    lambda fn: fn(rs), rows, _sws,
                    budget - (_time.monotonic() - _t_start))
                for w in _sws:
                    _warn(w)
            if scope != "project":
                rows = _merge_scope(rows, _global_rows(None, recent_flag=True, since=since_s),
                                    k, scope)
            packed = None
            if pack:
                # The verb's packer on the fall-through's final rows (R4: once, after the
                # merge and the exclusion) -- never a CLI renderer of its own.
                # Its warnings (an unreadable curated-hooks index) go to stderr like the
                # verb's (bsd-251 s-2, 2026-11-14: this call passed no list and the failure
                # was dropped).
                # This step runs INSIDE the busy/absent handler, so the sibling
                # `except VerbError` below cannot see a VerbError it raises (a budget
                # VerbArgsError, a curated-hooks failure): it becomes the same ONE `Error:`
                # line here, never a traceback (bsd-251 r9 m-b, 2026-11-14).
                _pack_ws: list[str] = []
                try:
                    packed = {"memories": rows, **_verbs.pack_recall(
                        _root(), rows, k=k, query=None, max_bytes=pack_bytes,
                        channel=rec_channel, since=since, subject=subject,
                        mode=("subject" if subject else
                              "session-start" if session_start else "recent"),
                        warnings=_pack_ws)}
                except _verbs.VerbError as pe:
                    raise click.ClickException(str(pe)) from pe
                for w in _pack_ws:
                    _warn(w)
            else:
                rows = _attach_context(rows)
        except _verbs.VerbError as e:
            raise click.ClickException(str(e))
        if widened:
            click.echo("# rmx: nothing in the 7d window; widened to newest", err=True)
        if packed is not None:
            _echo_pack(rec, packed)
            return
        rec.delivered = rows
        if as_json:
            import json as _json
            rec.echo(_json.dumps(rows, indent=2), json_mode=True)
            return
        if as_gmd:
            mode_tag = ("subject" if subject else
                        "session-start" if session_start else "recent")
            text, spans = _render_memory_gmd_spans(rows, query=None, mode=mode_tag,
                                                   partition=_resolve_partition())
            rec.echo(text, spans=spans)
            return
        if not rows:
            console.print(f"[yellow]no memories filed under subject[/] {subject!r}"
                          if subject else "[yellow]no memories in window[/]")
            return
        # 21.1 ch-bsd r2 #b1 (2026-10-19): this table printed through `console.print`, so
        # its payload was never captured and every delivered event was dropped as
        # unspanned. It goes through THE recall table path, like the query table.
        _echo_recall_table(
            rec, ("rank", "id", "name", "mtype", "content"),
            [([str(i), str(m["id"]), m["name"], m.get("mtype") or "",
               (m.get("content") or "")[:80]], m) for i, m in enumerate(rows, 1)],
            name_col=2, ctx_rows=rows if degree > 0 else [])
        return

    # Dense / hybrid: the rows are the VERB's (task 25.1 R5, d6, 2026-11-11). This branch used
    # to run its own replica-first leg, its own daemon RPC, its own per-hit fetch and its own
    # `kind=doc` leg -- a second "which rows" beside `verbs._memory_recall_rows`, so the hook,
    # MCP and the interactive CLI could answer the same question differently (bug-164's sixth
    # sighting). It now resolves the partition under the budget, calls the verb, and renders.
    root = _root()
    kinds_list = list(kinds) if kinds else ["memory"]
    # Resolve the memory partition ONCE under the budget (the legacy probe
    # takes the writer lock daemon-side) and pin it on the verb call.
    try:
        if not _partition_override and not os.environ.get("RMX_PARTITION"):
            _dense_partition = _memory_partition_default(timeout=_left(10.0))
        else:
            _dense_partition = _resolve_partition()
    except _verbs.VerbBusyError as e:
        _degrade_or_raise(e)
        return
    _trace: list = []
    # Task U1 L280 (2): the hook's prompt recall asks the recall leg that serves it for its
    # prompt's concept ids (the cue), so no second snapshot is opened for them.
    from refmatrix import use_observations as _uo
    if _uo.observed(rec_channel, rec.invocation):
        rec.cue_req = {"terms": _uo.gate_terms(q)}
    try:
        res = _verbs.memory_recall(
            root, query=q, k=k, scope=scope, kinds=kinds_list, fuse=fuse, rerank=rerank,
            exclude_mtype=verb_exclude, include_session=verb_include_session,
            include_subjects=include_subjects, degree=0, partition=_dense_partition,
            pack=pack, max_bytes=pack_bytes, timeout=_left(budget), trace=_trace,
            # d10: a hook cannot spawn a private worker or load a model (6-33 s against
            # 5 s); an interactive call may, but only when no daemon answers.
            embedder_policy="hub_only" if hook_mode else "shared", channel=rec_channel,
            cue=rec.cue_req)
    except (_verbs.VerbBusyError, _verbs.VerbAbsentError) as e:
        rec.retrieved = list(_trace)
        _degrade_or_raise(e)
        return
    except _verbs.VerbError as e:
        raise click.ClickException(str(e))
    rec.retrieved = list(_trace)
    rec.supersede = res.get("supersede")
    _say_verb_warnings(res)
    rows = res["memories"]
    if pack:
        _echo_pack(rec, res)
        return
    if not rows:
        if as_gmd:
            click.echo(_render_memory_gmd(
                [], query=q, mode="hybrid",
                partition=_resolve_partition(),
            ))
            return
        if as_json:
            click.echo("[]")          # a JSON consumer gets JSON, not prose
            return
        console.print("[yellow]no recall hits[/] (have memories been embedded? "
                      "rmx embed --kinds memory)")
        return
    if as_json or as_gmd:
        rows = _attach_context(rows)
        rec.delivered = rows
        if as_gmd:
            text, spans = _render_memory_gmd_spans(rows, query=q, mode="hybrid",
                                                   partition=_resolve_partition())
            rec.echo(text, spans=spans)
        else:
            import json as _json
            rec.echo(_json.dumps(rows, indent=2), json_mode=True)
        return
    cells: "list[tuple[list[str], dict | None]]" = []
    for i, m in enumerate(rows, 1):
        score = m.get("score") if m.get("scope") != "global" else None
        cells.append(([str(i), f"{score:.4f}" if isinstance(score, float) else "—",
                       str(m.get("id")), str(m.get("name"))], m))
    # 21.1 ch-bsd r1 #b3 (spec rev round 13, 2026-10-19): the table is the agent's default
    # `recall` channel, so it goes through THE recall table path (`_echo_recall_table`).
    _echo_recall_table(rec, ("rank", "score", "id", "name"), cells, name_col=3,
                       ctx_rows=(_attach_context(list(rows)) if degree > 0 else []))


def _raw_transport_cause(e: BaseException) -> BaseException:
    """The first NON-verb exception in `e`'s `__cause__` chain (the socket / JSON error a
    `daemon.call` raised under `verbs.classify_transport_error`), else `e` itself. A verb error
    with no transport cause (a spent deadline, a busy or absent daemon found by `ping`, d8's
    no-daemon refusal) is recorded as itself."""
    from refmatrix import verbs as _verbs
    cur: "BaseException | None" = e
    seen: set = set()
    while cur is not None and id(cur) not in seen:
        if not isinstance(cur, _verbs.VerbError):
            return cur
        seen.add(id(cur))
        cur = cur.__cause__
    return e


def _echo_pack(rec: "_RecallCall", res: dict) -> None:
    """THE `--pack` output (task 25.1 R3/R9): the verb's `text`, written once, with the pack's
    own per-named-hit byte spans (hook line + body) for 21.1's single `delivered` emitter. The
    delivered rows are exactly the NAMED ones (a prefix of the verb's rows): a hit the budget
    trimmed is never logged as delivered."""
    named = list(res.get("named") or [])
    rows = list(res.get("memories") or [])
    if [r.get("name") for r in rows[:len(named)]] != named:
        raise click.ClickException(
            f"recall pack names {named} but the verb's rows begin "
            f"{[r.get('name') for r in rows[:len(named)]]}; refusing to log spans for rows "
            f"the payload does not carry")
    rec.delivered = rows[:len(named)]
    rec.pack_res = res
    text, spans = res["text"], list(res.get("spans") or [])
    plan = rec.holdout_plan()
    if plan is not None and text:
        # Task U1 D3: the chosen hits' hook lines leave the pack; nothing takes their place.
        from refmatrix import telemetry as _tel, use_observations as _uo
        items = [{**_tel.recall_item(r, rank=i), **sp,
                  "metadata": r.get("metadata"),
                  "source_path": r.get("source_path") or r.get("path")}
                 for i, (r, sp) in enumerate(zip(rec.delivered, spans), 1)]
        # The arm is chosen by file (L291 (1)), so each hit's path is known before selection.
        _uo.set_paths(items, {}, _root().parent)
        if len(spans) != len(rec.delivered):
            # L291 (9) M2: a pack whose spans and named rows disagree holds nothing out; said
            # and counted, never silent.
            plan._stop(f"the pack named {len(rec.delivered)} hit(s) but gave {len(spans)} "
                       f"span(s)")
        chosen = plan.select(items) if len(items) == len(rec.delivered) else []
        if chosen:
            payload, kept, done = _uo.withhold(text.encode("utf-8"), items, chosen)
            text = payload.decode("utf-8")
            keep = [i for i in range(len(items)) if i not in set(done)]
            rec.held = [rec.delivered[i] for i in done]
            rec.delivered = [rec.delivered[i] for i in keep]
            rec.delivered_ranks = [i + 1 for i in keep]
            spans = [{k: v for k, v in it.items()
                      if k in ("offset_bytes", "bytes", "body_offset_bytes", "body_bytes")}
                     for it in kept]
    rec.echo(text, spans=spans, nl=False)


def _one_line(text: str) -> str:
    """A table cell on ONE line: a newline in a memory's content made rich print a row over
    several lines, so a row's line could no longer be found by its index."""
    return " ".join(str(text).splitlines())


def _echo_recall_table(rec: "_RecallCall", columns: "tuple[str, ...]",
                       cells: "list[tuple[list[str], dict | None]]", *, name_col: int,
                       ctx_rows: "list[dict]") -> None:
    """THE text-table output of `rmx memory recall` (the query table and the `--recent` /
    `--subject` table both): render, record where each delivered row's NAME lands, write the
    payload through `rec.echo` with those spans, and set `rec.delivered`.

    One path so no table can print around the capture: r1 #b3 fixed the query table and the
    recent table kept `console.print`, logging 0 delivered for every agent `--recent` call
    (21.1 ch-bsd r2 #b1, 2026-10-19). Spans come from the RENDERER's layout (row i is body
    line i, the name is the start of cell `name_col`), never from searching the text: a
    search found a memory named `name` / `rank` / `1` in the header or the rank cell
    (r2 #m1). `cells` pairs each displayed row with the row it delivers (None for a hit whose
    memory could not be fetched, shown as `?`, delivered nowhere). `ctx_rows` (degree > 0)
    adds each row's context block below the table, in the same payload.

    Cells are rich `Text`, never markup: no tag, escape or emoji is interpreted, so a name
    prints VERBATIM. Markup + `rich_escape` printed `fix:smile:now` as `fix😄now` and
    `trail\\` with a doubled backslash, and the span check (`startswith`) still claimed it
    (21.1 ch-bsd r3 #m1, 2026-10-19). A span now requires the name to be followed by the
    cell's padding or the ` [global]` label. The label is THIS function's: a delivered row
    whose `scope` is `global` is labelled here, for every route -- the `--recent` /
    `--subject --scope both` table printed global rows unlabelled while the query caller
    added the suffix itself (r3 #m2)."""
    from rich.text import Text
    t = Table(*columns)
    labels: "list[str]" = []
    for row_cells, row in cells:
        label = " [global]" if row is not None and row.get("scope") == "global" else ""
        labels.append(label)
        shown_cells = [_one_line(c) for c in row_cells]
        shown_cells[name_col] += label
        t.add_row(*[Text(c) for c in shown_cells])
    table_text = _render_table_text(t)
    lines = table_text.split("\n")
    rule = next((i for i, ln in enumerate(lines) if ln.startswith("┡")), None)
    body = lines[rule + 1: rule + 1 + len(cells)] if rule is not None else []
    starts, pos = [], 0
    for ln in lines:
        starts.append(pos)
        pos += len(ln.encode("utf-8")) + 1
    delivered: list[dict] = []
    spans: "list[tuple[int, int] | None]" = []
    for i, (row_cells, row) in enumerate(cells):
        if row is None:
            continue
        delivered.append(row)
        span = None
        name = str(row.get("name") or "")
        if name and len(body) == len(cells):
            line = body[i]
            parts = line.split("│")
            if len(parts) > name_col + 1:
                prefix = "│".join(parts[: name_col + 1]) + "│ "      # border, cells, pad
                after = line[len(prefix):]
                tail = after[len(name) + len(labels[i]):]
                if after.startswith(name + labels[i]) and tail.startswith(" "):
                    span = (starts[rule + 1 + i] + len(prefix.encode("utf-8")),
                            len(name.encode("utf-8")))
        spans.append(span)
    payload_parts = [table_text]
    for i, m in enumerate(ctx_rows, 1):
        ctx = m.get("context")
        if ctx:
            payload_parts += ["", f"#{i} {m['name']} — context", ctx]
    rec.delivered = delivered
    rec.echo("\n".join(payload_parts), spans=spans)


def _render_table_text(t: "Table") -> str:
    """A rich Table as the plain text a terminal would show, at its NATURAL width (never cut
    to the terminal's), without a trailing newline -- the bytes `rmx memory recall`'s table
    mode writes and spans (21.1 r1 #b3)."""
    import io as _io
    rec_console = Console(record=True, file=_io.StringIO(), width=10_000,
                          color_system=None, soft_wrap=False, markup=False, emoji=False,
                          highlight=False)
    rec_console.print(t)
    return rec_console.export_text(styles=False).rstrip("\n")


class _RecallCall:
    """What one `rmx memory recall` call did, for its ONE query.log row and its ONE emission
    of recall events (task 21.1 R3/R4/R11). The command body records the resolved query and
    envelope, the retrieved hits/rows, the delivered rows, the payload it wrote, and a
    degrade; the wrapper writes the row and calls `emit` once after the payload is out."""

    def __init__(self, *, stdin_json: bool, session_start: bool, recent: bool):
        from refmatrix import telemetry as _tel
        self.stdin_json, self.session_start, self.recent = stdin_json, session_start, recent
        self.invocation = _tel.invocation_source()
        self.tlog = None
        self.query = ""
        self.envelope: "dict | None" = None
        self.retrieved: list = []
        self.delivered: list = []
        self.payload: "bytes | None" = None
        self.json_mode = False
        self.spans: "list[tuple[int, int] | None] | None" = None
        self.skipped = False
        self.nothing_asked = False
        self.session: "str | None" = None
        # Task 31.5 S0: a `--pack` call's packer result and byte budget, for the capture.
        self.pack = False
        self.pack_bytes: "int | None" = None
        self.pack_res: "dict | None" = None
        # bug-325: the hook recall's successor substitutions / skips, for the query.log row.
        self.supersede: "dict | None" = None
        # Task U1 D3: the hold-out plan of a hook prompt_recall call, the delivered rows' ranks
        # in the base pack (a withheld hit does not move its neighbours' ranks) and the hits
        # withheld.
        self.uo_plan = None
        self.delivered_ranks: "list[int] | None" = None
        self.held: list = []
        self._session_resolved = False
        # L280 (2): `{"terms": [...]}` sent with the dense recall; the serving leg adds `ids` or
        # `error`. None when the call is not an observed prompt recall.
        self.cue_req: "dict | None" = None

    def event_session(self) -> "str | None":
        """The call's session for its row and its events, resolved ONCE (one resolver miss per
        call, not two): the hold-out needs it before the payload is written."""
        from refmatrix import telemetry as _tel
        if not self._session_resolved:
            self.session = _tel.resolve_event_session(_root(), self.envelope)
            self._session_resolved = True
        return self.session

    def holdout_plan(self):
        """Task U1: the plan of this call when it is the hook's prompt recall, else None."""
        from refmatrix import telemetry as _tel, use_observations as _uo
        channel = _tel.recall_channel(session_start=self.session_start,
                                      stdin_json=self.stdin_json, recent=self.recent,
                                      invocation=self.invocation)
        if self.json_mode:
            return None
        if self.uo_plan is None:
            self.uo_plan = _uo.plan(_root(), channel=channel, invocation=self.invocation,
                                    session=self.event_session())
        return self.uo_plan

    def set_query(self, q: str, envelope: "dict | None") -> None:
        self.query, self.envelope = q or "", envelope

    def degraded(self, e: BaseException) -> None:
        """The hook's degrade path (exit 0, `[]`): the row's outcome is classified by the
        exception TYPE under the budget (R4), and the call writes no recall events."""
        from refmatrix import telemetry as _tel
        self.skipped = True
        if self.tlog is not None:
            self.tlog.outcome, self.tlog.error = _tel.classify_outcome(type(e), e,
                                                                       budgeted=True)

    def echo(self, text: str, *, json_mode: bool = False,
             spans: "list[tuple[int, int] | dict | None] | None" = None,
             nl: bool = True) -> None:
        """Write the payload and keep its exact bytes (R10's one unit). A JSON payload is
        spanned by its `"name"` members (`context.name_spans`); a text payload (the table,
        GMD) brings `spans`, one per delivered row, recorded by its renderer (21.1 r2 #m1:
        text is never searched). `nl=False` writes `text` byte for byte (a `--pack`, task 25.1
        AC-7 / R8: its budget counted every byte, so the wire carries no extra one)."""
        click.echo(text, nl=nl)
        self.payload = (text + ("\n" if nl else "")).encode("utf-8")
        self.json_mode = json_mode
        self.spans = spans

    def close_row(self) -> None:
        from refmatrix import telemetry as _tel
        if self.tlog is None:
            return
        self.tlog.body = self.query[:200]
        self.tlog.extra.update(session_start=self.session_start, stdin_json=self.stdin_json,
                               recent=self.recent)
        if self.supersede:
            # bsd-325 r1 S2: counted on the row, as scan-prompt's are (a skip is never silent).
            self.tlog.extra.update({f"supersede_{k}": int(v) for k, v in self.supersede.items()})
        # Resolved ONCE for the row and the events (one resolver miss per call, not two).
        self.tlog.session = self.event_session()
        if self.uo_plan is not None and self.uo_plan.skip:
            self.tlog.extra["holdout_skipped"] = self.uo_plan.skip    # T5: counted on the row
        if self.held:
            self.tlog.extra["held_out"] = len(self.held)
        cue_err = self.cue_error()
        if cue_err:
            # L280 (2): a cue that could not be resolved is counted on the row and said once.
            self.tlog.extra["cue_error"] = cue_err
            click.echo(f"rmx: prompt_recall: cue not recorded ({cue_err})", err=True)

    def cue_error(self) -> "str | None":
        """Why an observed prompt recall that served rows has no cue ids, else None."""
        req = self.cue_req
        if req is None or not req.get("terms") or not (self.delivered or self.held):
            return None
        if req.get("error"):
            return str(req["error"])
        if "ids" not in req:
            return "no recall leg returned cue ids"
        return None

    def emit(self) -> None:
        """The call's recall events (21.1 R11), then its injection-capture record (task 31.5
        S0) when it is a `--pack` hook payload on a capture channel. The capture is written on
        every exit that reaches here, an empty or degraded one included (a prompt the
        pipeline had nothing for is part of the denominator, R0.2)."""
        from refmatrix import telemetry as _tel
        channel = _tel.recall_channel(session_start=self.session_start,
                                      stdin_json=self.stdin_json, recent=self.recent,
                                      invocation=self.invocation)
        stm_error = None
        if not (self.skipped or self.nothing_asked or not (self.retrieved or self.delivered)):
            stm_error = self._emit_events(channel)
        if (self.pack and not self.json_mode and self.tlog is not None
                and channel in _tel.CAPTURE_CHANNELS):
            root = _root()
            mode = _tel.capture_state(root).mode
            if mode is not None:
                _tel.write_capture(root, channel=channel, invocation=self.invocation,
                                   session=self.session, query_id=self.tlog.query_id,
                                   prompt=self.query, budget_bytes=self.pack_bytes,
                                   max_tokens=None, payload=self.payload, mode=mode,
                                   blocks=self._capture_blocks, stm_error=stm_error,
                                   t0=time.perf_counter())

    def _capture_blocks(self) -> "list[dict]":
        """The pack as capture blocks (task 31.5 R0.2): the header line and the `+M more`
        trailer as `marker`s, and ONE `recall_hit` per hit the packer was given, in rank
        order: `delivered` (hook line and body), `delivered_hook_only`, or `dropped_bytes`
        (behind the trailer). From the packer's own result (`named`, `spans`, `line_bytes`),
        never a search of the text. No body text is stored."""
        from refmatrix import telemetry as _tel
        res = self.pack_res
        if res is None:
            return []
        text = str(res.get("text") or "")
        lines = text.splitlines(keepends=True)
        rows = list(res.get("memories") or [])
        named = list(res.get("named") or [])
        spans = list(res.get("spans") or [])
        line_bytes = list(res.get("line_bytes") or [])
        out: "list[dict]" = []
        if lines:
            out.append(_tel.capture_block("marker", "delivered", text=lines[0]))
        for i, r in enumerate(rows):
            if i < len(named):
                sp = spans[i] if i < len(spans) else {}
                state = ("delivered" if sp.get("body_bytes") is not None
                         else "delivered_hook_only")
                hook_bytes = sp.get("bytes")
            else:
                state = "dropped_bytes"
                hook_bytes = line_bytes[i] if i < len(line_bytes) else None
            out.append(_tel.capture_hit(state=state, name=str(r.get("name")), rank=i + 1,
                                        mtype=r.get("mtype"), scope=r.get("scope") or "project",
                                        hook_bytes=hook_bytes, content=r.get("content")))
        if res.get("more") and len(lines) > 1:
            out.append(_tel.capture_block("marker", "delivered", text=lines[-1]))
        return out

    def _emit_events(self, channel: str) -> "str | None":
        """The ONE emission of the call's recall events; returns the `stm_error` (bug-268) of
        its phase read, else None."""
        from refmatrix import stm as stm_mod, telemetry as _tel
        root = _root()
        phase = None
        stm_error = None
        # bug-268 (2026-11-15): a focus graph of the wrong shape raised here, after the pack
        # was printed, and the hook exited 1 with no events; it is counted, never raised.
        if channel == "prompt_recall":
            phase, stm_error = stm_mod.phase_fields_checked(
                root, self.session, self.query, t0=_PROC_WALL_T0, prompt_time=True)
        elif channel in ("session_start", "precompact"):
            phase, stm_error = stm_mod.phase_fields_checked(
                root, self.session, None, t0=_PROC_WALL_T0, prompt_time=False)
        retrieved = [_tel.recall_item(r, rank=i) for i, r in enumerate(self.retrieved, 1)]
        ranks = (self.delivered_ranks if self.delivered_ranks is not None
                 and len(self.delivered_ranks) == len(self.delivered)
                 else list(range(1, len(self.delivered) + 1)))
        delivered = [_tel.recall_item(r, rank=rk) for r, rk in zip(self.delivered, ranks)]
        held = [_tel.recall_item(r, rank=0) for r in self.held]
        obs = None
        if self.uo_plan is not None:
            obs = self._observe(root, channel, retrieved, delivered, held, phase)
            from refmatrix import use_observations as _uo
            held = _uo.held_rows(held, list(range(len(held))), retrieved)
        if self.payload is not None and self.json_mode:
            from refmatrix.context import name_spans
            delivered = name_spans(self.payload, delivered)
        else:
            # A text payload's spans are its renderer's; a text payload without them (or a
            # count that disagrees) spans nothing, and `call_events` counts every row as
            # `delivered_unspanned` -- never a guess.
            spans = self.spans if self.spans is not None and \
                len(self.spans) == len(delivered) else [None] * len(delivered)
            for it, sp in zip(delivered, spans):
                if isinstance(sp, dict):
                    # A `--pack` span (task 25.1 R9): the hook line's bytes and, when the
                    # pack carried it whole, the body's -- the packer's layout, never a search.
                    it["offset_bytes"], it["bytes"] = sp["offset_bytes"], sp["bytes"]
                    it["body_offset_bytes"] = sp.get("body_offset_bytes")
                    it["body_bytes"] = sp.get("body_bytes")
                    continue
                it["offset_bytes"], it["bytes"] = sp if sp else (None, None)
                it["body_offset_bytes"] = it["body_bytes"] = None
        _tel.emit_call(root, channel=channel, invocation=self.invocation,
                       session=self.session, query_id=self.tlog.query_id,
                       retrieved=retrieved, delivered=delivered, payload=self.payload,
                       block_id=_tel.RECALL_BLOCK_IDS[channel], phase=phase,
                       held=held, obs=obs)
        return stm_error

    def _observe(self, root: Path, channel: str, retrieved: list, delivered: list, held: list,
                 phase: "dict | None") -> dict:
        """Task U1 D2/D2b for the hook prompt recall: each delivered and withheld hit's `cue`
        (the prompt's gate-term concepts, one read on the lock-free snapshot) and `path`, and
        the call's `mode` over the ring as it stood before the prompt. A snapshot that cannot
        be read leaves `cue` empty and is said, never guessed."""
        from refmatrix import use_observations as _uo
        gate = _uo.gate_terms(self.query)
        for it, row in list(zip(delivered, self.delivered)) + list(zip(held, self.held)):
            it["metadata"] = row.get("metadata")
            it["source_path"] = row.get("source_path") or row.get("path")
        items = delivered + held
        # L280 (2): the ids came back with the recall itself (`cue_req`); a failure was counted
        # on the row (`close_row`). A memory's path is its own source file (`metadata`).
        req = self.cue_req or {}
        term_ids = list(req.get("ids") or [])
        by_term = req.get("by_term") or {}
        _uo.set_paths(items, {}, root.parent)
        _uo.annotate(items, term_ids=term_ids, name_ids={},
                     names=_uo.name_map((t, (ids or [None])[0]) for t, ids in by_term.items()),
                     terms=gate)
        mode, mode_n = _uo.mode_counts(root, self.session, (phase or {}).get("stm_events_n"))
        return self.uo_plan.obs(cue_n=len(gate), mode=mode, mode_n=mode_n)


@memory_grp.command("link")
@click.argument("src")
@click.argument("linkage")
@click.argument("concept")
@click.option("--weight", "-w", type=float, default=None,
              help="Signed weight. Positive for reinforces, negative "
                   "for contradicts; default None lets the linkage "
                   "convention pick the sign.")
def memory_link(src, linkage, concept, weight):
    """Link a memory to a concept. Auto-creates the concept if new.
    Valid linkages: reinforces, contradicts, recalls, informs, plus
    any DEFAULT_LINKAGES (mentions, defines, ...)."""
    _memory_intent("memory_link")
    key = {"id": int(src)} if src.isdigit() else {"name": src}

    def local() -> dict:
        s = _store()
        m = s.get_memory(int(src) if src.isdigit() else src)
        if m is None:
            raise click.ClickException(f"no memory matching {src!r}")
        cid = s.add_concept(concept)
        s.link(linkage, cid, m["id"], weight=weight)
        return {"src_id": m["id"], "concept_id": cid}
    result = _memory_write("link", local, **key, linkage=linkage, concept=concept,
                           weight=weight)
    console.print(
        f"[green]linked[/] memory:{src} --{linkage}--> concept:{concept} "
        f"(memory_id={result['src_id']}, concept_id={result['concept_id']})"
    )


@memory_grp.command("score")
@click.argument("concept")
@click.option("--explain", is_flag=True,
              help="List the contributing memory rows (decayed weights, "
                   "ages) ordered by |contribution|.")
@click.option("--halflife-days", type=float, default=None,
              help="Override RMX_REINFORCE_HALFLIFE_DAYS for this call.")
@click.option("--cap", type=float, default=None,
              help="Override RMX_REINFORCE_CAP for this call.")
def memory_score(concept, explain, halflife_days, cap):
    """Phase B5: signed reinforcement score for a concept.

    Computes Σ +|w(m)|·decay over `reinforces` plus Σ -|w(m)|·decay
    over `contradicts`, clamped to ±CAP. Positive = the memory layer
    has reinforced this concept; negative = contradicted; ~0 = no
    signal yet.

    With --explain, also prints the per-memory breakdown so you can
    see which observations are driving the number."""
    _memory_intent("memory_score")
    from refmatrix import reinforcement as rein

    def local() -> dict:
        # The `memory_score` op's result shape, computed in-process.
        s = _store()
        cids = s.resolve_concept_ids(concept, strict=False)
        if not cids:
            return {"concept": concept, "concept_ids": [], "signal": 0.0, "components": []}
        scores = s.reinforcement_scores(cids, halflife_days=halflife_days, cap=cap)
        components: list[dict] = []
        if explain:
            for cid in cids:
                components.extend({"concept_id": cid, **row} for row in
                                  s.reinforcement_components(cid, halflife_days=halflife_days))
        return {"concept": concept, "concept_ids": cids, "scores": scores,
                "signal": sum(scores.values()), "components": components}
    result = _memory_write("score", local, concept=concept, halflife_days=halflife_days,
                           cap=cap, explain=explain)
    cids = result["concept_ids"]
    if not cids:
        raise click.ClickException(f"no concept matching {concept!r}")
    total = result["signal"]
    components_by_cid: dict[int, list[dict]] = {}
    for row in result.get("components") or []:
        components_by_cid.setdefault(row["concept_id"], []).append(row)
    halflife = halflife_days if halflife_days is not None else rein.get_halflife_days()
    cap_used = cap if cap is not None else rein.get_cap()
    console.print(
        f"[bold]{concept}[/]  signal={total:+.4f}  "
        f"(concepts={len(cids)}, halflife={halflife:g}d, cap=±{cap_used:g})"
    )
    if explain:
        s = _store()
        for cid in cids:
            rows = components_by_cid.get(cid, [])
            if not rows:
                continue
            ent = s.get_entity_by_id(cid)
            console.print(f"  [cyan]concept_id={cid}[/]  {ent.name if ent else '?'}")
            t = Table("entity", "linkage", "weight", "age_d",
                      "decay", "contrib")
            for r in rows:
                t.add_row(
                    f"{r['entity_kind']}:{r['entity_name']}",
                    r["linkage"],
                    f"{r['weight']:.3f}" if r["weight"] is not None else "-",
                    f"{r['age_days']:.1f}",
                    f"{r['decay']:.3f}",
                    f"{r['contribution']:+.4f}",
                )
            console.print(t)


def _parse_memory_md_frontmatter(text: str) -> tuple[dict, str]:
    """Parse the auto-memory / GMD frontmatter shape used by curated
    `.md` memory files. Returns (frontmatter_dict, body_text).

    Handles the shapes the auto-memory writer and gmd-curator emit:
      - `key: value`
      - `key: "quoted value"`
      - `key: [a, b, c]`
      - block mapping `metadata:` followed by indented `  type: foo`
      - block list `tags:` followed by `- one` lines

    Tolerant of pre-GMD files that lack `gmd:` — the caller (sync-disk)
    treats any file with frontmatter + a usable name/id as a memory.
    Returns ({}, raw_text) if no frontmatter delimiter is present.
    """
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, text
    fm: dict = {}
    i = 1
    cur_list_key: str | None = None
    cur_map_key: str | None = None
    while i < len(lines) and lines[i].strip() != "---":
        raw = lines[i]
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            i += 1
            continue
        if raw.startswith("  ") and cur_map_key is not None:
            if ":" in stripped:
                k, _, v = stripped.partition(":")
                fm[cur_map_key][k.strip()] = v.strip().strip("\"'")
            i += 1
            continue
        if stripped.startswith("- ") and cur_list_key is not None:
            fm[cur_list_key].append(stripped[2:].strip().strip("\"'"))
            i += 1
            continue
        cur_list_key = None
        cur_map_key = None
        if ":" not in stripped:
            i += 1
            continue
        key, _, val = stripped.partition(":")
        key, val = key.strip(), val.strip()
        if val == "":
            # Could be list (`tags:`) or map (`metadata:`); peek next
            # non-blank line.
            j = i + 1
            while j < len(lines) and not lines[j].strip():
                j += 1
            peek = lines[j].strip() if j < len(lines) else ""
            if peek.startswith("- "):
                fm[key] = []
                cur_list_key = key
            else:
                fm[key] = {}
                cur_map_key = key
        elif val.startswith("[") and val.endswith("]"):
            inner = val[1:-1].strip()
            fm[key] = (
                [x.strip().strip("\"'")
                 for x in inner.split(",") if x.strip()]
                if inner else []
            )
        else:
            fm[key] = val.strip("\"'")
        i += 1
    body_start = i + 1 if i < len(lines) else i
    body = "\n".join(lines[body_start:]).lstrip("\n")
    return fm, body


@memory_grp.command("sync-disk")
@click.argument("paths", type=click.Path(exists=True, path_type=Path),
                nargs=-1, required=False)
def memory_sync_disk(paths: tuple[Path, ...]):
    """Alias of `rmx ingest-gmd --as-memory <dir>` — the memory bridge.

    Kept because the p20-0 guardrail compiler shipped to every cat-herder
    project calls it on SessionStart (bsd-plan5-r2 #b-2-r2); removal trigger
    in workflow/deferral_registry.md. No PATHS = this project's memory dir.
    """
    _memory_intent("memory_sync_disk")
    click.echo("# rmx: `memory sync-disk` = `rmx ingest-gmd --as-memory <dir>`", err=True)
    if not paths:
        default_dir = _default_memory_dir(_root().parent)
        if not default_dir.is_dir():
            raise click.ClickException(
                f"no PATHS given and default memory dir does not exist: {default_dir}")
        paths = (default_dir,)
    failed = 0
    for p in paths:
        target = p.resolve()
        if target.is_file():
            target = target.parent
        out = _sync_memory_dir(target)
        console.print(f"[bold]{target}[/]")
        if out.get("error"):
            failed += 1
            console.print(f"[red]memory bridge FAILED:[/] {out['error']}")
        elif out.get("deferred"):
            # Deferred behind another running ingest job (bug-212 r6, L98): said on stderr,
            # never an empty report; not a failure.
            click.echo(f"warning: memory bridge deferred: {out['deferred']['reason']}",
                       err=True)
        else:
            click.echo(out.get("report") or "")
    if failed:
        raise click.ClickException(f"{failed} path(s) failed")


@memory_grp.command("forget")
@click.argument("name_or_id")
@click.confirmation_option(prompt="Delete this memory and all its linkages?")
def memory_forget(name_or_id):
    """Drop a memory: its entity row, sidecar, and every entity_link."""
    _memory_intent("memory_forget")
    key = {"id": int(name_or_id)} if name_or_id.isdigit() else {"name": name_or_id}

    def local() -> dict:
        s = _store()
        failed0 = getattr(s, "vector_delete_failures", 0)
        blocks0 = getattr(s, "memory_blocks_purged", 0)
        ok = s.forget_memory(int(name_or_id) if name_or_id.isdigit() else name_or_id)
        return {"forgotten": ok,
                "vector_delete_failed": getattr(s, "vector_delete_failures", 0) - failed0,
                "blocks_purged": getattr(s, "memory_blocks_purged", 0) - blocks0}
    res = _memory_write("forget", local, **key)
    ok = res.get("forgotten")
    _say_vector_delete_failures(res, "memory forget")
    if ok:
        console.print(f"[green]forgot[/] {name_or_id}{_blocks_said(res)}")
    else:
        console.print(f"[yellow]no memory matching[/] {name_or_id}")


@memory_grp.command("dedup")
@click.option("--dry-run", is_flag=True,
              help="Report the dup count without folding.")
@click.option("--orphan-blocks", is_flag=True,
              help="Instead of the fold, purge GMD block nodes whose memory or doc is "
                   "gone (bug-302). Run with --dry-run first: it lists them.")
def memory_dedup(dry_run, orphan_blocks):
    """Fold concept↔memory duplicate nodes into the memory (pre-0.7.6 debt).

    The GMD `__root__` node used to mint a concept twinning each doc-level
    memory, splitting a subject's edges across two nodes. New ingests no
    longer create them (the ingest_gmd fix); this migrates any lingering
    concept's edges onto the same-named memory and drops the concept.

    `--orphan-blocks` runs a different repair and no fold: it purges every
    `<doc>#<anchor>` block node whose memory or doc is gone, which forgets left
    behind before bug-302 (2026-11-24). Operates on the active partition.
    Routes through the daemon when one is up.
    """
    _memory_intent("memory_dedup")
    if orphan_blocks:
        res = _memory_write(
            "dedup", lambda: _store(write=True).purge_orphan_gmd_blocks(dry_run=dry_run),
            dry_run=dry_run, orphan_blocks=True)
        _say_vector_delete_failures(res, "memory dedup --orphan-blocks")
        names = res.get("orphan_block_names") or []
        verb = "would purge" if res.get("dry_run") else "purged"
        console.print(f"[green]{verb}[/] {res.get('orphan_blocks', len(names))} "
                      f"orphan GMD block node(s)")
        for name in names[:50]:
            console.print(f"  {name}")
        if len(names) > 50:
            console.print(f"  … +{len(names) - 50} more")
        bad = res.get("orphan_blocks_unreadable") or []
        if bad:
            click.echo(f"rmx memory dedup: {len(bad)} block node(s) with unreadable meta "
                       f"kept, not judged: {', '.join(bad[:5])}"
                       f"{' …' if len(bad) > 5 else ''}", err=True)
        return
    res = _memory_write("dedup", lambda: _store(write=True).fold_concept_dups(dry_run=dry_run),
                        dry_run=dry_run)
    _say_vector_delete_failures(res, "memory dedup")
    verb = "would fold" if res.get("dry_run") else "folded"
    console.print(
        f"[green]{verb}[/] {res.get('folded', 0)} concept↔memory dup(s), "
        f"{res.get('edges_migrated', 0)} edge(s) migrated"
    )


@memory_grp.command("compile")
@click.option("--scope", type=click.Choice(["memory", "pattern"]), default="memory",
              show_default=True,
              help="Corpus and subject namespace. memory = every memory except "
                   "impressions and `tag: pattern` docs; pattern = impressions "
                   "only, written as subject_pattern_*. A run prunes and marks "
                   "only its own scope's subjects.")
@click.option("--k", type=int, default=8, show_default=True,
              help="Dense neighbours considered per memory.")
@click.option("--threshold", type=float, default=None,
              help="Absolute cosine floor. Default is adaptive — see "
                   "--threshold-pct — because an absolute cosine means "
                   "nothing across corpora of different breadth.")
@click.option("--threshold-pct", type=float, default=95.0, show_default=True,
              help="Percentile of this corpus's own pair-similarity "
                   "distribution to use as the floor.")
@click.option("--mutual/--no-mutual", default=True, show_default=True,
              help="Require reciprocal kNN membership. Without it a single "
                   "generic memory welds unrelated groups into one blob.")
@click.option("--beta", type=float, default=1.0, show_default=True,
              help="How hard shared concepts strengthen a dense edge.")
@click.option("--gamma", type=float, default=0.5, show_default=True,
              help="Weight multiplier for concept-only bridge edges.")
@click.option("--bridge-min", type=float, default=0.35, show_default=True,
              help="Concept similarity a NON-dense pair must clear to bridge.")
@click.option("--hub-df-frac", type=float, default=0.10, show_default=True,
              help="Concepts in more than this fraction of the corpus are "
                   "hubs and leave the concept space entirely.")
@click.option("--min-size", type=int, default=2, show_default=True,
              help="Smallest cluster that becomes a subject.")
@click.option("--signal", type=click.Choice(["fused", "dense", "concept"]),
              default="fused", show_default=True,
              help="Edge weighting. Ablation: run all three and compare "
                   "against the hand-declared part-of/amends edges.")
@click.option("--exclude-mtype", "exclude_mtypes", multiple=True,
              help="mtype glob to keep out of clustering (repeatable). "
                   "Defaults to session*/digest*/subject.")
@click.option("--max-subjects", type=int, default=None,
              help="Keep only the N largest clusters (drops are reported).")
@click.option("--apply", "do_apply", is_flag=True,
              help="Write subject nodes + part-of edges, mark emptied subjects "
                   "stale, and emit the index. Without it this is a preview.")
@click.option("--no-prune", is_flag=True,
              help="Keep previously-compiled part-of edges instead of "
                   "re-filing. Accretes; use only to inspect drift.")
@click.option("--out", type=click.Path(path_type=Path), default=None,
              help="Where to write the GMD index ('-' for stdout). Default "
                   "is <root>/compiled/subjects.md — deliberately NOT the "
                   "memory dir, which would re-ingest it as a memory.")
@click.option("--json", "as_json", is_flag=True, help="Emit the raw plan.")
def memory_compile(scope, k, threshold, threshold_pct, mutual, beta, gamma,
                   bridge_min, hub_df_frac, min_size, signal, exclude_mtypes,
                   max_subjects, do_apply, no_prune, out, as_json):
    """Group memories into subjects and link crosscutting concepts.

    Clusters the partition's memories on a FUSED signal — dense cosine over
    the memory vectors sets the topology, idf-weighted concept overlap
    strengthens confirmed pairs and adds sparse bridges dense missed — then
    names each cluster by its highest-lift shared concept.

    Preview by default; `--apply` writes subject nodes + `part-of` edges
    (daemon-routed), marks compiled subjects left empty as stale (never
    deleted), and emits the GMD index.
    """
    # Task 26.6 R-D (2026-11-09): a thin adapter over the `rmx_memory_compile`
    # verb, which the daemon op `memory_compile` serves (plan + apply in one
    # op). Daemon down: the SAME `consolidate.run_compile` in-process, through
    # the `_store(write=True)` control point, as this command always offered.
    from refmatrix import consolidate
    from refmatrix import verbs as _verbs

    _memory_intent("memory_compile")
    root = _root()
    kw = dict(k=k, threshold=threshold, threshold_pct=threshold_pct,
              mutual=mutual, beta=beta, gamma=gamma, bridge_min=bridge_min,
              hub_df_frac=hub_df_frac, min_size=min_size, signal=signal,
              max_subjects=max_subjects,
              exclude_mtypes=list(exclude_mtypes) or None)
    try:
        res = _verbs.memory_compile(root, scope=scope, apply=do_apply,
                                    prune=not no_prune, invoked_by="cli",
                                    partition=_resolve_partition(), **kw)
    except _verbs.VerbAbsentError as e:
        click.echo(f"# rmx: {e}; compiling in-process", err=True)
        store = _store(write=True) if do_apply else _read_store()
        res = consolidate.run_compile(store, scope=scope, dry_run=not do_apply,
                                      prune=not no_prune, **kw)
        res["invoked_by"] = "cli"
    except _verbs.VerbError as e:
        raise click.ClickException(str(e))
    if res.get("already_running"):
        raise click.ClickException(
            f"a memory compile is already running on this store (run "
            f"{res.get('run_id')}, started {res.get('started_at')}); nothing started")
    plan = res["plan"]
    if as_json:
        console.print_json(json.dumps(plan))
        if not do_apply:
            return

    st, clusters = plan["stats"], plan["clusters"]
    if not as_json:
        if st.get("unembedded"):
            # Loud, not swallowed: an unembedded memory is INVISIBLE to
            # clustering, so a quiet run would under-report coverage.
            console.print(
                f"[yellow]{st['unembedded']} memory(ies) have no vector[/] — "
                f"excluded from clustering; run `rmx embed` first."
            )
        console.print(
            f"[dim]scope {res.get('scope', scope)} · "
            f"{st['candidates']} candidates · {st['embedded']} embedded · "
            f"{st.get('concept_space', 0)} informative concepts · "
            f"{st.get('edges', 0)} edges "
            f"({st.get('confirmed', 0)} concept-confirmed, "
            f"{st.get('bridges', 0)} bridges)[/]"
        )
        if not clusters:
            console.print("[yellow]no clusters[/] — loosen --threshold or "
                          "lower --min-size")
        else:
            t = Table("subject", "size", "evidence (concept, lift)")
            for c in clusters:
                t.add_row(
                    rich_escape(c["label"]), str(c["size"]),
                    rich_escape(", ".join(f'{e["concept"]}×{e["lift"]}'
                                          for e in c["evidence"][:3])) or "—",
                )
            console.print(t)
        if plan["crosscutting"]:
            console.print(
                "\n[bold]crosscutting[/] (bridge score = df × idf ÷ spread):")
            for x in plan["crosscutting"]:
                console.print(f"  {rich_escape(x['concept'])} — {x['spread']} subjects, "
                              f"{x.get('df', 0)} memories "
                              f"(score {x['score']})")
        if plan["unclustered"]:
            console.print(
                f"\n[dim]{len(plan['unclustered'])} memory(ies) unclustered[/]")
        if st.get("dropped_clusters"):
            console.print(
                f"[yellow]--max-subjects dropped {st['dropped_clusters']} "
                f"cluster(s) / {st['dropped_members']} member(s)[/]")

    if not do_apply:
        if not as_json:
            console.print("\n[dim]preview only — re-run with --apply to "
                          "write subjects + part-of edges[/]")
        return

    # R7 (19.4): every count, including what was marked and un-marked stale.
    console.print(
        f"[green]applied[/] {len(res.get('subjects') or [])} subject(s), "
        f"{res.get('linked', 0)} part-of edge(s) linked, "
        f"{res.get('unlinked', 0)} stale edge(s) unlinked; "
        f"{res.get('stale_new', 0)} marked stale, "
        f"{res.get('stale_unmarked', 0)} un-marked, "
        f"{res.get('stale_total', 0)} stale in scope {res.get('scope', scope)}"
    )
    if res.get("stamp_error"):
        console.print(f"[yellow]derive stamp `{rich_escape(str(res.get('stamp_pass')))}` "
                      f"NOT recorded:[/] {rich_escape(str(res['stamp_error']))}")

    # The verb renders the index (26.6 r1 remedy #rm-subjects-gmd, ch-bsd r1
    # #m-5): this command only WRITES it, so an MCP caller holds the same text
    # and the adapter owns no side effect of its own. An applied result without
    # it is a run this code cannot vouch for — said, never re-rendered here.
    gmd = res.get("subjects_gmd")
    if not isinstance(gmd, str):
        raise click.ClickException(
            "the compile applied but its result carries no `subjects_gmd`; the "
            "serving daemon predates it — `rmx daemon restart --relaunch`, then "
            "re-run to write the index")
    if str(out) == "-":
        # Same defect as the brief --gmd path: rich would eat every `[[link]]`
        # (ch-bsd r3 #b-1-r3, sibling).
        click.echo(gmd)
        return
    dest = Path(out) if out else consolidate.default_out_path(root)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(gmd)
    console.print(f"[green]index[/] {dest}")


@memory_grp.command("brief")
@click.option("--class", "classes", multiple=True,
              type=click.Choice(["corroborated", "singleton", "contradicted",
                                 "orphan-concept"]),
              help="Restrict to one or more brief classes (repeatable). "
                   "Default: all of them.")
@click.option("--min-members", type=int, default=brief_mod.MIN_MEMBERS,
              show_default=True,
              help="corroborated: members a subject needs.")
@click.option("--min-dates", type=int, default=brief_mod.MIN_DATES,
              show_default=True,
              help="corroborated: DISTINCT DAYS those members span. Size "
                   "alone is not corroboration — four memories written in one "
                   "sitting are one observation recorded four times.")
@click.option("--min-mentions", type=int, default=brief_mod.MIN_MENTIONS,
              show_default=True,
              help="orphan-concept: how much talk counts as talked-about.")
@click.option("--compile/--no-compile", "do_compile", default=False,
              show_default=True,
              help="Have the daemon build a `memory compile` plan first so the "
                   "plan-derived classes (corroborated, singleton) can run. Costs "
                   "the clustering pass; without it those two classes are SKIPPED "
                   "and say so.")
@click.option("--scope", "compile_scope",
              type=click.Choice(_consolidate_mod.SCOPES),
              default=_consolidate_mod.DEFAULT_SCOPE, show_default=True,
              help="Compile scope whose corpus all four detectors read (and "
                   "that --compile plans): memory = every memory except "
                   "impressions and `tag: pattern` docs; pattern = impressions "
                   "only. Not recall's project|global|both (bug-198).")
@click.option("--save", is_flag=True,
              help="Persist each brief as a memory row in the brief/<class> "
                   "namespace (daemon-routed). Without it this is a read.")
@click.option("--gmd", "as_gmd", is_flag=True,
              help="Emit the GMD index instead of a table.")
@click.option("--json", "as_json", is_flag=True, help="Emit the raw result.")
@click.option("--limit", type=int, default=0,
              help="Show at most N briefs (0 = all).")
def memory_brief(classes, min_members, min_dates, min_mentions, do_compile,
                 compile_scope, save, as_gmd, as_json, limit):
    """What the corpus knows solidly, and where it is thin.

    `memory compile` says what the store HAS. This says what it LACKS. Four
    deterministic detectors over signal that already exists:

    \b
      corroborated    a subject several memories reached on several days
      singleton       a memory that joined no subject
      contradicted    a `contradicts` pair neither side superseded
      orphan-concept  talked about constantly, defined nowhere

    Every brief names the entity ids it was derived from; there is no model in
    this path and nothing here is generated prose.
    """
    from refmatrix import verbs as _verbs

    _memory_intent("memory_brief")
    kw = dict(min_members=min_members, min_dates=min_dates,
              min_mentions=min_mentions)
    if classes:
        kw["classes"] = list(classes)
    # ONE corpus for all four detectors (26.6 r1 remedy #rm-one-corpus, ch-bsd
    # r1 #s-3): the plan and the briefs name the same compile scope, so
    # `corroborated`/`singleton` (from the plan) and `contradicted`/
    # `orphan-concept` (from the op) read the same rows. The scope is the
    # verb's `compile_scope`, never recall's `scope` (bug-198, 2026-11-10:
    # before it, this was pinned to DEFAULT_SCOPE and the CLI could not brief
    # the pattern corpus that MCP could).
    kw["compile_scope"] = compile_scope
    if do_compile:
        # A pass-through (T0.5 R5.3, ch-bsd plan-8 r5 #s-4, 2026-11-19): the verb's
        # `memory_brief` op builds the plan on the snapshot the briefs read. This
        # used to plan here, on the replica in the CLI process, which made the CLI
        # the only surface that could reach corroborated / singleton.
        kw["compile"] = True
    if save:
        kw["save"] = True

    res = _verbs.memory(_root(), "brief", **kw)
    briefs = res.get("briefs") or []
    stats = res.get("stats") or {}

    if as_json:
        console.print_json(json.dumps(res))
        return
    if as_gmd:
        # briefs arrive as dicts off the daemon wire; render_gmd rehydrates.
        # The op ships the id->name map with them — without it every evidence
        # id renders `(unresolved)` (ch-bsd r2 #b-2-r2d).
        names = {int(k): v for k, v in (res.get("names") or {}).items()}
        # click.echo, NOT console.print: rich parses `[[note-1]]` as markup and
        # emits `[]`, deleting EVERY wikilink and every `rel:` target in the
        # document (ch-bsd r3 #b-1-r3). `tools/gmd/lint.py` then reports 0
        # errors on the wreckage, because `[[]]` is not a wikilink at all — so
        # the commit gate passes on a doc whose entire edge set is gone. This
        # is what `scan_prompt_cmd` already does for the same reason.
        # `stats=stats`, not just its partition: the headline count comes from
        # `stats["memories"]`, and passing only `partition` left the honest
        # fallback ("an unrecorded number of memories") firing on 100% of real
        # invocations while `--json` and the table printed the number from the
        # SAME dict (ch-bsd r4 #b-1-r4). Same call, one argument over, as the
        # `names` defect r3 caught.
        click.echo(brief_mod.render_gmd(
            briefs, names=names, partition=stats.get("partition"),
            stats=stats))
        return

    skipped = stats.get("classes_not_run") or {}
    for cls, why in skipped.items():
        # Loud, not swallowed: a class that did not run is not a class that
        # found nothing.
        console.print(f"[yellow]{cls}[/] not run — {why}")
    if stats.get("skipped"):
        # Say WHY. "unresolvable ids" was the wrong explanation three rounds
        # running, and a breakdown is what makes a future over-filter visible
        # (ch-bsd r3).
        why = stats.get("skipped_by") or {}
        detail = ", ".join(f"{k}={v}" for k, v in sorted(why.items())) or "?"
        console.print(f"[yellow]{stats['skipped']} row(s) skipped[/] "
                      f"({detail}) — counted, not dropped")
    if not briefs:
        console.print("[dim]no briefs[/]")
        return

    rows = briefs[:limit] if limit else briefs
    t = Table("class", "label", "finding", "evidence")
    for b in rows:
        ev = b["evidence"]
        t.add_row(b["class"], b["label"], b["finding"],
                  f"{len(ev)} row(s): " + ",".join(str(e) for e in ev[:4])
                  + ("…" if len(ev) > 4 else ""))
    console.print(t)
    by = stats.get("by_class") or {}
    console.print(f"[dim]{len(briefs)} brief(s) over {stats.get('memories', 0)} "
                  f"memories · {by}[/]")
    if res.get("saved"):
        # The write lands on the writer slot; the replica catches up on the next
        # snapshot tick, so an immediately following `memory list` will not show
        # them yet (ch-bsd r1 #m-19). Say so rather than look wrong.
        console.print(
            f"[green]saved[/] {res['saved']} brief(s) as memory rows "
            f"[dim](queued to the replica; visible to `memory list` after the "
            f"next snapshot tick)[/]")


@memory_grp.command("bulk-forget")
@click.option("--id", "ids", type=int, multiple=True,
              help="Entity id to forget (repeatable).")
@click.option("--name", "names", multiple=True,
              help="Memory name to forget within the active partition (repeatable).")
@click.option("--mtype", "mtypes", multiple=True,
              help="Forget every memory whose mtype matches (repeatable).")
@click.option("--dry-run", is_flag=True,
              help="Resolve the id set + per-mtype counts without deleting.")
@click.option("--yes", "-y", is_flag=True,
              help="Skip confirmation prompt (use after a --dry-run).")
def memory_bulk_forget(ids, names, mtypes, dry_run, yes):
    """Bulk-delete memories by id / name / mtype.

    Selection is the union of the supplied filters. The 271-card
    viascope session-card cleanup runs as:

        rmx memory bulk-forget \\
            --mtype session-request --mtype session-milestone --dry-run

    Then, after reviewing the count, repeat without --dry-run and
    confirm.
    """
    _memory_intent("memory_bulk_forget")
    if not ids and not names and not mtypes:
        raise click.ClickException(
            "at least one of --id, --name, --mtype is required"
        )
    sel = {"ids": list(ids) or None, "names": list(names) or None,
           "mtypes": list(mtypes) or None}
    _local: list = []

    def _bulk(dry: bool, **kw) -> dict:
        def local() -> dict:
            if not _local:
                _local.append(_store())
            return _local[0].bulk_forget_memories(**sel, dry_run=dry)
        return _memory_write("bulk_forget", local, **sel, dry_run=dry, **kw)

    # Always run a dry-run first to drive the confirmation prompt; this both
    # gives the user a real count and short-circuits the confirm when the
    # filter matches nothing. Both calls go through the verb (task 3.4 R3).
    result = _bulk(True)
    count = len(result.get("ids", []))
    by_mtype = result.get("by_mtype", {})
    console.print(
        f"[bold]bulk-forget preview:[/] {count} memories selected"
    )
    for mt, n in sorted(by_mtype.items()):
        console.print(f"  {mt}: {n}")

    if count == 0 or dry_run:
        return

    if not yes and not click.confirm(
        f"Delete {count} memories and all their linkages?", default=False,
    ):
        console.print("[yellow]aborted[/]")
        return

    # The real delete keeps its 600 s: the 271-card viascope cleanup is the
    # size this command exists for, and the verb's write default is 120 s.
    result = _bulk(False, timeout=600.0)
    console.print(
        f"[green]forgot[/] {result.get('forgotten', 0)} memories{_blocks_said(result)}"
    )
    _say_vector_delete_failures(result, "memory bulk-forget")


# --- session-index group (Phase B) ----------------------------------------
#
# Sessions live in a dedicated `sessions-<project>` partition so the
# conversational, high-volume index doesn't pollute code/memory recall.
# Reuses the existing `as_memory` ingest path entirely — sessions are
# stored as kind=memory rows in the sessions partition, with mtype="session"
# for cross-partition disambiguation.

SESSIONS_PARTITION_PREFIX = _store_mod.SESSIONS_PARTITION_PREFIX


def _sessions_partition_default() -> str:
    """Resolve `sessions-<project_name>` for the active CLI invocation.
    Parallels `_memory_partition_default()`."""
    return _graphread.sessions_partition(_root())


def _encode_claude_project_dir(cwd: Path) -> str:
    """Replicate Claude Code's project-dir slug encoder. Used to find the
    `~/.claude/projects/<slug>/` directory matching the current cwd.

    Claude Code maps both `/` and `_` to `-` in the directory name, so the
    encoding is lossy in reverse — but for lookups (cwd known) it's exact."""
    return str(cwd).replace("/", "-").replace("_", "-")


# ---- save-state / recall-state: session handoff (core in handoff.py) -------


@main.command("save-state")
@click.option("-m", "--message", default=None,
              help="Headline / notes to weave into the handoff.")
@click.option("--commit", is_flag=True,
              help="Also `git add -A && git commit` the repo (code only).")
@click.option("-s", "--session", default=None,
              help="STM session to compile. Default: active Claude session.")
@click.option("--memory-dir", "memory_dir", type=click.Path(path_type=Path),
              default=None, help="Override the curated-memory dir.")
@click.option("--dry-run", is_flag=True, help="Render to stdout; write nothing.")
@click.option("--no-lint", is_flag=True, help="Skip the GMD lint pass.")
@click.option("--promote/--no-promote", default=True, show_default=True,
              help="Also promote the condensed STM digest to durable memory.")
@click.option("--no-sync", "no_sync", is_flag=True,
              help="Skip the memory bridge (ingest-gmd --as-memory over the "
                   "memory dir) that normally runs after the handoff is "
                   "written.")
@click.option("--transcript", type=click.Path(path_type=str), default=None,
              help="The session's Claude Code transcript (JSONL); its active `/goal` is "
                   "written to the handoff's {#active-goal} block. Default: the transcript "
                   "Claude Code keeps for the session id, when it exists.")
@click.option("--timeout", "timeout", type=float, default=None,
              help="One overall bound, in seconds, on the save: the savestate file is "
                   "written first, then the store commit (promote), subject filing and lint "
                   "get what is left, one attempt each. An overrun leaves the file on disk and "
                   "says the commit was deferred. Default: no overall bound.")
@click.option("--precompact", is_flag=True,
              help="The PreCompact hook form: the session and transcript come from the hook "
                   "envelope on stdin, nothing but the one-line summary instruction reaches "
                   "stdout (progress and errors go to stderr), and it exits 0 even when the "
                   "save fails, so the instruction still reaches the summary.")
def save_state(message, commit, session, memory_dir, dry_run, no_lint, promote,
               no_sync, transcript, timeout, precompact):
    """Compile + persist a session handoff — the resume point for the next instance.

    SAVES, into ONE durable GMD memory (`savestate_<session>`) in the curated-
    memory dir (overwritten each call: `created:` frozen, `updated:` refreshed):

    \b
      • git state — branch, HEAD sha + subject, commits-ahead-of-trunk,
        dirty-tree / uncommitted file list, and this-session's commits
      • Focus — top of the short-term working-memory graph (heaviest symbols
        by recency-weight: files, concepts), with event count
      • Tasks — the session's task stack (active item marked)
      • Recent memories — links to the most-recently-touched memory files
      • the headline / notes passed via `-m`

    Then (unless `--no-promote`) it PROMOTES a condensed STM digest
    (`focus_summary_<session>`, mtype `session/digest`) into the durable memory
    store — topics, milestones, intent arc, touched files — so the working
    memory graduates to LTM and `recall-state` / `memory recall` find it. If a
    subject is active, the digest is filed under it (`part-of`).

    The handoff file lands OUTSIDE the repo. save-state then runs the memory
    bridge itself — `ingest-gmd --as-memory` over the whole curated-memory
    dir — so the handoff AND every memory file written this session are in
    the store before the next instance's SessionStart recall runs (the
    SessionStart hook re-runs the bridge detached, as catch-up only).
    `--no-sync` skips the bridge. `--commit` commits repo CODE only.
    `--dry-run` renders the file to stdout and writes nothing. Mirror of
    `recall-state`.
    """
    import time as _time

    root = _root()
    repo = root.parent
    today = _time.strftime("%Y-%m-%d")
    from refmatrix import verbs as _verbs

    if precompact:
        _precompact_hook(root, save=True, message=message, promote=promote,
                         memory_dir=memory_dir, lint=not no_lint, sync=not no_sync,
                         timeout=timeout)
        return

    # ONE implementation (verbs.save_state): compose + promote + lint + file
    # under the subject + memory bridge. This command renders; --commit is
    # the CLI-only git post-step.
    # A failed promote or memory bridge after the handoff was written is the verb's
    # `SaveStateIncompleteError` (bug-212 r5, L95): render what WAS written, run `--commit`,
    # then print the verb's own message as this command's `Error:` line, exit 1.
    incomplete: "_verbs.SaveStateIncompleteError | None" = None
    try:
        res = _verbs.save_state(root, message=message, promote=promote,
                                dry_run=dry_run, session=session,
                                memory_dir=str(memory_dir) if memory_dir else None,
                                lint=not no_lint, sync=not no_sync, transcript=transcript,
                                timeout=timeout)
    except _verbs.SaveStateIncompleteError as e:
        incomplete, res = e, e.result
    except _verbs.VerbError as e:
        raise click.ClickException(str(e))
    memdir = Path(res.get("memory_dir") or _default_memory_dir(repo))

    if dry_run:
        console.print(f"[dim]# would write {res['target']}[/]")
        click.echo(res["doc"])
        return

    console.print(f"[green]save-state[/] {res['target']}  "
                  f"[dim]({res['events']} events, session {res.get('session')}, "
                  f"{res.get('session_source')})[/]")
    # bug-225 r2 M1: a trunk the handoff could not read or measure is said here,
    # not only inside the written file.
    if res.get("trunk_error"):
        console.print(f"[yellow]trunk:[/] {rich_escape(res['trunk_error'])}")
    # Task 26.3: say every file the save MOVED or REMOVED in the memory dir.
    if res.get("moved_legacy"):
        console.print(f"[dim]  moved legacy top-level {Path(res['moved_legacy']).name} "
                      f"into savestates/[/]")
    if res.get("removed_duplicate"):
        # #rm-newer-copy: name the copy removed AND the copy whose `created:`
        # this save kept (the newer of the pair; `savestates/` on a tie).
        gone = Path(res["removed_duplicate"]).name
        if res.get("kept_copy") == res["removed_duplicate"]:
            console.print(f"[yellow]removed top-level {gone}[/] after writing this save "
                          f"to savestates/ (the top-level copy was the newer one; its "
                          f"created: is kept)")
        else:
            console.print(f"[yellow]removed stale top-level {gone}[/] (kept "
                          f"savestates/{gone}, the newer copy)")
    if res.get("remove_failed"):
        console.print(f"[red]could not remove the top-level save-state copy:[/] "
                      f"{res['remove_failed']} -- the walk keeps naming it as skipped")

    fin = res
    lint_out = fin.get("lint")
    if lint_out:
        tag = ("[green]lint ok[/]" if "0 error" in lint_out.lower()
               else "[yellow]lint[/]")
        console.print(f"{tag} {lint_out.splitlines()[-1]}")

    promoted = res.get("promoted")
    if promoted:
        if promoted.get("error"):
            # Not "promote skipped" on stdout with exit 0 (bug-212 r4, ruling L82,
            # 2026-11-13): a refused or failed promote leaves the STM digest out of durable
            # memory. The error itself is the verb's `SaveStateIncompleteError`, printed
            # on stderr at the end (r5, L95).
            console.print(f"[red]promote FAILED[/] -- the session digest did not reach "
                          f"durable memory; the error follows on stderr")
        elif promoted.get("queued"):
            # task-hook-writes-queue (L212, 2026-11-24; R11.4): the daemon was busy, so the
            # digest -- and its subject filing -- were queued for the next drain. Printed in
            # place of `promoted … (id=…)`: there is no id yet. Plain echo (no markup).
            click.echo(promoted.get("note") or "")
        else:
            console.print(f"[green]promoted[/] {promoted['name']} "
                          f"(id={promoted.get('id')}) → durable memory")
            if fin.get("filed_subject"):
                console.print(
                    f"[dim]  filed under subject {fin['filed_subject']}[/]")
            elif fin.get("filed_subject_error"):
                console.print(
                    f"[yellow]subject filing failed:[/] {fin['filed_subject_error']} "
                    f"— the digest landed but the subject index does not reach it")

    subj = res.get("subject")
    if subj:
        console.print(f"[dim]subject:[/] {subj.get('label')} "
                      f"(slug={subj.get('subject')})")

    sync = fin.get("sync")
    if sync:
        if sync.get("error"):
            # The error is the verb's `SaveStateIncompleteError`, on stderr at the end
            # (bug-212 r5, ch-bsd r4 s-1: this line was the whole report, on stdout, exit 0).
            console.print(f"[red]memory bridge FAILED[/] -- the error follows on stderr; "
                          f"run `rmx ingest-gmd --as-memory {memdir}` by hand once it is fixed")
        elif sync.get("deferred"):
            # Deferred behind another running ingest job (bug-212 r6, L98): a warning on
            # stderr naming the job, exit 0 -- not an `Error:` line, not a failure.
            click.echo(f"warning: memory bridge deferred: {sync['deferred']['reason']}",
                       err=True)
        else:
            # Report may quote unresolved `[[wikilinks]]`; keep them out of
            # Rich markup (which renders `[[foo]]` as `[]`).
            if sync.get("waited"):
                console.print(f"[dim]  waited for ingest job {sync.get('waited_job')}[/]")
            console.print(f"[green]memory bridge[/] {memdir} → store:")
            click.echo(sync["report"])

    # NOT re-printed here (bug-065 follow-up, caught live in this session's own
    # save-state): the bridge appends `render_memory_embed_line` to the report
    # that `click.echo(sync["report"])` just emitted, so printing it again from
    # `fin["embed"]` said "memory embed: 3 row(s)" TWICE. The structured field
    # still rides back on the result for MCP callers; the human line comes
    # from the report, once, from the renderer the bridge itself used.

    commit_error = None
    if commit:
        msg = f"chore(save-state): {today} {message or 'session handoff'}"
        commit_error = _save_state_commit(repo, msg)

    if incomplete is not None or commit_error is not None:
        raise click.ClickException("; ".join(str(x) for x in (incomplete, commit_error)
                                             if x is not None))


def _save_state_commit(repo: Path, msg: str) -> "str | None":
    """`git add -A` then `git commit` for `save-state --commit`; None when the commit was made
    or there was nothing to commit, else the one-line error the caller raises.

    i1e-r1-B3 (L323 (3), 2026-11-27): this ran through `_ss_sh`, which is best-effort (stdout
    only, exit code ignored, 20 s): when the generated commit-msg hook stopped the commit, its
    report went to the discarded stderr and the CLI printed "committed (nothing to commit)" and
    exited 0, with `git add -A`'s staging left behind (CLAUDE.md #no-silent-failures names
    save-state). Each step now reads its exit code and stderr; the hook's report is passed to
    stderr and the stopped checks are named. The commit's bound is the check timeout plus a
    margin (the hook runs its checks side by side, so its worst case is one timeout)."""
    import re
    import subprocess
    from refmatrix import checks as _checks
    try:
        bound = _checks.check_timeout_s() + 60.0
    except _checks.CheckError as e:
        return f"save-state --commit: {e}"
    steps = ((["git", "add", "-A"], 60.0), (["git", "commit", "-m", msg], bound))
    for argv, limit in steps:
        try:
            r = subprocess.run(argv, cwd=str(repo), capture_output=True, text=True,
                               timeout=limit)
        except subprocess.TimeoutExpired:
            return (f"save-state --commit: `{' '.join(argv[:2])}` did not finish within "
                    f"{limit:.0f}s; nothing was committed (the changes stay staged)")
        except OSError as e:
            return f"save-state --commit: `{' '.join(argv[:2])}` could not run: {e}"
        if r.returncode == 0:
            if argv[1] == "commit":
                first = r.stdout.strip().splitlines()[0] if r.stdout.strip() else ""
                from rich.markup import escape
                console.print(f"[green]committed[/] {escape(first)}")
            continue
        both = (r.stdout or "") + (r.stderr or "")
        if argv[1] == "commit" and "nothing to commit" in both:
            console.print("[green]committed[/] (nothing to commit)")
            return None
        if r.stderr.strip():
            click.echo(r.stderr.rstrip(), err=True)
        stopped = sorted({m.group(1) for m in re.finditer(
            r"(?m)^rmx rules check: (\S+) (?:fail|could not run) \(", both)})
        if stopped:
            return (f"save-state --commit: the commit was stopped by the commit-msg hook's "
                    f"check(s) {', '.join(stopped)}; nothing was committed and the changes stay "
                    "staged (the report is above)")
        tail = " / ".join(ln.strip() for ln in both.splitlines() if ln.strip())[-300:]
        return (f"save-state --commit: `{' '.join(argv[:2])}` exited {r.returncode}: "
                f"{tail or '(no output)'}")
    return None


def _hook_envelope(root: Path, hook: str) -> "dict | None":
    """The hook envelope on stdin (`stm.read_hook_envelope`, the ONE parser), or None when it
    is unreadable or carries no session id (the parser says which on stderr and records it)."""
    from refmatrix import stm as stm_mod
    raw = "" if sys.stdin is None or sys.stdin.isatty() else sys.stdin.read()
    return stm_mod.read_hook_envelope(raw, root=root, hook=hook, require_session=True,
                                      prose_ok=False).envelope


def _precompact_hook(root: Path, *, save: bool, message: "str | None" = None,
                     promote: bool = True, memory_dir: "Path | None" = None,
                     lint: bool = True, sync: bool = False,
                     timeout: "float | None" = None) -> None:
    """PreCompact (task-compaction-as-handoff R1/R2/R4, L195, 2026-11-24): save state WITH
    promote for the envelope's session (its `transcript_path` feeds R6's goal), THEN print the
    one summary instruction (`handoff.precompact_instruction`) and nothing else, since every
    PreCompact stdout byte becomes summary instructions. Progress and failures go to stderr;
    the exit is 0 even when the save fails (lead ruling L200), so the instruction, naming the
    last good save-state, still reaches the summary. A manual `/compact <text>` saves and
    prints nothing (R4): the user's instructions are not competed with.

    `save=False` is `rmx handoff precompact`, the entry generated with
    `precompact_checkpoint=False`: no save, the instruction names the newest save-state.

    Before this, the generated `rmx save-state --no-promote` read no envelope and raised
    SessionUnresolved in every sandbox child (measured 2026-11-23, RED).

    A subagent's compaction (`agent_id` in the envelope; it carries the LEAD's session id)
    saves nothing and prints nothing, so Claude Code's own summary stands for it (bsd-cah r1
    #b-2, bug-307, 2026-11-24). `timeout` is ONE bound on the save (s-2, L203): the file is
    written first; a store commit that overruns is said as deferred, never lost."""
    from refmatrix import handoff as _handoff, verbs as _verbs
    tag = "rmx save-state --precompact" if save else "rmx handoff precompact"
    d = _hook_envelope(root, tag) or {}
    if _handoff.is_subagent(d):
        click.echo(f"{tag}: a subagent's compaction (agent_id {d.get('agent_id')}): nothing "
                   f"saved, no instruction; Claude Code's own summary stands", err=True)
        return
    session = str(d["session_id"]) if d.get("session_id") else None
    trigger = str(d.get("trigger") or "auto")
    custom = str(d.get("custom_instructions") or "")
    saved, failed = None, False
    if save:
        if session is None:
            failed = True
            click.echo(f"{tag}: FAILED: the hook envelope carries no session_id; nothing was "
                       f"saved", err=True)
        else:
            err, incomplete = None, False
            try:
                saved = _verbs.save_state(
                    root, message=message, promote=promote, session=session,
                    memory_dir=str(memory_dir) if memory_dir else None, lint=lint, sync=sync,
                    transcript=str(d.get("transcript_path") or "") or None, timeout=timeout)
            except _verbs.SaveStateIncompleteError as e:
                saved, err, incomplete = e.result, None, True   # the handoff file WAS written
                click.echo(f"{tag}: the store commit was deferred: "
                           f"{' '.join(str(e).split())}. {saved.get('target')} is on disk and "
                           f"is the durable record; a promote the daemon did not confirm is "
                           f"applied when the writer frees, and the memory bridge (the "
                           f"SessionStart catch-up, or the next `rmx save-state`) brings the "
                           f"file into the store.", err=True)
            except _verbs.VerbError as e:
                failed, err = True, str(e)
            except Exception as e:  # noqa: BLE001 -- said on stderr; PreCompact exits 0
                failed, err = True, f"{type(e).__name__}: {e}"
            perr = ((saved or {}).get("promoted") or {}).get("error")
            promo = ((saved or {}).get("promoted") or {})
            queued = promo.get("note") if promo.get("queued") else None
            if queued and not err and not incomplete:
                # task-hook-writes-queue (L212; lead ruling L215, 2026-11-24): a QUEUED promote
                # is NOT a deferred commit. It is durable in the hook-writes spool and the daemon
                # applies it at its next drain, so stderr carries the queued note only and the
                # L204 counter (commits left undone) is not touched; counting it would report a
                # risk that does not exist (L211). Only a FAILED enqueue takes the deferral
                # path above (SaveStateIncompleteError).
                click.echo(f"{tag}: {queued}", err=True)
            _handoff.record_precompact_save(root, session, saved=bool(saved),
                                            promote_error=perr, promote_queued=queued,
                                            save_error=None if saved else err)
            if saved:
                click.echo(f"{tag}: wrote {saved.get('target')} ({saved.get('events')} events, "
                           f"session {session})"
                           + (f"; promoted {promo.get('name')}" if promo.get("id") else "")
                           + (f"; queued {promo.get('name')}" if queued else ""),
                           err=True)
            if err:
                click.echo(f"{tag}: FAILED: {' '.join(err.split())}", err=True)
    if trigger == "manual" and custom.strip():
        return
    memdir = (Path(memory_dir).resolve() if memory_dir
              else _handoff.default_memory_dir(root.parent))
    try:
        text = _handoff.precompact_instruction(root, session, memdir=memdir, saved=saved,
                                               save_failed=failed, checkpoint=save)
    except Exception as e:  # noqa: BLE001 -- said; a minimal instruction still prints
        click.echo(f"{tag}: could not name the handoff in the instruction: "
                   f"{type(e).__name__}: {e}", err=True)
        text = ("Compaction summary: write at most one line, naming the task in progress. "
                "Do not restate files, decisions or plans; the handoff injected after "
                "compaction is authoritative.\n")
    click.echo(text, nl=False)


def _recall_state_handoff(root: Path, memory_dir: "Path | None",
                          max_bytes: "int | None") -> None:
    """`rmx recall-state --handoff`, the SessionStart(compact|clear) entry
    (task-compaction-as-handoff R3/R3b/R6, L195, 2026-11-24): write the report, byte for
    byte what `rmx recall-state --session <s>` prints (over `handoff.HANDOFF_MAX_BYTES`,
    40,000 B, the fitted report with the cut stated: bug-318), to `<store>/handoffs/<session>.txt`,
    arm the session's read gate, and print only the pointer (path, bytes, "before any other
    action", "authoritative", the active goal). A full handoff measured 45,870 B on
    2026-11-14, over the hook cap and the Bash tool's output cap; a Read carries neither.
    The file cannot be written (or the envelope names no session): one line saying so, then
    25.1's budgeted inline report (`--max-bytes N`), exit 0. A report that cannot be built is
    one `Error:` line and exit 1, as without `--handoff`."""
    from refmatrix import handoff as _handoff, hook_budget, verbs as _verbs
    d = _hook_envelope(root, "recall-state --handoff") or {}
    if _handoff.is_subagent(d):
        # bsd-cah r1 #b-1/#b-2 (bug-307): a subagent's compaction fires the project's
        # SessionStart(compact) with the LEAD's session id. Its handoff is not the lead's: no
        # file, no gate, no pointer; Claude Code's own summary stands for the subagent.
        click.echo(f"recall-state --handoff: a subagent's {d.get('source') or 'session start'} "
                   f"(agent_id {d.get('agent_id')}): no handoff written, nothing gated",
                   err=True)
        return
    session = str(d["session_id"]) if d.get("session_id") else None
    source = str(d.get("source") or "")
    try:
        rep = _verbs.recall_state(root, session=session,
                                  memory_dir=str(memory_dir) if memory_dir else None,
                                  max_bytes=max_bytes)
        # bug-318: the file stays under the Read cap; the cut is stated in it.
        full = _handoff.fit_recall_state(rep, _handoff.HANDOFF_MAX_BYTES)[0]
        fitted = rep.get("text")
        if fitted is None:
            fitted = _handoff.fit_recall_state(
                rep, hook_budget.resolve("recall_state", None))[0]
    except _verbs.VerbError as e:
        raise click.ClickException(" ".join(str(e).split())) from e
    except Exception as e:  # noqa: BLE001 -- converted to ONE named Error: line, exit 1
        raise click.ClickException(
            " ".join(f"recall-state: {type(e).__name__}: {e}".split())) from e
    if session is None:
        out = _handoff.handoff_fallback("the hook envelope carries no session_id", fitted)
    else:
        try:
            written = _handoff.write_pulled_handoff(root, session, full, source=source)
        except OSError as e:
            click.echo(f"recall-state --handoff: could not write the handoff file: "
                       f"{type(e).__name__}: {e}", err=True)
            out = _handoff.handoff_fallback(f"{type(e).__name__}: {e}", fitted)
        else:
            out = _handoff.handoff_pointer(written, source=source,
                                           savestate=rep.get("savestate"))
    click.echo(out, nl=False)


@main.command("recall-state")
@click.option("-s", "--session", default=None,
              help="STM session to resume. Default: active Claude session.")
@click.option("--memory-dir", "memory_dir", type=click.Path(path_type=Path),
              default=None, help="Override the curated-memory dir.")
@click.option("--json", "as_json", is_flag=True,
              help="Emit the structured resume payload as JSON.")
@click.option("--max-bytes", "max_bytes", type=int, default=None,
              help="Fit the report into N UTF-8 bytes, whole blocks only (handoff head, "
                   "anomalies, git, daemon, recent memories, STM digest), with a trailer "
                   "naming `rmx recall-state` when anything was cut. The SessionStart "
                   "compact|clear hook passes hook_budget's recall_state entry.")
@click.option("--handoff", "handoff_file", is_flag=True,
              help="The SessionStart compact|clear hook form: write the report (over 40,000 B the fitted one, cut stated) to "
                   "<store>/handoffs/<session>.txt (session from the hook envelope on "
                   "stdin), gate the session's tools until that file is Read, and print "
                   "only a pointer to it. If the file cannot be written, the --max-bytes "
                   "report prints inline instead.")
def recall_state(session, memory_dir, as_json, max_bytes, handoff_file):
    """Pull the prior session's handoff and orient — the mirror of save-state.

    Read-only. PULLS and reports, so the next instance starts warm instead of
    cold:

    \b
      • Latest save-state handoff (`savestate_<session>`) — the durable
        resume point: prior git state, focus, tasks, recent-memory links
      • STM focus digest — the live session's short-term working memory
        condensed (top symbols, topics, milestones, intent arc). Cold at a
        fresh session start; populated when recalled mid-session.
      • Recent memories — the most-recently-touched memory files
      • git state — branch, HEAD, commits-ahead-of-trunk, dirty tree
      • daemon health — running / pid for the active store
      • Anomalies — dirty tree, unmerged/undeployed commits, a stale daemon,
        and each line of the project's `.claude/recall-checks/` (L287; only in a
        project listed in `~/.refmatrix/recall-checks.allow`)

    `--json` emits the raw payload (what the `rmx_recall_state` MCP tool
    returns). After this, decide the next action — recall-state does not start
    work on its own.

    The text report is `handoff.recall_state_blocks`, the renderer the verb's `text` uses
    (task 25.1 R11, 2026-11-11), so the compact|clear hook's fitted output and an
    interactive run begin with the same lines. A failure is ONE `Error:` line and a non-zero
    exit, never a traceback (the user's 2026-11-10 rule).
    """
    root = _root()
    if handoff_file:
        _recall_state_handoff(root, memory_dir, max_bytes)
        return
    from refmatrix import handoff as _handoff, verbs as _verbs
    # ANY failure is one `Error:` line (bsd-251 m-5, ruling L68, 2026-11-14): only the verb's
    # `VerbError`s were converted, so a save-state with non-UTF-8 bytes (`UnicodeDecodeError`)
    # put a traceback into the compact|clear hook. A `VerbError` keeps its own words; anything
    # else is named by its type. The output is built before anything is written, so a failure
    # never leaves half a report on stdout.
    try:
        # The verb resolves (bug-109 r2 #s-2: a CLI-resolved session reached it as
        # `explicit`), after it has read the pointer-error clauses (task 21.1 D6).
        rep = _verbs.recall_state(root, session=session,
                                  memory_dir=str(memory_dir) if memory_dir else None,
                                  max_bytes=max_bytes)
        if as_json:
            import json as _json
            out, nl = _json.dumps(rep, default=str, indent=2), True
        elif max_bytes is not None:
            out, nl = rep["text"], False
        else:
            out, nl = _handoff.fit_recall_state(rep, None)[0], False
    except _verbs.VerbError as e:
        raise click.ClickException(" ".join(str(e).split())) from e
    except Exception as e:  # noqa: BLE001 -- converted to ONE named Error: line, exit 1
        raise click.ClickException(
            " ".join(f"recall-state: {type(e).__name__}: {e}".split())) from e
    click.echo(out, nl=nl)


@main.group("rules")
def rules_grp():
    """Instruction units: the one source file of each rule (task-I1.b1, plan-32, ADR-0007).

    `rmx install-hooks --apply` compiles the units of `.claude/{triggers,checks,rules,skills}/`
    and the packaged ones into `.claude/rmx-instructions.json`; `--check` proves every installed
    artifact equals its render and runs each local unit's fixtures."""


@rules_grp.command("replay")
@click.argument("unit_id")
@click.option("--days", type=int, default=30, show_default=True,
              help="How many days of STM tool events to read.")
@click.option("--show", is_flag=True,
              help="Print each hit's matched text (to the terminal only). Without it, hits are "
                   "the session hash, the time and the sha256 of the text.")
def rules_replay(unit_id, days, show):
    """Replay a unit's pattern over the STM ring, read-only (task-I1.b1 #d7).

    Reads `<store>/stm/*.jsonl` as files (no daemon, no store open): the tool events of the
    last DAYS days, the hits of the unit's tool binds (tool, `match`, `unless`). A deny is
    replayed before it ships: the unit is found in the layers by id, compiled or not. The
    limits line says what the ring cannot show."""
    from refmatrix import instructions
    root = _root()
    if days < 1:
        raise click.ClickException("--days must be at least 1")
    try:
        unit = instructions.find_unit(root.parent, unit_id)
    except LookupError as exc:
        raise click.ClickException(str(exc)) from exc
    rep = instructions.replay(root, unit, days=days)
    for line in instructions.format_replay(rep, show=show):
        click.echo(line)


@rules_grp.command("loaded")
def rules_loaded():
    """Record one instruction load in the ledger (hook plumbing; task-I1.b2 #d8).

    The generated `InstructionsLoaded` entry runs this with the envelope on stdin: one
    `loaded` row in `<store>/instructions/ledger.jsonl` (ADR 0007 #ledger-row; no path text,
    a file that is not a unit is `file:<sha256 of its path>`). The entry bakes this project's
    store in; with no store there, nothing is written and that is not an error (ADR 0007
    #consequences): never the global store, never a new store. A row that cannot be written,
    or an unreadable envelope, is ONE stderr line and exit 1 (never 2, bug-308). No daemon
    call: one file append."""
    from refmatrix import instructions
    from refmatrix import stm as stm_mod
    root = _root()
    raw = _hook_stdin_text("rules loaded")
    if not root.is_dir():
        return
    env = stm_mod.read_hook_envelope(raw, root=root, hook="rules loaded",
                                     require_session=True, prose_ok=False)
    if env.envelope is None:
        raise SystemExit(1)             # read_hook_envelope said why, in one line
    try:
        res = instructions.record_loaded(root, env.envelope)
    except (instructions.LedgerWriteError, ValueError) as e:
        raise click.ClickException(" ".join(f"rules loaded: {e}".split())) from None
    problems = list(res["problems"])
    if res["reap_error"]:
        problems.append(f"the row was written; the reap of {res['path']} failed: "
                        f"{res['reap_error']}")
    if problems:
        raise click.ClickException(" ".join(("rules loaded: " + "; ".join(problems)).split()))


@rules_grp.command("fire")
@click.option("--event", type=click.Choice(["PreToolUse", "PostToolUse", "SessionStart"]),
              required=True, help="The hook event the generated entry fires on.")
def rules_fire(event):
    """The instruction dispatcher (hook plumbing; task-I1.b3, ADR 0007 #dispatcher).

    The generated PreToolUse / PostToolUse entry runs this, with the envelope on stdin, only
    after its bash prefilter matched (D2). It reads the compiled table, decides on the call's
    effective targets (D3) and prints at most one JSON object: a deny, a gate (a deny once per
    context, D5), or an inject; never `allow` (D4). On SessionStart it prints the
    once-per-count failure report (D8, D9). Every problem is ONE stderr line and exit 1, AFTER
    the decision is printed: the generated wrapper counts it in `<store>/hook_failures.jsonl`
    and exits 0, so no failure of the dispatcher ever blocks a call (D8, bug-308). No daemon
    call, no store open; its time budget is `RMX_RULES_FIRE_BUDGET_S` or one second inside the
    entry's `timeout`."""
    from refmatrix import instructions
    root = _root()
    raw = _hook_stdin_text(f"rules fire {event}")
    if event == "SessionStart":
        try:
            lines, problems = instructions.failure_report(root)
        except (OSError, ValueError) as e:
            raise click.ClickException(" ".join(f"rules fire SessionStart: the failure report "
                                                f"could not be read: {type(e).__name__}: "
                                                f"{e}".split())) from None
        for line in lines:
            click.echo(line)
        if problems:
            raise click.ClickException(" ".join(("rules fire SessionStart: "
                                                 + "; ".join(problems)).split()))
        return
    res = instructions.fire(root, event, raw, started=_CLI_T0)
    if res.stdout:
        click.echo(res.stdout)
    if res.failures:
        raise click.ClickException(" ".join((f"rules fire {event}: "
                                             + "; ".join(res.failures)).split()))


@rules_grp.command("check")
@click.option("--on", "on", type=click.Choice(["commit", "merge", "release", "auto"]),
              required=True,
              help="The git event whose checks run; `auto` reads it from the repository "
                   "(MERGE_HEAD: merge; a staged change to pyproject.toml's version line: "
                   "release; else commit), the generated commit-msg hook's form.")
@click.option("--message", default=None,
              help="The commit message file the checks read (RMX_CHECK_MESSAGE); the hook "
                   "passes git's.")
@click.option("--json", "as_json", is_flag=True, help="Print the verb's result as JSON.")
def rules_check(on, message, as_json):
    """Run this repository's compiled check units for a git event (task-I1.e #d1).

    Every `check` unit of the event runs as `sh -c <run>` from the repository root, side by
    side, with RMX_CHECK_ON, RMX_CHECK_FILES (one per line), RMX_CHECK_RANGE,
    RMX_CHECK_MESSAGE and RMX_CHECK_COMMIT set. A merge also runs the commit checks over the
    branch's files; a release runs the commit checks too. Exit 0 when every check passed or
    there is none; exit 1 naming each check that failed or could not run (a command that
    cannot start, or that outlives RMX_CHECK_TIMEOUT_S, 60 s), or naming the compiled table
    when it cannot be read. The generated `commit-msg` hook runs `--on auto`; its non-zero
    exit stops the commit. Rows go to `<work tree>/.refmatrix` (or REFMATRIX_ROOT) only when
    that store exists. No daemon call."""
    from refmatrix import checks
    env_root = os.environ.get("REFMATRIX_ROOT")
    try:
        top = checks.toplevel(_cwd())
    except checks.CheckError as e:
        raise click.ClickException(" ".join(f"rules check: {e}".split())) from None
    root = Path(env_root) if env_root else top / ".refmatrix"
    try:
        res = _rules_verbs().rules_check(root, on, message=message, repo=str(top))
    except _rules_verbs().VerbError as e:
        raise click.ClickException(" ".join(str(e).split())) from None
    failed = res["failed"]
    if as_json:
        click.echo(json.dumps(res, indent=2, sort_keys=True))
    else:
        rep = checks.Report(event=res["event"], results=[
            checks.Result(id=f["id"], sha=None, on=f["on"], text=f["text"],
                          outcome=f["outcome"], why=f["why"], stderr=f["stderr"])
            for f in failed] + [checks.Result(id=i, sha=None, on="", text="", outcome="pass")
                                for i in res["passed"]], next=res.get("next"))
        for line in checks.format_report(rep):
            click.echo(line, err=bool(failed))
    if res.get("unrecorded"):
        click.echo(f"rmx rules check: {res['unrecorded']}", err=True)
    if res["problems"]:
        click.echo(" ".join(("rmx rules check: " + "; ".join(res["problems"])).split()),
                   err=True)
    if failed or res["problems"]:
        raise SystemExit(1)


def _rules_verbs():
    from refmatrix import verbs as _verbs
    return _verbs


@rules_grp.command("builtin")
@click.argument("name")
def rules_builtin(name):
    """One packaged check's logic over git state and files (hook plumbing; task-I1.e #d5).

    A check unit's `run:` calls this (`rmx rules builtin pop-in-commit`); it reads the state
    the runner describes in RMX_CHECK_ON / _FILES / _RANGE / _MESSAGE / _COMMIT, from the
    current repository. Each problem is one stderr line and the exit is 1; a state it cannot
    read is one stderr line and exit 1 too. No daemon call, no store. Names: pop-in-commit,
    registry-row, handoff-ac, fixed-is-reachable, open-findings, self-audit-section,
    seen-failing, never-red."""
    from refmatrix import checks
    try:
        problems = checks.run_builtin(name, _cwd())
    except checks.CheckError as e:
        raise click.ClickException(" ".join(f"rules builtin {name}: {e}".split())) from None
    for p in problems:
        click.echo(f"{name}: {p}", err=True)
    if problems:
        raise SystemExit(1)


@main.group("handoff")
def handoff_grp():
    """Compaction and /clear as a handoff: the generated hooks behind the pulled handoff file.

    After compaction or /clear, `rmx recall-state --handoff` writes the full report to
    `.refmatrix/handoffs/<session>.txt` and injects a pointer. Until that file is Read, these
    hooks deny every other tool call of the session (`gate`), re-say the pointer on every
    prompt (`remind`), and record the Read (`pulled`); a missing or unreadable file stands the
    gate down in one line. `rmx telemetry --context` reports the pulls and stand-downs.
    Generated by `rmx install-hooks`; not for interactive use (task-compaction-as-handoff,
    L195, 2026-11-24)."""


@handoff_grp.command("gate")
def handoff_gate():
    """PreToolUse: deny every tool call but a Read of the unread handoff file (JSON
    `permissionDecision: deny` at exit 0); a missing or unreadable file stands the gate down
    in one line. Never exit 2 (bsd-cah r1 #s-1): any failure here allows the call, loudly."""
    from refmatrix import handoff as _handoff
    root = _root()
    d = _hook_envelope(root, "handoff gate")
    if d is None:
        return
    verdict, msg = _handoff.gate_decision(root, d)
    if verdict == "deny":
        click.echo(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse", "permissionDecision": "deny",
            "permissionDecisionReason": msg}}))
        return
    if verdict == "stand_down":
        # One line, on stdout as Claude Code's `systemMessage` (shown to the user): the call
        # proceeds, nothing is decided for the permission system.
        click.echo(json.dumps({"systemMessage": msg}))


@handoff_grp.command("pulled")
def handoff_pulled():
    """PostToolUse(Read): a Read of the session's handoff from its start lifts the gate and
    records the pull (path, bytes, seconds since the file was written)."""
    from refmatrix import handoff as _handoff
    root = _root()
    d = _hook_envelope(root, "handoff pulled")
    if d is None:
        return
    try:
        got = _handoff.record_pull(root, d)
    except OSError as e:
        raise click.ClickException(
            f"handoff pulled: could not record the pull: {type(e).__name__}: {e}") from e
    if got and got.get("stood_down"):
        click.echo(json.dumps({"systemMessage": got["stood_down"]}))


@handoff_grp.command("remind")
def handoff_remind():
    """UserPromptSubmit: the one-line pointer while the session's handoff is unread."""
    from refmatrix import handoff as _handoff
    root = _root()
    d = _hook_envelope(root, "handoff remind")
    if d is None:
        return
    line = _handoff.remind_line(root, d.get("session_id"), agent=_handoff.is_subagent(d))
    if line:
        click.echo(line)


@handoff_grp.command("precompact")
def handoff_precompact():
    """PreCompact with the checkpoint off (`precompact_checkpoint=False`): no save; print the
    one-line summary instruction naming the newest save-state and the handoff file."""
    _precompact_hook(_root(), save=False)


@handoff_grp.command("agent")
@click.option("--event", "event", type=click.Choice(["launch", "stop"]), required=True,
              help="launch: the PostToolUse(Agent) row; stop: the SubagentStop row.")
def handoff_agent(event):
    """PostToolUse(Agent) / SubagentStop: one row of the subagent launch ledger,
    `.refmatrix/agents/launches.jsonl`, which `rmx recall-state` reads after a /clear or a
    restart (Q141, L367, 2026-11-30; `agent_ledger`). Prints nothing on stdout (hook text is
    paid in tokens). A row that cannot be written, or a ledger reap that failed, is one stderr
    line and exit 1, which the generated wrapper counts in `hook_failures.jsonl`."""
    from refmatrix import agent_ledger
    root = _root()
    d = _hook_envelope(root, f"handoff agent --event {event}")
    if d is None:
        raise SystemExit(1)             # the parser said why on stderr and recorded it
    try:
        _row, res = agent_ledger.record(root, d, event)
    except (OSError, ValueError) as e:
        click.echo(f"rmx handoff agent: no {event} row written: {type(e).__name__}: {e}",
                   err=True)
        raise SystemExit(1) from e
    if res.reap_error:
        click.echo(f"rmx handoff agent: the {event} row was written; the ledger reap failed: "
                   f"{res.reap_error}", err=True)
        raise SystemExit(1)


@main.group("session")
def session_grp():
    """Past Claude Code session index. ingest / (recall, show, list — Phase C).

    Ingests session JSONLs from ~/.claude/projects/ into a dedicated
    sessions-<project> partition. Cards are compressed (~2% of source) GMD
    docs holding user prompts, assistant decisions, files touched, commits,
    and tool counts. Raw JSONLs stay on disk; cards reference them by path."""


@session_grp.command("ingest")
@click.argument("targets", nargs=-1,
                type=click.Path(exists=True, path_type=Path))
@click.option("--all-projects", is_flag=True,
              help="Walk every project under ~/.claude/projects/. Default "
                   "(no targets, no flag) scopes to the project matching "
                   "the current cwd.")
@click.option("--force", is_flag=True,
              help="Rebuild cards even if content_hash matches the existing "
                   "card on disk. Default skips unchanged sessions.")
@click.option("--verbose", "-v", is_flag=True,
              help="Print per-session progress.")
@click.option("--no-index", is_flag=True,
              help="Build cards on disk but skip the ingest-gmd step. "
                   "Useful for previewing card output without touching the "
                   "store.")
def session_ingest_cmd(targets, all_projects, force, verbose, no_index):
    """Parse Claude Code session JSONLs into GMD cards + index them.

    Default scope (no args): the ~/.claude/projects/ directory matching the
    current rmx project's cwd. Pass explicit paths (file or dir) to override.
    `--all-projects` walks every project under ~/.claude/projects/.

    One run at a time across the user (L206, 2026-11-24): the launchd
    indexers of six stores overlapped seven-wide under load. A run that finds
    another indexer holding `session_ingest.indexer_lock` exits 0 with one
    counted line naming it; the next tick catches up."""
    from refmatrix.session_ingest import indexer_lock, indexer_lock_path

    root = _root()
    with indexer_lock(root) as holder:
        if holder is not None:
            click.echo(f"session ingest: skipped=1 — another indexer holds "
                       f"{indexer_lock_path()} ({holder})")
            return
        _session_ingest_locked(root, targets, all_projects, force, verbose, no_index)


def _session_ingest_locked(root, targets, all_projects, force, verbose, no_index):
    """`rmx session ingest`'s body, run under the indexer lock."""
    from refmatrix import daemon as daemon_mod
    from refmatrix.ingest_gmd import collect_gmd_files, ingest_gmd_paths
    from refmatrix.session_ingest import (ingest_session, link_raw,
                                          parse_session_jsonl)

    cards_dir = root / "sessions"
    claude_projects = Path.home() / ".claude" / "projects"

    # Resolve which JSONL files to parse.
    jsonls: list[Path] = []
    if targets:
        for t in targets:
            tp = Path(t).resolve()
            if tp.is_file() and tp.suffix == ".jsonl":
                jsonls.append(tp)
            elif tp.is_dir():
                jsonls.extend(sorted(tp.glob("*.jsonl")))
                jsonls.extend(sorted(tp.glob("**/*.jsonl")))
    elif all_projects:
        if not claude_projects.is_dir():
            raise click.ClickException(f"no such dir: {claude_projects}")
        jsonls.extend(sorted(claude_projects.glob("**/*.jsonl")))
    else:
        # Default: project matching current rmx root's cwd.
        project_cwd = root.resolve().parent
        slug = _encode_claude_project_dir(project_cwd)
        proj_dir = claude_projects / slug
        if not proj_dir.is_dir():
            raise click.ClickException(
                f"no Claude Code project dir for {project_cwd} "
                f"(expected {proj_dir}). Pass an explicit path or "
                f"use --all-projects."
            )
        jsonls.extend(sorted(proj_dir.glob("*.jsonl")))

    # Dedup while preserving order.
    seen: set[Path] = set()
    jsonls = [p for p in jsonls if not (p in seen or seen.add(p))]

    if not jsonls:
        console.print("[yellow]no session JSONLs found[/]")
        return

    cards_dir.mkdir(parents=True, exist_ok=True)
    # Skip sessions still being actively written. The live session's JSONL
    # changes every turn, so its content_hash never matches — without this it
    # gets fully re-parsed + re-ingested on every indexer tick, and a long
    # session's card grows until each GMD ingest holds the daemon's writer
    # lock for minutes (the wedge that times out `rmx stats`). A session
    # quiet for RMX_SESSION_INGEST_QUIET_S (default 300s) is treated as
    # settled and ingested once; --force overrides.
    import time as _time
    quiet_s = float(os.environ.get("RMX_SESSION_INGEST_QUIET_S", "300") or "300")
    now = _time.time()
    built: list[Path] = []
    link_counts: dict = {}
    link_failures: list = []
    skipped = 0
    active_skipped = 0
    for jp in jsonls:
        session_id = jp.stem
        if not force:
            try:
                age = now - jp.stat().st_mtime
            except OSError:
                age = quiet_s + 1.0
            if age < quiet_s:
                active_skipped += 1
                if verbose:
                    console.print(
                        f"  skip {session_id} (active — modified {age:.0f}s ago)"
                    )
                continue
        card_path = cards_dir / f"{session_id}.md"
        if card_path.exists() and not force:
            try:
                existing = card_path.read_text(encoding="utf-8")
                new_data = parse_session_jsonl(jp)
                if f"content_hash: {new_data.content_hash}" in existing:
                    skipped += 1
                    # Protect the source even when the card is unchanged. The
                    # already-carded transcripts are the OLD ones — the most
                    # likely to be removed upstream and the least likely to be
                    # re-ingested — so skipping the link here would leave
                    # exactly the at-risk set unprotected.
                    _st, _ = link_raw(jp, cards_dir)
                    link_counts[_st.split(":")[0]] = \
                        link_counts.get(_st.split(":")[0], 0) + 1
                    if _st.startswith("failed"):
                        link_failures.append(f"{session_id}: {_st}")
                    if verbose:
                        console.print(f"  skip {session_id} (hash match) [raw: {_st}]")
                    continue
            except Exception:
                pass
        out, data, link_status = ingest_session(jp, cards_dir)
        built.append(out)
        link_counts[link_status.split(":")[0]] = \
            link_counts.get(link_status.split(":")[0], 0) + 1
        if link_status.startswith("failed"):
            link_failures.append(f"{session_id}: {link_status}")
        if verbose:
            console.print(
                f"  card {session_id}: {data.turn_count} turns, "
                f"{data.user_prompt_count} prompts, "
                f"{len(data.files_touched)} files"
            )

    console.print(
        f"cards: built={len(built)} skipped={skipped} "
        f"active-skipped={active_skipped} total_jsonl={len(jsonls)}"
    )
    if link_counts:
        console.print("raw transcripts protected (hard links, 0 bytes): "
                      + " ".join(f"{k}={v}" for k, v in sorted(link_counts.items())))
    # A protection failure is never silent: the source may be the only copy.
    for failure in link_failures:
        console.print(f"[red]raw link FAILED[/] {failure}")

    if no_index:
        # Cards on disk, store untouched: nothing was derived, so nothing is
        # stamped (task 15.4). A stamp here would claim a sessions graph that
        # this run deliberately did not build.
        return

    # Route through ingest_gmd with as_memory=True + sessions partition.
    partition = (
        _partition_override
        or os.environ.get("RMX_PARTITION")
        or _sessions_partition_default()
    )
    if not built:
        # Every card already matched its content hash. The sessions graph IS
        # the product of this code — a derive that changed nothing is still a
        # derive (task 15.2), and NOT stamping here would leave a fully
        # current partition reading as never-derived forever, since the next
        # run skips the same cards again.
        _stamp_derive_pass(root, partition, "sessions",
                           duration_s=_time.time() - now)
        return
    if daemon_mod.ping(root):
        resp = daemon_mod.call(root, "ingest_gmd", {
            "targets": [str(p) for p in built],
            "verbose": verbose,
            "as_memory": True,
            "memory_mtype": "session",
            "partition": partition,
        }, timeout=24 * 3600.0)
        if not resp.get("ok"):
            raise click.ClickException(resp.get("error", "daemon error"))
        console.print(resp["result"]["report"])
        # At the END, and only on a clean return: the raise above leaves the
        # previous stamp standing rather than claiming a derive that failed.
        _stamp_derive_pass(root, partition, "sessions",
                           duration_s=_time.time() - now)
        return

    files = collect_gmd_files([cards_dir])
    if not files:
        console.print("[yellow]no cards to index[/]")
        return
    s = _store()
    try:
        with s.with_partition(partition):
            stats = ingest_gmd_paths(
                s, files, verbose=verbose,
                as_memory=True, memory_mtype_default="session",
                marker_roots=[cards_dir],
            )
    finally:
        # Close the in-process writer HERE, not at interpreter exit (task 3.7): a
        # writer left open for the life of the process makes every later read-only
        # open of the same catalog in it — `verbs.snapshot_read`, which the session
        # reads now route through — fail with bug-135's "Unique file handle
        # conflict … already attached".
        if isinstance(s, Store):
            s.close()
    console.print(stats.report())
    _stamp_derive_pass(root, partition, "sessions",
                       duration_s=_time.time() - now)


# --- session-index retrieval (Phase C) ------------------------------------

def _session_partition() -> str:
    """Resolve the partition for session ops. Explicit -p / RMX_PARTITION
    wins; otherwise default to sessions-<project>."""
    return (
        _partition_override
        or os.environ.get("RMX_PARTITION")
        or _sessions_partition_default()
    )


# Shared with the `rmx_graph` timeline action (task 3.7): the session-card metadata
# readers live in graphread.
_session_meta_get = _graphread.session_meta_get
_session_meta_list = _graphread.session_meta_list


def _session_verb(**kw) -> dict:
    """One `rmx_session` call (task 3.7 #fam-session, C2) on the CLI's sessions
    partition (`-p` / RMX_PARTITION, else `sessions-<project>`)."""
    from refmatrix import verbs as _verbs
    try:
        return _verbs.session(_root(), partition=_session_partition(), **kw)
    except _verbs.VerbError as e:
        raise click.ClickException(str(e)) from e


@session_grp.command("recall")
@click.argument("query", required=False)
@click.option("--project", default=None,
              help="Filter to sessions whose metadata.project contains this "
                   "substring.")
@click.option("--branch", default=None,
              help="Filter to sessions ended on this git branch.")
@click.option("--commit", default=None,
              help="Filter to sessions where this commit sha was authored.")
@click.option("--touched", default=None,
              help="Filter to sessions that edited a file containing this "
                   "path substring.")
@click.option("--since", default=None,
              help="Only sessions ended on/after this point. Accepts `7d`, "
                   "`1h`, `30m`, bare seconds, or ISO date prefix.")
@click.option("--until", default=None,
              help="Only sessions ended on/before this point. Same formats "
                   "as --since.")
@click.option("--k", default=20, type=int, show_default=True,
              help="Result count.")
@click.option("--json", "as_json", is_flag=True,
              help="Emit JSON instead of a table.")
def session_recall_cmd(query, project, branch, commit, touched,
                       since, until, k, as_json):
    """BM25-style search over session cards with metadata filters.

    Symbolic-only: no dense vectors. Score = body match (when QUERY given) +
    recency tiebreak on metadata.ended. Without QUERY, lists most-recent
    sessions matching the filters."""
    res = _session_verb(action="recall", query=query, project_filter=project, branch=branch,
                        commit=commit, touched=touched, since=since, until=until, k=k)
    rows = res.get("sessions") or []
    if as_json:
        click.echo(json.dumps([{key: r.get(key) for key in (
            "id", "name", "session_id", "project", "branch", "started", "ended",
            "turn_count", "title", "snippet")} for r in rows], indent=2, default=str))
        return
    if not rows:
        console.print("[yellow]no matching sessions[/]")
        return
    from rich.table import Table
    from rich.text import Text
    # When the user gave a query, show the line where it actually matched —
    # otherwise the title alone (often "Recall state") says nothing about why
    # the session ranked. Match column off for the bare-list path.
    show_match = bool(query)
    t = Table(show_lines=show_match)
    t.add_column("session", style="cyan")
    t.add_column("ended", style="dim")
    t.add_column("branch")
    t.add_column("project", style="dim")
    t.add_column("title")
    if show_match:
        t.add_column("match")
    for r in rows:
        sid = r.get("session_id") or r.get("name") or ""
        row = [sid[:8] if sid else "?", (r.get("ended") or "")[:19], r.get("branch") or "",
               (r.get("project") or "").split("/")[-1], (r.get("title") or "")[:60]]
        if show_match:
            snip = r.get("snippet")
            # Wrap as literal Text so body markup like `[link]` is not parsed by rich.
            row.append(Text(snip) if snip else Text("—", style="dim"))
        t.add_row(*row)
    console.print(t)


@session_grp.command("show")
@click.argument("session_id")
@click.option("--card", "mode", flag_value="card", default=True,
              help="Print the rendered card markdown (default).")
@click.option("--raw", "mode", flag_value="raw",
              help="Print the path to the source JSONL.")
@click.option("--turns", "mode", flag_value="turns",
              help="Re-parse the source JSONL and pretty-print filtered "
                   "user prompts + assistant decisions.")
def session_show_cmd(session_id, mode):
    """Load a session by id (full uuid or 8-char prefix)."""
    from refmatrix import verbs as _verbs
    try:
        res = _verbs.session(_root(), action="show", session_id=session_id,
                             mode=mode if mode in ("card", "raw", "turns") else "card",
                             partition=_session_partition())
    except _verbs.VerbError as e:
        raise click.ClickException(str(e)) from e
    mem = res["session"]
    mode = res.get("mode") or "card"
    if mode == "card":
        click.echo(mem.get("content") or "")
        return
    if mode == "raw":
        src = _session_meta_get(mem, "jsonl_path")
        if not src:
            raise click.ClickException("no jsonl_path in card metadata")
        click.echo(src)
        return
    if mode == "turns":
        from refmatrix.session_ingest import parse_session_jsonl
        src = _session_meta_get(mem, "jsonl_path")
        if not src or not Path(src).exists():
            raise click.ClickException(f"source JSONL missing: {src}")
        data = parse_session_jsonl(Path(src))
        console.print(f"[bold cyan]Session {data.session_id}[/]")
        console.print(
            f"[dim]{data.started} → {data.ended}  "
            f"branch={data.branch}  turns={data.turn_count}[/]"
        )
        console.print()
        console.print("[bold]User prompts:[/]")
        for p in data.user_prompts:
            console.print(f"  • {p}")
        console.print()
        console.print("[bold]Assistant decisions:[/]")
        for d in data.assistant_decisions:
            console.print(d)
            console.print()


@session_grp.command("list")
@click.option("--project", default=None,
              help="Filter to sessions whose project metadata contains this "
                   "substring.")
@click.option("--branch", default=None)
@click.option("--since", default=None,
              help="Only sessions ended on/after this point. Same formats "
                   "as recall --since.")
@click.option("--limit", default=50, type=int, show_default=True)
@click.option("--offset", default=0, type=int)
@click.option("--json", "as_json", is_flag=True)
def session_list_cmd(project, branch, since, limit, offset, as_json):
    """Paginated index of sessions, sorted by ended DESC."""
    res = _session_verb(action="list", project_filter=project, branch=branch, since=since,
                        limit=limit, offset=offset)
    page, total = res.get("sessions") or [], res.get("total", 0)
    if as_json:
        click.echo(json.dumps([{key: r.get(key) for key in (
            "session_id", "project", "branch", "ended", "turn_count")} for r in page],
            indent=2, default=str))
        return
    if not page:
        console.print("[yellow]no sessions matching[/]")
        return
    from rich.table import Table
    t = Table()
    t.add_column("session", style="cyan")
    t.add_column("ended", style="dim")
    t.add_column("branch")
    t.add_column("turns", justify="right")
    t.add_column("title")
    for r in page:
        sid = r.get("session_id") or r.get("name") or ""
        t.add_row(sid[:8], (r.get("ended") or "")[:19], r.get("branch") or "",
                  str(r.get("turn_count") or ""), (r.get("title") or "")[:60])
    console.print(t)
    console.print(
        f"[dim]showing {offset + 1}-{offset + len(page)} of "
        f"{total} (limit={limit})[/]"
    )


@session_grp.command("stats")
@click.option("--project", default=None,
              help="Restrict aggregation to matching sessions.")
@click.option("--since", default=None)
def session_stats_cmd(project, since):
    """Aggregate stats: session count, turns, tool usage, top files.

    Reads through the `rmx_session` list action (every card, `limit=0`), so it
    never opens the writer slot (task 3.7 #fam-session-stats)."""
    from collections import Counter
    filtered = _session_verb(action="list", project_filter=project, since=since,
                             limit=0).get("sessions") or []
    if not filtered:
        console.print("[yellow]no sessions matching[/]")
        return
    total_turns = 0
    total_prompts = 0
    files_counter: Counter = Counter()
    branch_counter: Counter = Counter()
    project_counter: Counter = Counter()
    model_counter: Counter = Counter()
    for r in filtered:
        m = {"metadata": r.get("metadata") or {}}
        total_turns += int(_session_meta_get(m, "turn_count") or 0)
        total_prompts += int(_session_meta_get(m, "user_prompt_count") or 0)
        for f in _session_meta_list(m, "files_touched"):
            files_counter[f] += 1
        b = _session_meta_get(m, "branch")
        if b:
            branch_counter[b] += 1
        p = _session_meta_get(m, "project")
        if p:
            project_counter[p] += 1
        for md in _session_meta_list(m, "models_used"):
            model_counter[md] += 1

    console.print(f"[bold]sessions:[/] {len(filtered)}")
    console.print(f"[bold]total turns:[/] {total_turns}")
    console.print(f"[bold]total user prompts:[/] {total_prompts}")
    if branch_counter:
        console.print(
            "[bold]branches:[/] "
            + ", ".join(f"{b}({n})" for b, n in branch_counter.most_common(5))
        )
    if project_counter:
        console.print(
            "[bold]projects:[/] "
            + ", ".join(
                f"{p.split('/')[-1]}({n})"
                for p, n in project_counter.most_common(5)
            )
        )
    if model_counter:
        console.print(
            "[bold]models:[/] "
            + ", ".join(f"{m}({n})" for m, n in model_counter.most_common())
        )
    if files_counter:
        console.print("[bold]top files touched:[/]")
        for f, n in files_counter.most_common(10):
            console.print(f"  {n:>3} × {f}")


# --- session-index launchd backfill (Phase D) -----------------------------

@session_grp.group("launchctl")
def session_launchctl_grp():
    """macOS launchd integration for the session-index backfill ticker.

    Installs a per-store LaunchAgent that periodically runs
    `rmx session ingest`, keeping the sessions partition in sync with
    ~/.claude/projects/ without any hook dependency."""


@session_launchctl_grp.command("install")
@click.option("--interval", "interval_seconds", default=600, type=int,
              show_default=True,
              help="Seconds between ingest runs (60..3600; fired on clock minutes, the "
                   "step rounded down to a divisor of the hour, offset per store).")
@click.option("--all-projects", is_flag=True,
              help="Walk every project under ~/.claude/projects/ on each "
                   "tick (instead of the current project's matching dir).")
@click.option("--force", is_flag=True,
              help="Rewrite the plist + reload even if already installed.")
@click.option("--check", "check_only", is_flag=True,
              help="Compare the installed plist with its render (exit 1 on "
                   "drift); write nothing. Run with the deployed rmx.")
@click.option("--allow-dev", is_flag=True,
              help="Install against a dev-tree binary anyway (deliberate, "
                   "and said out loud).")
def session_launchctl_install(interval_seconds, all_projects, force, check_only, allow_dev):
    """Install + bootstrap the session-indexer LaunchAgent.

    `--check` / `--allow-dev` are the daemon command's twins (task 4.6 S3,
    2026-10-19): the session plist had no guard and no check, so 0/6
    installed labels carried ExitTimeOut and nothing could say so."""
    from refmatrix import launchctl as lc
    from refmatrix import session_launchctl as sl
    root = _root()
    rmx = _plist_rmx()
    if check_only:
        ok, why = sl.check(root, rmx=rmx)
        if ok:
            console.print(f"[green]session plist in sync[/] {sl.plist_path(root)}")
            return
        if lc.reason_kind(why) == "identity":
            console.print(f"[red]binary not verified[/] — {why}")
            raise SystemExit(1)
        console.print(f"[red]session plist DRIFT[/] {why}")
        console.print("fix: `rmx session launchctl install --force` (or `rmx hub relaunch-fleet`)")
        raise SystemExit(1)
    try:
        p = sl.install(
            root, partition=_session_partition(),
            interval_seconds=interval_seconds,
            all_projects=all_projects, force=force,
            rmx=rmx, allow_dev=allow_dev,
        )
    except (RuntimeError, FileNotFoundError, ValueError) as e:
        raise click.ClickException(str(e))
    console.print(f"[green]installed[/] {p}")
    flags = sl.installed_flags(root)
    step = flags["interval_seconds"] // 60
    minutes = ",".join(str(m) for m in range(flags["offset_minutes"], 60, step))
    console.print(
        f"label: {sl.label_for_root(root)}  "
        f"every {step} min at minutes {minutes}  "
        f"all_projects: {all_projects}"
    )


@session_launchctl_grp.command("uninstall")
def session_launchctl_uninstall():
    """Bootout + remove the session-indexer LaunchAgent."""
    from refmatrix import session_launchctl as sl
    root = _root()
    try:
        removed = sl.uninstall(root)
    except RuntimeError as e:
        raise click.ClickException(str(e))
    if removed:
        console.print(f"[yellow]uninstalled[/] {sl.plist_path(root)}")
    else:
        console.print("[dim]no session-indexer agent to remove[/]")


@session_launchctl_grp.command("status")
def session_launchctl_status():
    """Report whether the session-indexer agent is installed + loaded."""
    from refmatrix import session_launchctl as sl
    root = _root()
    p = sl.plist_path(root)
    inst = sl.is_installed(root)
    loaded = sl.is_loaded(root) if inst else False
    console.print(f"plist:     {p}")
    console.print(f"label:     {sl.label_for_root(root)}")
    console.print(f"installed: {'[green]yes[/]' if inst else '[red]no[/]'}")
    console.print(f"loaded:    {'[green]yes[/]' if loaded else '[red]no[/]'}")


@main.command("cctree", context_settings={
    "ignore_unknown_options": True, "allow_extra_args": True,
    "help_option_names": [],
})
@click.pass_context
def cctree_cmd(ctx):
    """Prompt -> action tree for Claude Code sessions.

    Every flag is passed through to cctree unchanged (`rmx cctree --help` for
    the full set): --list, --session <id>, --json, --html OUT, --html-site DIR,
    --summary --all-projects, --follow, --full.

    The hub serves the same renderers at /cctree, so the tree is browsable
    without generating files.
    """
    import sys as _sys
    from refmatrix import cctree

    argv = _sys.argv
    try:
        # cctree parses sys.argv itself; hand it just the post-subcommand args
        # so `rmx cctree --list` and `cctree.py --list` behave identically.
        _sys.argv = ["cctree"] + list(ctx.args)
        cctree.main()
    finally:
        _sys.argv = argv


@main.command("tools-primer")
@click.option("--json", "as_json", is_flag=True,
              help="Emit JSON instead of markdown.")
@click.option("--group", "scope_group", default=None,
              help="Restrict to one subgroup (e.g. 'memory').")
@click.option("--include-options/--no-options", default=True,
              help="Include per-command options + arguments.")
def tools_primer(as_json, scope_group, as_options=None, include_options=True):
    """Produce an agent-consumable primer describing the rmx CLI surface.

    Same role an MCP `tools/list` response plays for an MCP-enabled agent:
    one record per command with name, summary, arguments, options, and
    when-to-use guidance, structured so an agent can plan invocations
    without trial-and-error.

    Markdown by default (CLAUDE.md-friendly). Pass --json for a machine-
    readable structure suitable for piping into another tool.

    Examples:
        rmx tools-primer                       # all commands, markdown
        rmx tools-primer --group memory        # just the memory subgroup
        rmx tools-primer --json                # JSON for programmatic use
        rmx tools-primer --no-options          # compact: names + summaries
    """
    import click as _click

    def _summarize_command(cmd, full_name: str) -> dict:
        # Help text: short_help when set, else first paragraph of the
        # docstring, else the click-rendered help.
        short = cmd.short_help or ""
        long_help = (cmd.help or "").strip()
        summary = short.strip() or long_help.split("\n\n", 1)[0].replace("\n", " ").strip()
        details: list[str] = []
        if long_help and long_help != summary:
            for para in long_help.split("\n\n")[1:]:
                clean = " ".join(p.strip() for p in para.splitlines() if p.strip())
                if clean:
                    details.append(clean)
        args: list[dict] = []
        opts: list[dict] = []
        for p in cmd.params:
            entry = {
                "name": p.name,
                "required": getattr(p, "required", False),
                "help": getattr(p, "help", None),
            }
            ptype = getattr(p, "type", None)
            choices = getattr(ptype, "choices", None)
            if choices:
                entry["choices"] = list(choices)
            default = getattr(p, "default", None)
            # Skip click's internal sentinel and other non-renderables.
            if (
                default not in (None, (), [], False)
                and not callable(default)
                and type(default).__name__ != "Sentinel"
            ):
                entry["default"] = default
            if isinstance(p, _click.Argument):
                args.append(entry)
            elif isinstance(p, _click.Option):
                opts.append({
                    **entry,
                    "flags": list(p.opts) + list(p.secondary_opts),
                    "is_flag": bool(p.is_flag),
                })
        return {
            "name": full_name,
            "summary": summary,
            "details": details,
            "arguments": args,
            "options": opts,
        }

    def _walk(group, prefix: str) -> list[dict]:
        records: list[dict] = []
        for sub_name, sub_cmd in sorted(group.commands.items()):
            full = f"{prefix} {sub_name}".strip()
            if isinstance(sub_cmd, _click.Group):
                # Group header so agents can see the grouping shape.
                records.append({
                    "name": full,
                    "kind": "group",
                    "summary":
                        (sub_cmd.short_help or "").strip()
                        or (sub_cmd.help or "").strip().split("\n\n", 1)[0]
                            .replace("\n", " "),
                    "details": [],
                    "arguments": [],
                    "options": [],
                })
                records.extend(_walk(sub_cmd, full))
            else:
                rec = _summarize_command(sub_cmd, full)
                rec["kind"] = "command"
                records.append(rec)
        return records

    if scope_group is not None:
        if scope_group not in main.commands:
            raise click.ClickException(f"unknown group: {scope_group!r}")
        target = main.commands[scope_group]
        if not isinstance(target, _click.Group):
            raise click.ClickException(
                f"{scope_group!r} is a command, not a group; try without --group"
            )
        records = _walk(target, f"rmx {scope_group}")
    else:
        records = _walk(main, "rmx")

    if as_json:
        click.echo(json.dumps({"tool": "rmx", "commands": records}, indent=2))
        return

    # Markdown rendering, MCP-tools-list-shaped.
    lines: list[str] = []
    lines.append("# rmx CLI tools primer")
    lines.append("")
    lines.append(
        "Agent-consumable description of the `rmx` CLI surface. Each entry "
        "below mirrors the role an MCP `tools/list` record plays: name, "
        "summary, arguments, options, when-to-use detail. Plan invocations "
        "from this primer instead of `rmx <cmd> --help` trial-and-error."
    )
    lines.append("")
    for rec in records:
        if rec.get("kind") == "group":
            lines.append(f"## `{rec['name']}` (group)")
            if rec["summary"]:
                lines.append("")
                lines.append(rec["summary"])
            lines.append("")
            continue
        lines.append(f"### `{rec['name']}`")
        lines.append("")
        if rec["summary"]:
            lines.append(rec["summary"])
            lines.append("")
        for para in rec["details"]:
            lines.append(para)
            lines.append("")
        if include_options and rec["arguments"]:
            lines.append("**Arguments:**")
            for a in rec["arguments"]:
                req = " (required)" if a["required"] else ""
                hlp = f" — {a['help']}" if a.get("help") else ""
                lines.append(f"- `{a['name'].upper()}`{req}{hlp}")
            lines.append("")
        if include_options and rec["options"]:
            lines.append("**Options:**")
            for o in rec["options"]:
                flags = ", ".join(f"`{f}`" for f in o["flags"])
                hlp = f" — {o['help']}" if o.get("help") else ""
                ch = (
                    f" choices: {o['choices']}"
                    if o.get("choices") else ""
                )
                dv = (
                    f" default: `{o['default']}`"
                    if "default" in o else ""
                )
                lines.append(f"- {flags}{hlp}{ch}{dv}")
            lines.append("")
    click.echo("\n".join(lines))


@main.group("concept")
def concept_grp():
    """Concept-scoped cross-index queries.

    Where `context` answers the spatial question (what defines / uses a
    concept), this group answers temporal ones by JOINING the context graph
    (concept -> its files) with the session index (files/commits -> when they
    were worked on) and git (authoritative code-introduction commit)."""


@concept_grp.command("timeline")
@click.argument("concept")
@click.option("--hops", default=0, type=int, show_default=True,
              help="Concept-hops out when collecting files. 0 = files that "
                   "directly define/use/mention the concept; higher pulls in "
                   "neighbor concepts' files (wider indirect footprint).")
@click.option("--since", default=None,
              help="Only events on/after this point (7d, 1h, ISO date).")
@click.option("--until", default=None, help="Only events on/before this point.")
@click.option("--k", default=40, type=int, show_default=True,
              help="Max session rows to render.")
@click.option("--no-git", is_flag=True,
              help="Skip the git pickaxe for the code-introduction commit.")
@click.option("--json", "as_json", is_flag=True, help="Emit JSON.")
def concept_timeline_cmd(concept, hops, since, until, k, no_git, as_json):
    """When was CONCEPT introduced / worked on, directly or indirectly.

    Joins the context graph (concept -> its files) with the session index
    (files/commits -> when touched) plus a git pickaxe for the authoritative
    code-introduction commit. Direct = a session names the concept; indirect =
    a session edited one of its files without naming it. A leg that fails or is
    skipped is said (`warnings`), never dropped."""
    res = _graph_verb(action="timeline", concept=concept, hops=hops, since=since,
                      until=until, k=k, git=not no_git)
    if as_json:
        click.echo(json.dumps(res, indent=2, default=str))
        return
    for w in res.get("warnings") or []:
        click.echo(f"rmx concept timeline: {w}", err=True)
    events = res.get("events") or []
    click.echo(f"=== timeline for `{concept}` ===")
    click.echo(f"graph: {res.get('resolved_files', 0)} files, "
               f"{res.get('resolved_concepts', 0)} concepts (hops={hops})")
    if not events:
        click.echo("(no events — concept resolved but no git/session hits)")
        return
    from rich.text import Text
    t = Table(show_lines=False)
    t.add_column("date", style="dim")
    t.add_column("type", style="cyan")
    t.add_column("ref")
    t.add_column("detail")
    for e in events:
        t.add_row((e["date"] or "")[:10], e["type"], e["ref"], Text(e["detail"]))
    console.print(t)
    session_events = [e for e in events if e["type"] == "session"]
    if res.get("truncated"):
        console.print(f"[dim](+{res.get('session_count', 0) - k} more sessions; "
                      f"raise --k)[/]")
    first = events[0]
    click.echo(f"\nfirst seen: {(first['date'] or '')[:10]}  "
               f"({first['type']} {first['ref']})")
    if session_events:
        lo = session_events[0]["date"][:10]
        hi = session_events[-1]["date"][:10]
        click.echo(f"worked on: {len(session_events)} sessions, {lo} → {hi}")


def _reexec_for_fork_safety() -> None:
    """macOS only: re-exec once so a fresh libobjc loads with the
    initialize-after-fork check DISABLED.

    `OBJC_DISABLE_INITIALIZE_FORK_SAFETY` is read by libobjc ONCE at image
    load (`environ_init`) and cached — setting it from Python afterwards is
    too late for the daemon's plain `os.fork()` (double-fork, no exec): the
    cached "safety ON" state is copied into the forked daemon child, which
    then SIGABRTs the moment it touches objc:

        objc[...]: +[NSMutableString initialize] may have been in progress
        in another thread when fork() was called. ... Crashing instead.

    Re-execing a fresh interpreter with the var already present means its
    libobjc loads with the check off; the daemon we later fork inherits that
    cleared state, and loky's fork+exec workers inherit the env directly.
    `_harden_fork_safety()` (env-only, in spawn_daemon) remains a fallback
    that covers the fork+exec paths but cannot fix the no-exec daemon fork —
    this does.

    Idempotent: once the var is set we return without re-execing, so there
    is no exec loop. A launchd plist that already provides the var (see
    `launchctl.render_plist`) short-circuits here too, paying no exec cost.
    """
    if sys.platform != "darwin":
        return
    if os.environ.get("OBJC_DISABLE_INITIALIZE_FORK_SAFETY") == "YES":
        return
    os.environ["OBJC_DISABLE_INITIALIZE_FORK_SAFETY"] = "YES"
    os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
    try:
        os.execv(sys.executable, [sys.executable, *sys.argv])
    except OSError:
        # exec failed (e.g. ENOMEM) — proceed in-process; the env var still
        # helps fork+exec children even if the no-exec daemon fork can't be
        # rescued. Never block startup on this.
        pass


def cli_entry() -> None:
    """Console-script entrypoint. Wraps `main()` with invocation logging.

    Captures argv, cwd, exit code, latency, and any exception, then appends
    one JSONL record to .refmatrix/cli.log via telemetry. Preserves Click's
    exit semantics by re-raising SystemExit.
    """
    _reexec_for_fork_safety()
    import time as _time
    from refmatrix import telemetry as _tel

    t0 = _time.monotonic()
    argv = list(sys.argv[1:])
    # A deleted working directory is not a crash here (bug-212, 2026-11-11: a backgrounded
    # post-commit outlived `git worktree remove`). It is recorded -- the telemetry row carries
    # `cwd: null` and the reason -- and the command runs: one that needs a project fails at
    # its first `_cwd()` with a clean `Error:` line; one that does not (`rmx version`) works.
    cwd: "str | None"
    cwd_error: "str | None" = None
    try:
        cwd = str(_cwd())
    except _workdir.WorkingDirectoryGone as exc:
        cwd, cwd_error = None, str(exc)
    pid = os.getpid()
    exit_code = 0
    error: str | None = None
    # WHICH of the four things happened. `error` stays reserved for a failure,
    # so a reader counting errors counts failures — `rmx grep`'s no-match exit
    # and a `| head` closing the pipe are conventions, not faults (bug-052).
    outcome: str = "ok"
    # Count what this invocation writes to stdout — for a hook, exactly what it
    # injects into the model's context window. One wrapper here, not one per
    # renderer: rich resolves sys.stdout lazily, so the module-level `console`
    # is counted too (verified 2026-09-15).
    _stdout = sys.stdout
    _counter = _tel.CountingStream(_stdout)
    sys.stdout = _counter
    phase_mark("entry")
    try:
        main()
    except SystemExit as e:
        code = e.code
        exit_code = int(code) if isinstance(code, int) else (0 if code is None else 1)
        outcome, error = _tel.classify_outcome(SystemExit, e)
        raise
    except BaseException as e:
        exit_code = 1
        outcome, error = _tel.classify_outcome(type(e), e)
        raise
    finally:
        # Restore FIRST and unconditionally. Click raises SystemExit on every
        # run, so restoration on the happy path alone would leave stdout wrapped
        # for the life of the process.
        sys.stdout = _stdout
        # Phase splits go to stderr, never stdout (bug-033). For a hook, stdout
        # IS the injected payload.
        _report = render_phase_report(time.monotonic())
        if _report:
            print(_report, file=sys.stderr)
        latency_ms = int((_time.monotonic() - t0) * 1000)
        try:
            out_bytes = _counter.out_bytes
        except Exception:
            out_bytes = None          # accounting never fails the command
        try:
            # No cwd, no walk: the row goes where `_root()` sends a cwd with no project
            # (`REFMATRIX_ROOT`, else the global store), marked with why.
            log_root = _root() if cwd is not None else _root_without_cwd()
            refused = False
            try:
                _store_mod.refuse_legacy_catalog(log_root)
            except _store_mod.LegacyCatalogError:
                # A refused legacy store is never written to, not even its `cli.log`
                # (S1 R5): the refusal line was this run's whole output.
                refused = True
            if not refused:
                _tel.log_cli_invocation(
                    log_root,
                    argv=argv,
                    cwd=cwd,
                    cwd_error=cwd_error,
                    exit_code=exit_code,
                    latency_ms=latency_ms,
                    error=error,
                    pid=pid,
                    out_bytes=out_bytes,
                    outcome=outcome,
                )
        except Exception:
            pass


if __name__ == "__main__":
    cli_entry()
