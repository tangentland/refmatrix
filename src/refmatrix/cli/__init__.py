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


def _say_busy(result, *, where: "str | None" = None) -> None:
    """Print a daemon reply's `busy` line on stderr (bug-634, bsd-634 S1): a read the daemon
    answered from its read snapshot because the writer was busy past its bound says so, and
    a renderer that dropped it let a lagging answer read as the writer's. Stderr, as every
    `# rmx:` note: stdout stays the answer (a pipe, `--json`)."""
    busy = result.get("busy") if isinstance(result, dict) else None
    if busy:
        click.echo(f"# rmx: {where + ': ' if where else ''}{busy}", err=True)


def _root() -> Path:
    """Resolve the active store root.

    REFMATRIX_ROOT env wins. Else `discovery.resolve_root` from the cwd: a
    `~/.claude/projects/<slug>/` cwd's project store, else the nearest project
    `.refmatrix` at or above it, else the user-level GLOBAL store (`~/.refmatrix`)
    rather than auto-creating a junk `cwd/.refmatrix` — store creation is
    explicit (`rmx init`) only. The walk lives in `discovery` so the instruction
    dispatcher's `where: user-store` judges a call's store with the same resolver
    (bug-389, 2026-11-29: a subagent's `rmx sync` from a clone writes the global
    store); `where: store` does not use it yet (bug-395).

    A memory write's explicit `--global` (`_memory_write_root(to_global=True)`) wins over
    both: every helper the command reaches then resolves the global store."""
    if _global_write:
        from refmatrix.taxonomy import user_home
        return user_home()
    env = os.environ.get("REFMATRIX_ROOT")
    if env:
        return Path(env)
    from refmatrix import discovery
    return discovery.resolve_root(_cwd().resolve())


# Set by `_memory_write_root(to_global=True)` (a memory write's `--global`), reset by main()'s
# callback on every invocation; read by `_root()`.
_global_write: bool = False


def _memory_write_root(*, to_global: bool = False, sources: "tuple | list" = ()) -> Path:
    """THE store of a CLI memory write (bug-584, ruling L516, 2026-12-06): every command that
    writes memory rows resolves its store here, never with a bare `_root()`, so the refusal
    is one check (`discovery.refuse_storeless_memory_write`) on every path: `memory add`,
    `ingest-gmd --as-memory` (sync, `--detach`, `--progress`, `--prestage`), `memory
    sync-disk`, `save-state` (with `--precompact`; its promote and bridge), `focus summarize
    --promote`, `session ingest`, and (L519, fix-584 A1) `memory forget`, `bulk-forget`,
    `link`, `retag`, `reclassify`, `dedup` (all through `memory_cmds._memory_write`), `memory
    compile --apply`, `memory brief --save` and `focus change-subject`; (bsd-0930 B3, bug-597,
    L525) `forget` (not `--dry-run`), `protect`, `unprotect`, `noise` and `unnoise`, refused
    before any preview or prompt; (L528) the graph writes: `rmx_matrix`'s write commands
    (`add-concept`, `add-entity`, `add-linkage-type`, `link`, `unlink`, `save-query`, through
    `_matrix_verb`), `canon link` and `derive denotes`.

    The guard keys on the resource, not on a list of commands:
    `tests/test_global_memory.py::test_every_memory_write_command_resolves_through_the_one_resolver`
    fails a command that reaches a memory-write sink and never this resolver, where the verb
    sinks derive from `verbs.VERBS[...].writes` less the reviewed exempt table, and
    `::test_every_write_verb_is_refused_storeless_or_exempt` fails a write verb or action that
    `verbs.writes_memory` does not refuse and the table does not exempt. A call whose action is
    not a literal read action (a variable, or `**kw` forwarded) is a sink (A2), so a helper
    that forwards its caller's action (`_matrix_verb`, `_canon_verb`, `focus_cmds._focus_verb`)
    must take this resolver for a write. Its residual: the CLI's own funnels (`_SINK_NAMES`)
    stay a hand list. `rmx verb run` and the MCP server's cwd fallback make the same check
    through `verbs.refuse_storeless_verb_write`.

    `to_global` (the command's `--global`) is the explicit route: the global store, and
    `_root()` answers it for the rest of the command. Otherwise a directory with no project
    store gets one `Error: no store here: run rmx init, or pass --global` line and exit 1,
    before the command writes anything (A2: a command with no `--global` flag says `... or run
    it from your home dir to act on the global store` instead, read from the click context); the home dir and its own memory dir (`sources`, the
    memory dirs the write reads from) still reach the global store. Before this, `_root()`'s
    global fallback took the write: 211 of the global store's 232 memory rows came from other
    projects' memory dirs (leak audit L1), and `--scope both` recall served them everywhere."""
    global _global_write
    if to_global:
        _global_write = True
        return _root()
    from refmatrix import discovery
    ctx = click.get_current_context(silent=True)
    has_global = ctx is not None and any("--global" in getattr(p, "opts", ())
                                         for p in ctx.command.params)
    try:
        discovery.refuse_storeless_memory_write(_cwd().resolve(), sources,
                                                global_flag=has_global)
    except discovery.StorelessMemoryWrite as exc:
        raise click.ClickException(str(exc)) from exc
    return _root()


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


def _active_slot_path(root: "Path | None" = None) -> Path | None:
    """Resolve `<root>/catalog.<active>.duckdb` per the `active` marker, or
    None if no rotation has bootstrapped. Reading the marker is cheap and
    avoids opening a stale legacy `catalog.duckdb`. `root` defaults to `_root()`."""
    root = root if root is not None else _root()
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


def _store_rw(root: "Path | None" = None) -> Store:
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
    which is why the line says "open", not "write".

    `root` (task 26.5 AC-1, r2 m8): the store a caller NAMED (the memory bridge of a save-state
    or an organise for another store); its partition is that store's own resolution, never
    the cwd's. None keeps `_root()`."""
    if root is None:
        s = Store(_root(), partition=_resolve_partition())
    else:
        from refmatrix import discovery as _discovery
        s = Store(root, partition=_discovery.resolve_partition(
            root, override=_partition_override))
    slot_path = _active_slot_path(s.root)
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


def _say_gmd_report(result) -> None:
    """Put the GMD pass's whole `IngestStats.report()` on the caller's terminal: `rmx sync` and
    `rmx ingest`, daemon or in-process leg, read it from the result's `gmd_report` (bsd-350
    B1, 2026-12-08). The routes used to copy chosen counters, so `commit_unresolved` and 13
    other counters reached neither; `report()` is now the one text, and a counter it prints
    reaches both routes (`test_every_report_counter_reaches_every_route`)."""
    if not isinstance(result, dict):
        return
    # `_say_anchors_removed` prints the anchors_removed lines on every route (the foreground
    # watcher too); the report holds the same lines, so they are left to it, never twice.
    from refmatrix.ingest_gmd import anchors_removed_lines
    names = list(result.get("anchors_removed_names") or [])
    said = set(anchors_removed_lines(int(result.get("anchors_removed") or len(names)), names))
    for line in str(result.get("gmd_report") or "").splitlines():
        if line not in said:
            console.print(line, markup=False, highlight=False, soft_wrap=True)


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
    global _partition_override, _global_write
    _partition_override = partition
    _global_write = False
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


# The label a read surface prints when its ring is the newest one on disk, not a resolved
# session (task 21.1 R9: the `read` tail).
# One string, owned by the recall-state renderer (`handoff.recall_state_blocks`, task 25.1).
from refmatrix.handoff import NEWEST_RING_LABEL as _NEWEST_RING_LABEL  # noqa: E402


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


import re as _re_mod
# A git MILESTONE (bug-318): the definition and the walk live in `refmatrix.stm_capture` with the
# body of `rmx focus hook` (task 24.2a R3): one copy for this command and the capture verb.
from refmatrix.stm_capture import (  # noqa: E402
    GIT_MILESTONE_VERBS as _GIT_MILESTONE_VERBS, git_milestone_calls as _git_milestone_calls,
)


def _git_milestone_subcmd(cmd: str) -> str | None:
    c = _git_milestone_calls(cmd)
    return c[0][0] if c else None


def _tool_output_text(resp) -> str:
    """Flatten a PostToolUse tool_response to text (Bash → stdout+stderr)."""
    if isinstance(resp, dict):
        return ((resp.get("stdout") or "") + "\n"
                + (resp.get("stderr") or "")).strip()
    if isinstance(resp, str):
        return resp.strip()
    return ""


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


# ---- canon (cross-codebase concept matching) -----------------------------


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


def _matrix_verb(**kw) -> dict:
    """One `rmx_matrix` call for a matrix-edit command (task 3.7 #fam-matrix-edit, C2),
    with the CLI's `-p` partition. A write action takes its store through
    `_memory_write_root` (L528: a graph write from a store-less dir other than the home dir is
    refused like a memory write; before, `_root()` handed it the global store)."""
    from refmatrix import verbs as _verbs
    root = _memory_write_root() if _verbs.writes_memory("rmx_matrix", kw) else _root()
    try:
        return _verbs.matrix(root, partition=_resolve_partition(), **kw)
    except _verbs.VerbError as e:
        raise click.ClickException(str(e)) from e


# ---- protected / noise flag CRUD + forget ---------------------------------


# ---- linkage types --------------------------------------------------------


# ---- linking --------------------------------------------------------------


# ---- query ----------------------------------------------------------------


def _graph_verb(**kw) -> dict:
    """One `rmx_graph` call for a graph-read command (task 3.7 #fam-graph-read, C2): the
    command parses options, CALLS the verb with the CLI's `-p` partition, renders the
    dict. Busy / refused / absent-and-unreadable are ClickExceptions with the verb's words."""
    from refmatrix import verbs as _verbs
    try:
        return _verbs.graph(_root(), partition=_resolve_partition(), **kw)
    except _verbs.VerbError as e:
        raise click.ClickException(str(e)) from e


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
            _say_busy(resp.get("result"))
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


# ---- derive: what built this graph, and what each derive changed ----------


# ---- the learning toggle --------------------------------------------------


# ---- saved queries --------------------------------------------------------


# ---- stats / export -------------------------------------------------------


# ---- ingestion ------------------------------------------------------------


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
        except (SystemExit, click.exceptions.Exit) as e:
            # A pass that ends in an exit code (`raise SystemExit(1)`, `ctx.exit(n)`) failed
            # with it; exit 0 is a pass that finished early.
            code = getattr(e, "exit_code", getattr(e, "code", 0))
            if code in (0, None):
                results.append((label, True, ""))
            else:
                console.print(f"[red]  {label} failed:[/] exit {code}")
                results.append((label, False, f"exit {code}"))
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

    # A failed step fails the command (bug-096): it printed the ✗ lines and exited 0, so a
    # fleet loop read every store as done. After the coverage lines, so the run still says
    # everything it knows; each failed step is named on stderr.
    failed = [(label, detail) for label, good, detail in results if not good]
    if failed:
        raise click.ClickException(
            f"reingest: {len(failed)} of {len(results)} step(s) failed: " + "; ".join(
                f"{label}" + (f" ({' '.join(str(detail).split())})" if detail else "")
                for label, detail in failed))


# ---- incremental sync -----------------------------------------------------


# ---- weighted ranking -----------------------------------------------------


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
    of `stm.HOOK_PROMPT_KEYS` the envelope carries; a harness delivery (an agent's
    report, a task notification, a cross-session message: `stm.is_agent_message`,
    bug-475, bsd-0904 S1) resolves to '' so no verb searches it.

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
    if env.is_agent_message:
        # bug-475 / bsd-0904 S1: a harness delivery is not the user's prompt: nothing to
        # search or inject.
        return "", env.envelope
    return env.prompt.strip(), env.envelope


# ---- hook installation ----------------------------------------------------


# ---- index repair ---------------------------------------------------------


# ---- cli invocation log ---------------------------------------------------


# ---- unified log access --------------------------------------------------


# ---- merge-friendly fact log ---------------------------------------------


def _ingest_gmd_sync(resolved: list[Path], *, as_memory: bool,
                     memory_mtype: str = "curated", verbose: bool = False,
                     partition: str | None = None, with_stats: bool = False,
                     root: "Path | None" = None,
                     marker_roots: "list[Path] | None" = None):
    """Run `ingest-gmd` synchronously over `resolved` and return the report
    string. Daemon-up: one `ingest_gmd` RPC (honors `partition` so
    `--as-memory` rows land in the caller's memory partition, not the
    daemon's bound one). Daemon-down: in-process with the same partition
    routing. Shared by the `ingest-gmd` command and the save-state memory
    bridge (`_sync_memory_dir`).

    `root` (task 26.5 AC-1): the store to write, when the caller named one; None keeps
    `_root()`, so every caller from before the keyword is unchanged. `marker_roots` (AC-7,
    bug-213): the memdirs the targets belong to (`memory_layout.memdir_of`), so a file or
    subdir target is judged against its memdir; None keeps the targets."""
    from refmatrix import daemon as daemon_mod
    from refmatrix import verbs as _verbs
    from refmatrix.ingest_gmd import (collect_gmd_files, ingest_gmd_paths,
                                      render_memory_skip_line)

    root = root if root is not None else _root()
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
            **({"marker_roots": [str(p) for p in marker_roots]} if marker_roots else {}),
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
    s = _store_rw(root)
    try:
        return _ingest_gmd_in_process(s, root, resolved, as_memory=as_memory,
                                      memory_mtype=memory_mtype, verbose=verbose,
                                      partition=partition, with_stats=with_stats,
                                      marker_roots=marker_roots)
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
                           with_stats: bool, marker_roots: "list[Path] | None" = None):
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
            marker_roots=marker_roots or resolved,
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
        # 19.4 R2's daemon-down twin (task 26.6): same helper, same marker gate. The index
        # renders from the graph of THIS process's store, read after the batch's last write
        # through the daemon's own reader (`_bridge_index_graph`, writer store under its lock),
        # never the last snapshot: a memory superseded this batch would keep its line, under
        # a dated note (bug-421, bsd-267 B3).
        from refmatrix.daemon import _bridge_index_graph
        from refmatrix.ingest_gmd import (regenerate_memory_index_reported,
                                          render_memory_index_line)
        with _inproc_daemon(root, s) as d:
            emb = drain_memory_vectors(lambda a: _op_embed(d, a),
                                       partition=partition)
            memory_only = d.memory_only
            index = regenerate_memory_index_reported(
                root, files, memory_only=memory_only,
                read_graph=lambda: _bridge_index_graph(d, partition))
        for line in (render_memory_embed_line(emb), render_memory_index_line(index)):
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


def _sync_memory_dir(memdir: Path, root: "Path | None" = None) -> dict:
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
    save-state.

    `root` (task 26.5 AC-1, r2 m8, Q317): the store to bridge into. An MCP save-state for
    store B from a process whose store is A passed none, so the bridge wrote A; save-state and
    `rmx memory organise` now pass theirs, and the partition is that store's memory partition.
    None keeps `_root()` for every caller from before the keyword."""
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
    try:
        partition = _bridge_partition(root)
    except Exception as e:  # noqa: BLE001 — reported, not hidden
        out["error"] = f"memory partition of {root or _root()}: {type(e).__name__}: {e}"
        return out
    out["partition"] = partition
    try:
        rep, stats = _ingest_gmd_sync(
            [memdir.resolve()], as_memory=True, partition=partition, with_stats=True,
            root=root,
        )
        out["report"] = rep
        _bridge_stats(out, stats)
    except click.ClickException as e:
        if "ingest already active" not in str(e):
            out["error"] = f"{type(e).__name__}: {e}"
        else:
            _bridge_wait_for_active_job(memdir, partition, str(e), out, root=root)
    except Exception as e:  # noqa: BLE001 — reported, not hidden
        out["error"] = f"{type(e).__name__}: {e}"
    return out


def _bridge_partition(root: "Path | None") -> str:
    """The memory bridge's partition: an explicit `-p` / `RMX_PARTITION` wins; else the memory
    partition of the bridged store (`root` when the caller named one, task 26.5 AC-1)."""
    if not _partition_override and not os.environ.get("RMX_PARTITION"):
        return _memory_partition_default(root=root)
    if root is None:
        return _resolve_partition()
    from refmatrix import discovery as _discovery
    return _discovery.resolve_partition(root, override=_partition_override)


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


def _bridge_wait_for_active_job(memdir: Path, partition: str, err: str, out: dict, *,
                                root: "Path | None" = None) -> None:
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
    root = root if root is not None else _root()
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
                                      partition=partition, with_stats=True, root=root)
        out["report"] = rep
        _bridge_stats(out, stats)
    except Exception as e:  # noqa: BLE001
        out["error"] = f"{type(e).__name__}: {e}"


# ---- dense / Lance --------------------------------------------------------


_DEFAULT_EMBED_KINDS = ("code", "doc", "concept", "memory")
_VALID_EMBED_KINDS = frozenset(_DEFAULT_EMBED_KINDS)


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
            _say_busy(resp["result"])
            return resp["result"]
    s = _reader_store() or _store()
    with s.with_partition(partition):
        return s.derive_status()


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


# Canonical in `store.py` (task 15.4): `derive_status` classifies a partition
# by these prefixes and cannot import the CLI. Re-exported here because the
# name is CLI vocabulary and `tests/test_session_cli.py` imports it.
MEMORY_PARTITION_PREFIX = _store_mod.MEMORY_PARTITION_PREFIX


def _memory_partition_default(*, timeout: float = 10.0, root: "Path | None" = None) -> str:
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
    partition for THIS command only (nothing is cached).

    `root` (task 26.5 AC-1): the store a caller named (the memory bridge of a save-state or an
    organise for another store); None is the active CLI invocation's `_root()`."""
    from refmatrix import verbs as _verbs
    from refmatrix.store import default_partition_name
    if root is None:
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


def _parse_duration(text: str) -> float:
    """Parse `30m`, `1h`, `7d`, `2w` (or bare seconds) → seconds. The parser
    lives in verbs (the MCP tool accepts the same spellings); this wrapper
    only translates the error into click's."""
    from refmatrix.verbs import VerbError, parse_duration
    try:
        return parse_duration(text)
    except VerbError as e:
        raise click.BadParameter(str(e)) from e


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


# ---- save-state / recall-state: session handoff (core in handoff.py) -------


# --- session-index retrieval (Phase C) ------------------------------------


# --- session-index launchd backfill (Phase D) -----------------------------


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


# ---- CF2 (0930-CF1, task-cf2 D2, D3): the runtime manifest and the apply-time miss lines ----
# In the core so `version`, `install-hooks`, `rules fire` (admin_cmds) and `init` (ingest_cmds)
# read them late as `_cli.<name>` (ADR 0006: a member never imports a sibling).

def cli_manifest() -> dict:
    """What this runtime's command tree serves (CF2, 0930-CF1, task-cf2 D2): `{version,
    import_path, commands: {"<path>": {"options": {"<form>": {"value": bool, "choices": [..] |
    None}}, "args": [[..] | None, ...], "passthrough": bool}}}`, one entry per command path of
    `cli.main` (the root is `""`; groups and hidden commands included).

    `options` holds every `opts` and `secondary_opts` form of each `click.Option`, the help
    option's included (read through a context, so an inherited `help_option_names` counts);
    `args` the choices of each `click.Choice` argument in order, None for any other, ending at
    a `nargs=-1` argument; `passthrough` is true when the command's context settings set
    `ignore_unknown_options` or `allow_extra_args` (`rmx grep`, `cctree`). Built by walking the
    live tree, so a runtime that dropped a command, an option or a choice answers without it:
    `capabilities` reads it as data and never imports the CLI (ADR 0006)."""
    import refmatrix

    commands: "dict[str, dict]" = {}

    def walk(cmd: click.Command, path: "list[str]", parent: "click.Context | None") -> None:
        ctx = click.Context(cmd, info_name=path[-1] if path else "rmx", parent=parent,
                            **(cmd.context_settings or {}))
        options: "dict[str, dict]" = {}
        args: list = []
        args_open = True
        for p in cmd.get_params(ctx):
            choices = (sorted(str(c) for c in p.type.choices)
                       if isinstance(p.type, click.Choice) else None)
            if isinstance(p, click.Option):
                takes = not (p.is_flag or p.count)
                for form in list(p.opts) + list(p.secondary_opts):
                    options[form] = {"value": takes, "choices": choices}
            elif isinstance(p, click.Argument) and args_open:
                if p.nargs == -1:
                    args_open = False
                    continue
                args.extend([choices] * max(int(p.nargs), 1))
        st = cmd.context_settings or {}
        commands[" ".join(path)] = {
            "options": options, "args": args,
            "passthrough": bool(st.get("ignore_unknown_options") or st.get("allow_extra_args"))}
        if isinstance(cmd, click.Group):
            for name, sub in sorted(cmd.commands.items()):
                walk(sub, path + [name], ctx)

    walk(main, [], None)
    return {"version": refmatrix.__version__,
            "import_path": str(Path(refmatrix.__file__).resolve().parent),
            "commands": commands}


def say_runtime_misses(project_root: Path) -> None:
    """CF2 (task-cf2 D3, Q-a): after an `--apply` (or `rmx init`) wrote the config, say each
    capability its runtime lacks (the hook PATH's `rmx`, the session's mod, the bodies it
    wrote), and a runtime that cannot say, then exit 0 as before: the write stands, and a
    deploy that has them closes the window (D4 says it once to the sessions in it)."""
    from rich.markup import escape
    from refmatrix import capabilities
    leg = capabilities.runtime_leg(project_root, own=cli_manifest)
    for line in leg.lines + leg.problems:
        console.print(escape(line), soft_wrap=True)


# ---- members: generated by tools/split_module.py from tools/split_maps/cli.json ----
from refmatrix.cli import learn_cmds  # noqa: E402,F401
from refmatrix.cli import removal_cmds  # noqa: E402,F401
from refmatrix.cli import graph_cmds  # noqa: E402,F401
from refmatrix.cli import scan_cmds  # noqa: E402,F401
from refmatrix.cli import vectors_cmds  # noqa: E402,F401
from refmatrix.cli import admin_cmds  # noqa: E402,F401
from refmatrix.cli import search_cmds  # noqa: E402,F401
from refmatrix.cli import state_cmds  # noqa: E402,F401
from refmatrix.cli import session_cmds  # noqa: E402,F401
from refmatrix.cli import query_cmds  # noqa: E402,F401
from refmatrix.cli import hub_cmds  # noqa: E402,F401
from refmatrix.cli import focus_cmds  # noqa: E402,F401
from refmatrix.cli import ingest_cmds  # noqa: E402,F401
from refmatrix.cli import catalog_cmds  # noqa: E402,F401
from refmatrix.cli import daemon_cmds  # noqa: E402,F401
from refmatrix.cli import grep_cmds  # noqa: E402,F401
from refmatrix.cli import memory_cmds  # noqa: E402,F401
from refmatrix.cli import verb_cmds  # noqa: E402,F401
from refmatrix.cli import mod_cmds  # noqa: E402,F401
from refmatrix.cli import section_cmds  # noqa: E402,F401
from refmatrix.cli.vectors_cmds import (  # noqa: E402,F401
    _degraded_embed_line, _embed_batch_verdict, embed_cmd,
)
from refmatrix.cli.search_cmds import _maybe_learn_grep_backstop  # noqa: E402,F401
from refmatrix.cli.state_cmds import recall_state  # noqa: E402,F401
from refmatrix.cli.session_cmds import (  # noqa: E402,F401
    _encode_claude_project_dir, session_ingest_cmd,
)
from refmatrix.cli.hub_cmds import render_worker_split  # noqa: E402,F401
from refmatrix.cli.focus_cmds import (  # noqa: E402,F401
    _file_under_active_subject, _is_ambient_prompt, _last_assistant_text, _stm,
)
from refmatrix.cli.ingest_cmds import (  # noqa: E402,F401
    BridgeStartRefused, ingest, ingest_gmd, start_bridge_job, sync,
)
from refmatrix.cli.daemon_cmds import (  # noqa: E402,F401
    daemon, render_derive_warning, render_memory_compile_warning,
)
from refmatrix.cli.grep_cmds import (  # noqa: E402,F401
    _filter_rows_by_paths, _grep_bare_flags, _grep_rg_fallback, _grep_run, _grep_stdin,
    _index_may_answer, _is_stdin_piped, _parse_grep_flags, _render_grep_rows, _split_grep_argv,
    argv_count_rows, argv_order_index, argv_rank, order_triples_by_argv,
)
from refmatrix.cli.memory_cmds import _memory_write, _merge_scope, memory_recall  # noqa: E402,F401
# ---- end of generated members ----
