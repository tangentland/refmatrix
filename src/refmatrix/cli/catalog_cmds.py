"""`partition`, `replica`, `derive`, `repair-index`, `compact`, `compact-log`, `rebuild`, `checkpoint`, `dump-log`, `merge-verb-aliases`: `refmatrix.cli.catalog_cmds`, a member of the CLI package (task 29.5, ADR 0006).

Moved out of `cli.py` by `tools/split_module.py` from `tools/split_maps/cli.json`; never
hand-edited in the move. A core name is read late as `_cli.<name>`, so a test's patch on
`refmatrix.cli` reaches this code (ADR 0006 #late-core-list)."""
from __future__ import annotations

import time
import os
from pathlib import Path
import click
from rich.markup import escape as rich_escape
from rich.table import Table

from refmatrix import cli as _cli


def _say_degraded_read(exc: BaseException, *, op: str, root: Path) -> None:
    """Name WHY a read degrades to the lock-free replica, in the transport
    classifier's words (task 3.6 #2, ch-bsd plan-3 r9 #s-1, 2026-10-19).

    `derive log` / `derive status` said "daemon did not answer" for a refused
    socket too — a dead daemon described as a busy one. The read still
    degrades either way; only the note was wrong."""
    from refmatrix import verbs as _verbs
    c = _verbs.classify_transport_error(exc, op=op, root=root, timeout=5.0)
    click.echo(f"# rmx: {c}; reading the lock-free replica", err=True)


@_cli.main.command("merge-verb-aliases")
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

    root = _cli._root()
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
        s = _cli._store_rw()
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
                    _cli.console.print(f"[yellow]warn:[/] post-merge log snapshot "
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
    _cli.console.print(table)
    any_merged = any(r["merged"] for r in results)
    _cli.console.print(
        "[green]merged[/] — read snapshot refreshed"
        if any_merged else "[dim]nothing to merge (already canonical)[/]"
    )


@_cli.main.group()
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

    root = _cli._root()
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
        _cli.console.print(f"[green]dropped partition registration {name!r}[/]")
        return
    _cli.console.print(f"[yellow]{out.get('reason', 'not dropped')}[/]")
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
        roots = [_cli._root()]

    results = []
    for entry in skipped:
        results.append({"root": entry.get("root"), "store": entry.get("project"),
                        "skipped": entry.get("reason", "unknown")})
    for root in roots:
        if daemon_mod.ping(root):
            # A daemon busy with an ingest past the read bound answers from its
            # snapshot (bug-634, said on a line). One unreachable store must not
            # kill the fan-out — it is an error ROW, and the remaining stores are
            # still audited.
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
            _cli._say_busy(resp["result"], where=str(root))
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
                _cli.console.print(f"[yellow]… {out.get('store') or out['root']}: "
                              f"NOT audited — {out['skipped']}[/]")
                continue
            if out.get("error"):
                _cli.console.print(f"[red]✗ {out['root']}: {out['error']}[/]")
                continue
            mark = "[green]✓ canonical[/]" if out["shape"] == "canonical" else "[yellow]drift[/]"
            _cli.console.print(f"\n[bold]{out['store']}[/] {mark}  [dim]{out['root']}[/]")
            _cli.console.print(f"  expected: {', '.join(out['expected'])}")
            _cli.console.print(f"  found:    {', '.join(out['found']) or '(none)'}")
            for f in out["findings"]:
                colour = {"drift": "yellow", "warn": "red", "info": "dim"}[f["severity"]]
                _cli.console.print(f"  [{colour}]{f['severity']:5}[/] {f['kind']}: "
                              f"{f['name']} — {f['detail']}")
                _cli.console.print(f"        [dim]remedy: {f['remedy']}[/]")

    if any(o.get("error") or o.get("skipped") or o.get("shape") == "drift"
           for o in results):
        raise SystemExit(1)


@partition.command("list")
def partition_list():
    """List all partitions in the active refmatrix, marking the active one."""
    from refmatrix import daemon as daemon_mod
    root = _cli._root()
    active = _cli._resolve_partition()
    if daemon_mod.ping(root):
        resp = daemon_mod.call(root, "partition_list", {})
        if not resp.get("ok"):
            raise click.ClickException(resp.get("error", "daemon error"))
        _cli._say_busy(resp["result"])
        rows = resp["result"]["rows"]
    else:
        s = _cli._store()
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
    _cli.console.print(table)


@partition.command("add")
@click.argument("name")
@click.option("--kind", type=click.Choice(["repo", "canon", "agent-scratch"]),
              default="repo")
@click.option("--root-path", default=None, help="Optional source repo path.")
def partition_add(name: str, kind: str, root_path: str | None):
    """Register a partition explicitly. (Writes auto-create a partition by
    name too, so this is mostly for the 'canon' or 'agent-scratch' kinds.)"""
    from refmatrix import daemon as daemon_mod
    root = _cli._root()
    if daemon_mod.ping(root):
        resp = daemon_mod.call(root, "partition_add", {
            "name": name, "kind": kind, "root_path": root_path,
        }, timeout=30.0)
        if not resp.get("ok"):
            raise click.ClickException(resp.get("error", "daemon error"))
    else:
        import time as _time
        s = _cli._store()
        con = s._connect()
        con.execute(
            "INSERT OR IGNORE INTO partitions(name, kind, root_path, created_at) "
            "VALUES (?, ?, ?, ?)",
            (name, kind, root_path, _time.time()),
        )
        con.commit()
    _cli.console.print(f"[green]registered[/] partition={name} kind={kind}")


@partition.command("rename")
@click.argument("old")
@click.argument("new")
def partition_rename(old: str, new: str):
    """Rename partition OLD to NEW.

    Updates the catalog row and moves the partition's fragment + vector
    directories. Entity rows reference the partition by id, so their data is
    untouched. Restart any daemon bound to OLD afterwards."""
    from refmatrix import daemon as daemon_mod
    root = _cli._root()
    if daemon_mod.ping(root):
        resp = daemon_mod.call(root, "partition_rename", {
            "old": old, "new": new,
        }, timeout=60.0)
        if not resp.get("ok"):
            raise click.ClickException(resp.get("error", "daemon error"))
    else:
        s = _cli._store()
        try:
            s.rename_partition(old, new)
        except ValueError as e:
            raise click.ClickException(str(e))
        s.close()
    _cli.console.print(f"[green]renamed[/] partition {old} -> {new}")
    _cli.console.print(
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
    root = _cli._root()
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
        s = _cli._store()
        try:
            result = s.merge_partition(src, dst, dry_run=True)
        except ValueError as e:
            raise click.ClickException(str(e))

    _cli.console.print(
        f"[bold]partition merge preview:[/] {src} -> {dst}"
    )
    _cli.console.print(f"  entities to reparent: {result['entities_reparented']}")
    _cli.console.print(f"  entities to merge:    {result['entities_merged']}")
    _cli.console.print(f"  saved queries:        {result['saved_queries']}")
    _cli.console.print(f"  tracked files:        {result['tracked_files']}")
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
        _cli.console.print(f"[yellow]nothing to merge[/]")
        return
    if not yes and not click.confirm(
        f"Merge {src} into {dst} and drop {src}?", default=False,
    ):
        _cli.console.print("[yellow]aborted[/]")
        return

    s = _cli._store()
    try:
        result = s.merge_partition(src, dst, dry_run=False)
    except ValueError as e:
        raise click.ClickException(str(e))
    # Offline merge: merge_partition emits no log events; snapshot the log from the
    # post-merge catalog so replay stays faithful.
    try:
        s.dump_catalog_to_log()
    except Exception as e:
        _cli.console.print(f"[yellow]warn:[/] post-merge log snapshot failed: {e}")
    _cli.console.print(
        f"[green]merged[/] reparented={result['entities_reparented']} "
        f"merged={result['entities_merged']} "
        f"saved_queries={result['saved_queries']} "
        f"tracked_files={result['tracked_files']}"
    )
    # bug-105 r2 #s2-1: the merge re-homes fragment bits; its repair report reaches the operator.
    fr = result.get("fragments_repair")
    if fr:
        _cli.console.print(
            f"fragments repair: moved={fr['moved']} added_from_links={fr['added_from_links']} "
            f"dropped_dead={fr['dropped_dead']} "
            f"dropped_dead_concept={fr['dropped_dead_concept']} "
            f"links_skipped={fr['links_skipped']} "
            f"links_dead_concept={fr.get('links_dead_concept', 0)} "
            f"links_dead_entity={fr.get('links_dead_entity', 0)} "
            f"remapped={fr.get('remapped', 0)}")
        for d in fr.get("unread_dirs") or []:
            _cli.console.print(f"  [yellow]unread, left in place:[/] {d}")
        if fr.get("manifest"):
            _cli.console.print(f"  manifest: {fr['manifest']}")
    _cli.console.print(
        "[dim]offline merge done: start the daemon again (`rmx hub resume`, or "
        "`rmx daemon start`).[/]"
    )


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
    root = _cli._root()
    if daemon_mod.ping(root):
        try:
            resp = daemon_mod.call(root, "derive_history",
                                   {"pass_name": pass_name, "limit": limit},
                                   timeout=5.0, retries=0)
            if resp.get("ok"):
                _cli._say_busy(resp["result"])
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
    s = _cli._reader_store() or _cli._store()
    return s.derive_history(pass_name=pass_name, limit=limit)


@_cli.main.group("derive")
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
    # L528: the derive writes links, so a store-less dir other than the home dir is refused
    # here (`_memory_write_root`), not handed the global store by `_root()`.
    root = _cli._memory_write_root()
    try:
        res = _verbs.derive_denotes(
            root, partition=_cli._partition_override or os.environ.get("RMX_PARTITION") or None)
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
        _cli.console.print("no derive history yet — the first derive after 0.74.x "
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
        _cli.console.print(f"\n[bold]{name}[/]")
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
            _cli.console.print(head)
            counts = r.get("counts") or {}
            if "error" in counts:
                _cli.console.print(f"      [yellow]counts unavailable[/]: {counts['error']}")
            else:
                shown = ", ".join(
                    f"{k}={counts.get(k):,}" for k in _derive_count_keys(counts)
                    if isinstance(counts.get(k), int))
                _cli.console.print(f"      {shown}")
            delta = _derive_delta(counts, (prev or {}).get("counts") if prev else None)
            if delta is None:
                _cli.console.print("      [dim]first recorded derive — nothing to "
                              "compare against[/]")
            elif not delta:
                _cli.console.print("      [green]no change[/] from the previous derive")
            else:
                moved = ", ".join(
                    f"{k} {a:,}->{b:,} ({b - a:+,})" for k, (a, b) in delta.items())
                _cli.console.print(f"      [cyan]changed[/] {moved}")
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
        _cli.console.print(f"no derive history for `{pass_name}` yet")
        return
    if len(rows) < 2:
        _cli.console.print(f"`{pass_name}` has one recorded derive — nothing to "
                      f"compare against yet")
        return
    delta = _derive_delta(rows[0]["counts"], rows[1]["counts"])
    graph = {k: v for k, v in delta.items() if k not in _DERIVE_CACHE_KEYS}
    cache = {k: v for k, v in delta.items() if k in _DERIVE_CACHE_KEYS}
    if not graph:
        # Said out loud: an empty render reads as a broken command.
        _cli.console.print(f"[green]no change[/] — the last two `{pass_name}` "
                      f"derives produced identical graph counts")
    else:
        _cli.console.print(f"[bold]{pass_name}[/]: what the last derive changed")
        for k, (a, b) in graph.items():
            _cli.console.print(f"  {k:18} {a:>10,} -> {b:>10,}   ({b - a:+,})")
    if cache:
        # Not part of the verdict, and not swallowed either: a materialized
        # cache can move while the graph stands still (a first flush), and it
        # can also move because something went wrong.
        moved = ", ".join(f"{k} {a:,}->{b:,} ({b - a:+,})"
                          for k, (a, b) in cache.items())
        _cli.console.print(f"  [dim]materialized cache:[/] {moved}")


@derive_cmd.command("unstamp")
@click.argument("pass_name")
def derive_unstamp_cmd(pass_name):
    """Remove PASS's derive stamp from the `-p` partition.

    For a stamp that is WRONG, such as bug-098's `ingest`/`semantic` stamps
    written into a sessions partition no project ingest derives. The history
    of what ran is kept. Exits non-zero when there was nothing to remove or the
    partition does not exist."""
    from refmatrix import daemon as daemon_mod
    root = _cli._root()
    part = _cli._resolve_partition()
    args = {"pass_name": pass_name, "partition": part}
    if daemon_mod.ping(root):
        # retries=0: a WRITE (see `_stamp_derive_pass`).
        resp = daemon_mod.call(root, "derive_unstamp", args, timeout=30.0, retries=0)
        result = resp.get("result") if resp.get("ok") else {
            "ok": False, "error": resp.get("error", "daemon error")}
    else:
        from refmatrix.daemon import _op_derive_unstamp
        with _cli._inproc_daemon(root, _cli._store(write=True)) as d:
            result = _op_derive_unstamp(d, args)
    if not result or result.get("ok") is False:
        raise click.ClickException((result or {}).get("error", "unstamp failed"))
    if not result.get("removed"):
        raise click.ClickException(f"no `{pass_name}` stamp in {part}; nothing removed")
    _cli.console.print(f"removed the `{pass_name}` derive stamp from {part} "
                  f"(derive history kept)")


@derive_cmd.command("status")
@click.option("--json", "as_json", is_flag=True, help="Machine-readable.")
def derive_status_cmd(as_json):
    """Which code derived this partition, per pass, and on WHICH axis it is
    behind — version drift and a real code move are different questions."""
    import json as _json
    from refmatrix import daemon as daemon_mod
    root = _cli._root()
    st = None
    if daemon_mod.ping(root):
        try:
            resp = daemon_mod.call(root, "derive_status", {},
                                   timeout=5.0, retries=0)
            if resp.get("ok"):
                st = resp["result"]
                _cli._say_busy(st)
        except Exception as exc:    # noqa: BLE001 — named, then degraded
            _say_degraded_read(exc, op="derive_status", root=root)
    if st is None:
        s = _cli._reader_store() or _cli._store()
        st = s.derive_status()
    if as_json:
        click.echo(_json.dumps(st, indent=2, sort_keys=True, default=str))
        return
    running = st.get("running_version") or "?"
    _cli.console.print(f"running {running}")
    passes = st.get("passes") or []
    missing = st.get("missing_passes") or []
    if not passes:
        _cli.console.print("  [yellow]no pass has stamped this partition[/] — "
                      "whether the graph matches the running code is UNKNOWN; "
                      "re-derive to know")
        if missing:
            _cli.console.print(f"  expected here ({st.get('partition_kind')} "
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
        _cli.console.print(f"  {r['pass_name']:<10} v{r['version']:<8} {axis}{drift}")
        _cli.console.print(f"     covers: {mods}")
    # The passes that produced NOTHING to show above (task 15.4). Printed after
    # the rows, because a reader who sees three green lines and no fourth has
    # no way to know a fourth was expected — that absence is the whole finding.
    for name in missing:
        _cli.console.print(f"  [yellow]{name:<10} never stamped[/] — this "
                      f"{st.get('partition_kind')} partition is expected to "
                      f"run it; nothing is known about what it derived")
    if st.get("reason"):
        _cli.console.print(f"  {st['reason']}")


@_cli.main.command()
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

    root = _cli._root()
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
    _cli._refuse_tracked_catalog_open(root.resolve(), root.resolve() / src.name)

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
        _cli.console.print(f"[dim]exporting (was {before / 1024 / 1024:.1f} MB)…[/]")
        con = open_duckdb(src)
        con.execute(f"EXPORT DATABASE '{export_dir}' (FORMAT PARQUET)")
        con.close()

        _cli.console.print("[dim]importing into fresh catalog…[/]")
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
                    _cli.console.print(
                        f"  legacy pre-rotation catalog moved to "
                        f"{legacy_backup}"
                    )
                else:
                    legacy.unlink()

        _cli.console.print(
            f"[green]compacted[/] {before / 1024 / 1024:.1f} MB → "
            f"{after / 1024 / 1024:.1f} MB "
            f"({100 * (1 - after / before):.0f}% smaller)"
        )
        if keep_backup:
            _cli.console.print(f"  pre-compact backup: {backup}")
    finally:
        if daemon_was_up:
            from refmatrix import verbs_host  # noqa: F401 -- the verb host registers (ADR 0008)
            daemon_mod.spawn_daemon(root, partition=_cli._resolve_partition())


@_cli.main.command()
def checkpoint():
    """DuckDB CHECKPOINT: flush WAL and compact the catalog file. Run after
    big churn to shrink `.refmatrix/catalog.duckdb`."""
    from refmatrix import daemon as daemon_mod
    root = _cli._root()
    if not daemon_mod.ping(root):
        raise click.ClickException(
            "checkpoint requires a running daemon (only it holds the catalog open)"
        )
    resp = daemon_mod.call(root, "checkpoint", {}, timeout=120.0)
    if not resp.get("ok"):
        raise click.ClickException(f"daemon checkpoint failed: {resp.get('error')}")
    _cli.console.print("[green]checkpointed[/]")


@_cli.main.group()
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
    root = _cli._root()
    if not daemon_mod.ping(root):
        raise click.ClickException(
            "daemon not running — replica is daemon-managed"
        )
    resp = daemon_mod.call(root, "replica_status", {}, timeout=10.0)
    if not resp.get("ok"):
        raise click.ClickException(resp.get("error", "daemon error"))
    r = resp["result"]
    if not r.get("enabled"):
        _cli.console.print(
            f"[yellow]replica disabled[/] ({r.get('reason') or 'no reason given'})")
        return
    _cli.console.print(f"[bold]writer slot:[/] {r['writer_slot']}  "
                  f"-> {r['writer_path']}")
    _cli.console.print(f"[bold]reader slot:[/] {r['reader_slot']}  "
                  f"-> {r['reader_path']}")
    _cli.console.print(
        f"[bold]A:[/] exists={r['a_exists']} "
        f"size={r['a_size']:,}    "
        f"[bold]B:[/] exists={r['b_exists']} "
        f"size={r['b_size']:,}"
    )
    _cli.console.print(
        f"[bold]refresh thread:[/] "
        f"{'[green]running[/]' if r['refresh_thread'] else '[red]stopped[/]'}"
    )
    last = r.get("last")
    if last:
        _cli.console.print(
            f"[bold]last refresh:[/] {last.get('refreshed_at', '?')} "
            f"({last.get('elapsed_ms', '?')} ms, "
            f"ok={last.get('ok', False)})"
        )
        if last.get("error"):
            _cli.console.print(f"[red]error:[/] {last['error']}")
    else:
        _cli.console.print("[dim]no refresh recorded yet[/]")


@replica.command("refresh")
def replica_refresh():
    """Force an immediate catch-up + slot swap. Returns size + latency."""
    from refmatrix import daemon as daemon_mod
    root = _cli._root()
    if not daemon_mod.ping(root):
        raise click.ClickException(
            "daemon not running — replica is daemon-managed"
        )
    resp = daemon_mod.call(root, "replica_refresh", {}, timeout=120.0)
    if not resp.get("ok"):
        raise click.ClickException(resp.get("error", "daemon error"))
    r = resp["result"]
    if not r.get("enabled"):
        _cli.console.print(
            f"[yellow]replica disabled[/] ({r.get('reason') or 'no reason given'})")
        return
    if not r.get("ok"):
        raise click.ClickException(f"replica refresh failed: {r.get('error')}")
    mode = r.get("mode", "delta")
    applied = r.get("applied", 0)
    size = r.get("size_bytes")
    size_str = f", size={size:,} bytes" if size else ""
    _cli.console.print(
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
    root = _cli._root()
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
        _cli.console.print(
            f"[yellow]replica disabled[/] ({report.get('reason') or 'no reason given'})")
        return
    drift = report.get("drift_detected")
    color = "red" if drift else "green"
    _cli.console.print(f"[{color}]drift_detected:[/] {drift}")
    a = report["a_counts"]
    b = report["b_counts"]
    _cli.console.print("\n[bold]Per-table row counts:[/]")
    for t in a:
        delta = b[t] - a[t]
        marker = "" if delta == 0 else f"  [yellow]Δ {delta:+d}[/]"
        _cli.console.print(f"  {t:18s}  A={a[t]:>8}  B={b[t]:>8}{marker}")
    e = report["entities"]
    _cli.console.print("\n[bold]Entity drift:[/]")
    _cli.console.print(f"  A-only ids:                  {e['a_only_ids']}")
    _cli.console.print(f"  B-only ids:                  {e['b_only_ids']}")
    _cli.console.print(f"  same-id, payload differs:    {e['same_id_diff_payload']}")
    _cli.console.print(f"  (p,k,n) collisions (id≠):    {e['pkn_collisions_different_ids']}")
    mc = report["memory_content"]
    _cli.console.print("\n[bold]memory_content drift:[/]")
    _cli.console.print(f"  A-only entity_ids:           {mc['a_only_entity_ids']}")
    _cli.console.print(f"  B-only entity_ids:           {mc['b_only_entity_ids']}")
    if drift:
        _cli.console.print("\n[dim]Run `rmx replica merge --dry-run` to preview "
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
    root = _cli._root()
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
        _cli.console.print(
            f"[yellow]replica disabled[/] ({report.get('reason') or 'no reason given'})")
        return
    if report.get("refused"):
        # 0930-B2 (L525): refused while a cooperative ingest runs; the line names the job and
        # says to retry when it ends. Nothing was touched, so it is not "merge failed".
        raise click.ClickException(str(report.get("error")))
    if not report.get("ok"):
        raise click.ClickException(f"merge failed: {report.get('error')}")

    if as_json:
        click.echo(_json.dumps(report, indent=2))
        if report.get("vector_delete_error"):
            raise click.ClickException(f"replica merge: {report['vector_delete_error']}")
        return

    elapsed = report.get("elapsed_ms_total", report.get("elapsed_ms", 0))
    head = "DRY-RUN" if report.get("dry_run") else "MERGED"
    _cli.console.print(f"\n[bold green]{head}[/] in {elapsed} ms")

    a, b, m = report["a_counts"], report["b_counts"], report["merged_counts"]
    _cli.console.print("\n[bold]Per-table counts (A / B → merged):[/]")
    for t in a:
        delta_a = m[t] - a[t]
        delta_b = m[t] - b[t]
        _cli.console.print(
            f"  {t:18s}  {a[t]:>8} / {b[t]:>8} → {m[t]:>8}  "
            f"(Δa {delta_a:+d}, Δb {delta_b:+d})"
        )
    rm = report["remap"]
    _cli.console.print(
        f"\n[bold]Remap:[/] A-loser={rm['a_loser_count']} "
        f"B-loser={rm['b_loser_count']} "
        f"edge_cases={rm['fresh_alloc_edge_cases']}"
    )
    if report.get("re_embed"):
        _cli.console.print(f"[yellow]{rich_escape(report['re_embed'])}[/]")
    if report.get("vector_delete_error"):
        # Loud (exit non-zero), after the summary: the merge itself DID land.
        raise click.ClickException(f"replica merge: {report['vector_delete_error']}")
    if not report.get("dry_run"):
        _cli.console.print(
            f"\n[bold]writer:[/] slot {report['writer_slot']}, "
            f"log_end_offset={report['log_end_offset']:,}"
        )
        if report.get("target_size_bytes"):
            _cli.console.print(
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
    root = _cli._root()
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


@_cli.main.command("repair-index")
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
    root = _cli._root()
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
            s = _cli._store_rw()
            try:
                rep = s.repair_fragments(dry_run=dry_run, manifest_dir=root / "backups")
            finally:
                s.close()
        mode = "dry run — nothing changed" if rep["dry_run"] else "applied"
        _cli.console.print(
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
            _cli.console.print(f"  [yellow]unread, left in place:[/] {d}")
        if rep.get("manifest"):
            _cli.console.print(f"  manifest: {rep['manifest']}")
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
            s = _cli._store_rw()
            try:
                rep = s.rebuild_entities_indexes()
            except RepairAbort as e:
                raise click.ClickException(f"repair aborted: {e}")
            finally:
                s.close()
            daemon_mod.repair_marker_path(root).unlink(missing_ok=True)
        _cli.console.print(
            f"[green]rebuilt entities[/] rows={rep.get('rows')} "
            f"indexes={rep.get('indexes')} constraints={', '.join(rep.get('constraints', []))}")
        return
    daemon_was_up = daemon_mod.ping(root)
    if daemon_was_up:
        _cli.console.print("[yellow]stopping daemon...[/]")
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
    s = _cli._store()
    r = s.repair_entity_links_index()
    s.close()
    _cli.console.print(
        f"[green]repaired[/] idx_entity_links_lk_concept "
        f"(rows={r.get('row_count', '?')})"
    )
    if daemon_was_up:
        _cli.console.print("[yellow]restarting daemon...[/]")
        from refmatrix import verbs_host  # noqa: F401 -- the verb host registers (ADR 0008)
        pid = daemon_mod.spawn_daemon(root)
        _cli.console.print(f"[green]daemon up pid={pid}[/]")


@_cli.main.command("dump-log")
def dump_log():
    """Snapshot the catalog into .refmatrix/facts.log (overwrites existing).

    The log is a name-keyed JSONL stream that's safe to commit and merge
    across branches. Run once to bootstrap an existing repo, then commit
    facts.log with `git add -f`: the store dir ignores itself (bug-261)."""
    s = _cli._store()
    counts = s.dump_catalog_to_log()
    _cli.console.print(f"[green]wrote[/] {s.log_path}")
    for k, v in counts.items():
        _cli.console.print(f"  {k}: {v}")


@_cli.main.command("compact-log")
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
    root = _cli._root()
    if daemon_mod.ping(root):
        r = daemon_mod.call(root, "compact_factslog", {"force": force},
                            timeout=180.0)
        if not r.get("ok"):
            raise click.ClickException(r.get("error", "compact failed"))
        res = r["result"]
    else:
        s = _cli._store()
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
        _cli.console.print(
            f"[green]compacted[/] facts.log "
            f"{old/1024/1024:.1f}MB -> {new/1024/1024:.1f}MB ([cyan]{pct:.0f}%[/] smaller)"
        )
    else:
        _cli.console.print(
            f"[yellow]skipped[/] ({res.get('skipped')}): "
            f"size={res.get('size', 0)/1024/1024:.1f}MB "
            f"threshold={res.get('threshold', 0)/1024/1024:.0f}MB "
            f"— use --force to compact anyway"
        )


@_cli.main.command("rebuild")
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
    s = _cli._store()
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
    _cli.console.print("[green]rebuilt[/]")
    for k, v in result.items():
        _cli.console.print(f"  {k}: {v}")
