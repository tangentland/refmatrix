"""`query`, `describe`, `neighbors`, `top`, `co-occur`, `stats`, `info`, `list`, `run`, `save-query`, `primer`, `tools-primer`, `pagerank`: `refmatrix.cli.query_cmds`, a member of the CLI package (task 29.5, ADR 0006).

Moved out of `cli.py` by `tools/split_module.py` from `tools/split_maps/cli.json`; never
hand-edited in the move. A core name is read late as `_cli.<name>`, so a test's patch on
`refmatrix.cli` reaches this code (ADR 0006 #late-core-list)."""
from __future__ import annotations

import json
from pathlib import Path
import click
from rich.markup import escape as rich_escape
from rich.table import Table
from refmatrix.query import QueryEngine
from refmatrix.store import Store
from refmatrix.telemetry import log_query

from refmatrix import cli as _cli


@_cli.main.command()
def info():
    """Print the active refmatrix version, root, and partition."""
    from refmatrix import __version__
    _cli.console.print(f"version:   {__version__}")
    _cli.console.print(f"root:      {_cli._root()}")
    _cli.console.print(f"partition: {_cli._resolve_partition()}")


@_cli.main.group("list")
def list_grp():
    """List entities, linkages, saved queries."""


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
    res = _cli._matrix_verb(action="list_entities", kind=kind, want_protected=want_protected,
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
    _cli.console.print(t)


_cli.main.add_command(_cli._alias(list_entities, "list-entities"))


@list_grp.command("linkages")
def list_linkages():
    """List linkage types."""
    t = Table("id", "name", "directed", "description")
    for lk in _cli._matrix_verb(action="list_linkages").get("rows") or []:
        t.add_row(str(lk["id"]), lk["name"], "yes" if lk.get("directed") else "no",
                  lk.get("description") or "")
    _cli.console.print(t)


_cli.main.add_command(_cli._alias(list_linkages, "list-linkages"))


def _print_bitmap(s: Store, bm, limit: int = 50):
    t = Table("id", "kind", "name", "path")
    ids = list(bm)
    for eid in ids[:limit]:
        e = s.get_entity_by_id(eid)
        if e:
            t.add_row(str(e.id), e.kind, e.name, e.path or "")
    _cli.console.print(t)
    if len(ids) > limit:
        _cli.console.print(f"[dim]... {len(ids) - limit} more (cardinality={len(bm)})[/]")
    else:
        _cli.console.print(f"[dim]cardinality={len(bm)}[/]")


@_cli.main.command()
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
        via_replica = _cli._should_via_replica(via_replica)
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
                _cli.console.print(t)
                return
            if isinstance(result, int):
                _cli.console.print(str(result))
                return
            if ids_only:
                for eid in result:
                    print(eid)
                return
            _print_bitmap(s, result, limit=limit)
        _cli._replica_read(_run)
        return

    from refmatrix import daemon as daemon_mod
    root = _cli._root()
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
            _cli.console.print(str(r["value"]))
            return
        if r["shape"] == "weighted":
            t = Table("entity", "weight")
            for row in r["rows"]:
                t.add_row(row["name"] or str(row["id"]), str(row["weight"]))
            _cli.console.print(t)
            _cli.console.print(f"[dim]cardinality={r['cardinality']}[/]")
            return
        if ids_only:
            for row in r["rows"]:
                print(row["id"])
            return
        t = Table("id", "kind", "name", "path")
        for row in r["rows"]:
            t.add_row(str(row["id"]), row["kind"] or "", row["name"] or "",
                      row["path"] or "")
        _cli.console.print(t)
        _cli.console.print(f"[dim]cardinality={r['cardinality']}[/]")
        if explain and "evidence" in r:
            for eid_s, ev in r["evidence"].items():
                if not ev:
                    continue
                _cli.console.print(f"\n[bold]entity {eid_s}[/]")
                for x in ev:
                    loc = f" {x['file']}:{x['line']}" if x.get("line") else ""
                    _cli.console.print(
                        f"  {x['linkage']}:{x['concept']}{loc}"
                    )
        return

    s = _cli._store()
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
        _cli.console.print(t)
        return
    if isinstance(result, int):
        _cli.console.print(str(result))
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
            _cli.console.print(f"\n[bold]{ent.name}[/]  [{ent.kind}]")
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
            _cli.console.print(t)


def _warn_via_replica(via_replica: bool) -> None:
    """`--via-replica` is accepted but ignored since task 3.7 — every graph read routes
    through the read snapshot (or the in-process store with no daemon). Said, not silent
    (remedy r1 R-L)."""
    if via_replica:
        click.echo("rmx: --via-replica is deprecated and ignored — reads always route "
                   "through the read snapshot (or the in-process store when no daemon "
                   "runs)", err=True)


def _render_rows_table(columns, rows) -> None:
    t = Table(*columns)
    for r in rows:
        t.add_row(*[str(v) for v in r])
    _cli.console.print(t)


@_cli.main.command()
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
    res = _cli._graph_verb(action="neighbors", concept=concept, depth=depth,
                      linkage=list(linkage) or None, limit=limit,
                      include_noise=include_noise, strict=strict)
    ents = res.get("entities") or []
    _render_rows_table(("id", "kind", "name", "path"),
                       [(e["id"], e["kind"], e["name"], e.get("path") or "") for e in ents])
    card = res.get("cardinality", len(ents))
    if card > len(ents):
        _cli.console.print(f"[dim]... {card - len(ents)} more (cardinality={card})[/]")
    else:
        _cli.console.print(f"[dim]cardinality={card}[/]")
    if res.get("hint"):
        _cli.console.print(f"[dim]{res['hint']}[/]")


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
    _cli.console.print(t)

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
    _cli.console.print(t2)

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
        _cli.console.print(t3)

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
    _cli.console.print(t4)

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
        _cli.console.print(t5)

    sib = d["siblings"]
    if sib["total"]:
        t6 = Table("id", "kind", "name",
                   title=f"same-path rows — {sib['total']} total, "
                         f"{len(sib['shown'])} shown")
        for r in sib["shown"]:
            t6.add_row(str(r["id"]), r["kind"], r["name"])
        _cli.console.print(t6)


@_cli.main.command()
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
    payload = _cli._graph_verb(action="describe", ref=str(ref), first=first,
                          edge_limit=edge_limit, evidence_limit=evidence_limit,
                          sibling_limit=sibling_limit, no_vectors=no_vectors)
    if payload.get("found") is None:
        cands = payload.get("candidates") or []
        if not cands:
            raise click.ClickException(
                f"no entity matches {ref!r} in partition "
                f"{_cli._resolve_partition()!r}. Try an id, a full path, or "
                f"`rmx locate {ref}`.")
        if fmt == "json":
            click.echo(json.dumps({"ambiguous": cands}, indent=2))
            return
        t = Table("id", "kind", "name", "path",
                  title=f"{len(cands)} matches for {ref!r} — re-run with an id "
                        f"or --first")
        for c in cands:
            t.add_row(str(c["id"]), c["kind"], c["name"], c.get("path") or "—")
        _cli.console.print(t)
        return
    if fmt == "json":
        click.echo(json.dumps(payload["found"], indent=2, default=str))
    else:
        _render_describe(payload["found"])


@_cli.main.command("co-occur")
@click.argument("concept")
@click.option("--type", "linkage", default="mentions")
@click.option("--limit", default=20, type=int)
@click.option("--full", "include_noise", is_flag=True,
              help="Include noise-marked concepts.")
def co_occur(concept, linkage, limit, include_noise):
    """Concepts that share entities with the given concept under a linkage."""
    res = _cli._graph_verb(action="co_occur", concept=concept, linkage=linkage, limit=limit,
                      include_noise=include_noise)
    _render_rows_table(("concept", "overlap"),
                       [(r["concept"], r["overlap"]) for r in res.get("rows") or []])


@_cli.main.command("save-query")
@click.argument("name")
@click.argument("body")
def save_query(name, body):
    """Persist a named query."""
    res = _cli._matrix_verb(action="save_query", name=name, body=body)
    _cli.console.print(f"[green]saved[/] {res.get('name')}")


@_cli.main.command()
@click.argument("name")
@click.option("--pql", "is_pql", is_flag=True)
@click.option("--ids-only", is_flag=True)
@click.option("--limit", default=50, type=int)
def run(name, is_pql, ids_only, limit):
    """Run a saved query by name."""
    res = _cli._matrix_verb(action="run", name=name, is_pql=is_pql, ids_only=ids_only, limit=limit)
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
        _cli.console.print(t)
        card = res.get("cardinality", len(rows))
        if card > len(rows):
            _cli.console.print(f"[dim]... {card - len(rows)} more (cardinality={card})[/]")
        else:
            _cli.console.print(f"[dim]cardinality={card}[/]")


@list_grp.command("queries")
def list_queries():
    """List saved queries."""
    t = Table("name", "body")
    for r in _cli._matrix_verb(action="list_queries").get("rows") or []:
        t.add_row(r["name"], r["body"])
    _cli.console.print(t)


_cli.main.add_command(_cli._alias(list_queries, "list-queries"))


@_cli.main.command()
@click.option("--stale", is_flag=True,
              help="Also list tracked files where on-disk mtime > last_synced. "
                   "Reads the writer's tracked_files via the daemon (no need "
                   "to stop it), or the daemon's read snapshot when the writer "
                   "is busy, said on a line.")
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
            "through the daemon: the writer's, or its read snapshot when the "
            "writer is busy, said on a line).")
    out = _cli._graph_verb(action="stats", stale=stale)
    _cli._say_busy(out)
    t1 = Table("kind", "count", title="entities")
    for k, v in (out.get("entities") or {}).items():
        t1.add_row(k, str(v))
    _cli.console.print(t1)
    t2 = Table("linkage", "concepts (rows)", "set bits", title="linkages")
    for name, d in (out.get("linkages") or {}).items():
        t2.add_row(name, str(d["concepts"]), str(d["bits"]))
    _cli.console.print(t2)
    if stale:
        rows = out.get("stale_files") or []
        if not rows:
            _cli.console.print("[green]no stale files[/]")
            return
        t3 = Table("path", "status", "on-disk mtime", "last_synced",
                   title=f"stale ({len(rows)})")
        for r in rows:
            t3.add_row(r["path"], r["status"], f"{r['mtime']:.2f}",
                       f"{r['last_synced']:.2f}")
        _cli.console.print(t3)


@_cli.main.command()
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
@click.option("--form", type=click.Choice(["relational", "counts"]), default="relational",
              show_default=True,
              help="relational: form S (L625, L479): a `# legend` of codes, then one row per "
                   "symbol, `#<rank> <symbol> [@<path>:<line>] <code>:<count> ... n=<cells>`, "
                   "each count read from the symbol (`cr` its callers, `ce` its callees); "
                   "counts: one `NAME(total_refs) linkage:count ...` line per symbol.")
@click.option("--out", "-o", type=click.Path(path_type=Path), default=None,
              help="Write to file instead of stdout. The SessionStart hook writes "
                   ".refmatrix/PRIMER.md in the background, and with the `primer_context` "
                   "hook flag its own SessionStart entry prints that file into the session "
                   "(bug-740: not a CLAUDE.md import).")
def primer(top, symbol_like, exclude_namespace, min_refs, max_tokens,
           include_noise, form, out):
    """Density-ranked map of the top-N reference-dense symbols, as coded relation rows (`--form
    relational`, the default) or per-symbol linkage counts (`--form counts`)."""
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
            form=form,
        )

    text = _cli._replica_read(_run)
    if out:
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        Path(out).write_text(text)
        _cli.console.print(f"[green]wrote[/] {out}")
    else:
        click.echo(text)


@_cli.main.command("top")
@click.argument("concept")
@click.option("--type", "linkage", default="mentions")
@click.option("-k", default=10, type=int)
def top(concept, linkage, k):
    """Top-K entities by weight under (linkage, concept)."""
    res = _cli._graph_verb(action="top", concept=concept, linkage=linkage, k=k)
    _render_rows_table(("entity", "kind", "weight"),
                       [(r.get("name") or "?", r.get("kind") or "", f"{r['weight']:g}")
                        for r in res.get("rows") or []])


@_cli.main.command("pagerank")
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
    root = _cli._root()
    result = _cli._run_pagerank(
        root, _cli._resolve_partition(), damping=damping, link_weight=link_weight,
        max_iter=max_iter, top=top)
    _cli.console.print(
        f"[green]pagerank[/] partition={result.get('partition')} "
        f"nodes={result.get('nodes')}")
    for row in result.get("top", []):
        _cli.console.print(
            f"  {row['ratio']:6.2f}  [{row['kind']}] {row['name']}")


@_cli.main.command("tools-primer")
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
        if scope_group not in _cli.main.commands:
            raise click.ClickException(f"unknown group: {scope_group!r}")
        target = _cli.main.commands[scope_group]
        if not isinstance(target, _click.Group):
            raise click.ClickException(
                f"{scope_group!r} is a command, not a group; try without --group"
            )
        records = _walk(target, f"rmx {scope_group}")
    else:
        records = _walk(_cli.main, "rmx")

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
