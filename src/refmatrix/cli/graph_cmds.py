"""`link`, `unlink`, `add`, `canon`, `concept`, `coref`, `pairs`: `refmatrix.cli.graph_cmds`, a member of the CLI package (task 29.5, ADR 0006).

Moved out of `cli.py` by `tools/split_module.py` from `tools/split_maps/cli.json`; never
hand-edited in the move. A core name is read late as `_cli.<name>`, so a test's patch on
`refmatrix.cli` reaches this code (ADR 0006 #late-core-list)."""
from __future__ import annotations

import json
import click
from rich.table import Table

from refmatrix import cli as _cli


@_cli.main.group()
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
    s = _cli._store(write=True)
    r = s.compile_pairs(min_df=min_df)
    _cli.console.print(
        f"[green]compiled[/] scanned={r['scanned_docs']} "
        f"pairs={r['pairs_total']} hapax={r['hapax']} "
        f"kept={r['kept']} (df>={r['min_df']})")


@pairs.command("show")
@click.argument("pair_key")
def pairs_show(pair_key):
    """Documents containing PAIR_KEY (alphabetized `a_b` form)."""
    s = _cli._store(write=False)
    ids = s.pair_docs(pair_key)
    if not ids:
        _cli.console.print("[dim]not in the compiled inventory "
                      "(below threshold, or never compiled)[/]")
        return
    con = s._connect()
    ph = ",".join("?" * len(ids))
    for r in con.execute(
        f"SELECT id, kind, name FROM entities WHERE id IN ({ph})", ids):
        _cli.console.print(f"  {r[0]}  [{r[1]}]  {r[2]}")


@_cli.main.group("coref")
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
    s = _cli._store(write=True)
    r = s.link_cross_doc_coref(min_shared=min_shared)
    if r.get("note"):
        _cli.console.print(f"[yellow]{r['note']}[/]")
        return
    _cli.console.print(
        f"[green]linked[/] scanned={r['docs_scanned']} "
        f"linked={r['linked']} resolutions={r['resolutions']} "
        f"(min-shared={r['min_shared']}) — re-run `rmx embed` so the "
        f"dense vectors pick up the substitutions")


@_cli.main.group()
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
    part = _cli._resolve_partition()
    res = _canon_verb(action="link", concept=concept, canon_name=canon_name,
                      canon_partition=canon_partition, partition=part)
    _cli.console.print(
        f"[green]linked[/] {part}/{concept} "
        f"-> {canon_partition}/{canon_name or concept} (canon_id={res.get('canon_id')})"
    )


@canon.command("find")
@click.argument("concept")
def canon_find(concept: str):
    """Find which projects host CONCEPT (cross-project canon view)."""
    res = _canon_verb(action="find", concept=concept)
    projs = res.get("projects") or []
    # A store that could not be searched is said so (ch-bsd plan-3 r6 #s-3): a busy
    # daemon must never read as "no live project hosts X".
    suffix = _cli._echo_skipped(res.get("skipped") or [])
    if not projs:
        _cli.console.print(f"[yellow]no live project hosts[/] {concept}{suffix}")
        return
    t = Table("project", "kind", "neighbors")
    for p in projs:
        t.add_row(p["project"], p.get("kind") or "", str(p.get("neighbors", 0)))
    _cli.console.print(t)
    if len(projs) > 1:
        _cli.console.print(f"[dim]{concept} spans {len(projs)} projects — "
                      f"`rmx canon link {concept}` in each to unify[/]")


@canon.command("siblings")
@click.argument("concept")
def canon_siblings(concept: str):
    """List concepts in other partitions that share a canon hub with CONCEPT."""
    part = _cli._resolve_partition()
    rows = _canon_verb(action="siblings", concept=concept, partition=part).get("rows") or []
    if not rows:
        _cli.console.print(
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
    _cli.console.print(table)


@_cli.main.group()
def add():
    """Add concepts, entities, and linkage types."""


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
    res = _cli._matrix_verb(action="add_entity", kind=kind, name=name, path=path, tldr=tldr,
                       meta=meta, no_protect=no_protect)
    pinned = "" if no_protect else " (pinned)"
    _cli.console.print(f"[green]upserted[/] {kind}:{name} (id={res.get('id')}){pinned}")


_cli.main.add_command(_cli._alias(add_entity, "add-entity"))


@add.command("concept")
@click.argument("name")
@click.option("--description", "-d", default=None)
@click.option("--no-protect", is_flag=True,
              help="Don't pin this concept. By default manual adds are protected.")
def add_concept(name, description, no_protect):
    """Add a concept (= entity of kind 'concept'). Pinned by default."""
    res = _cli._matrix_verb(action="add_concept", name=name, description=description,
                       no_protect=no_protect)
    pinned = "" if no_protect else " (pinned)"
    _cli.console.print(f"[green]added concept[/] {name} (id={res.get('id')}){pinned}")


_cli.main.add_command(_cli._alias(add_concept, "add-concept"))


@add.command("linkage-type")
@click.argument("name")
@click.option("--directed/--undirected", default=True)
@click.option("--description", "-d", default=None)
def add_linkage_type(name, directed, description):
    """Define a custom linkage type."""
    res = _cli._matrix_verb(action="add_linkage_type", name=name, directed=directed,
                       description=description)
    _cli.console.print(f"[green]linkage type[/] {name} (id={res.get('id')})")


_cli.main.add_command(_cli._alias(add_linkage_type, "add-linkage-type"))


@_cli.main.command()
@click.argument("concept")
@click.argument("entity")
@click.option("--type", "linkage", default="mentions",
              help="Linkage type (default: mentions).")
@click.option("--no-protect", is_flag=True,
              help="Don't pin the endpoints. By default a manual link protects "
                   "both the concept and entity from vacuum/prune-noise.")
def link(concept, entity, linkage, no_protect):
    """Set bit (linkage, concept, entity). Pins both endpoints by default."""
    res = _cli._matrix_verb(action="link", concept=concept, entity=entity, linkage=linkage,
                       no_protect=no_protect)
    msg = "linked" if res.get("created") else "already linked"
    pinned = "" if no_protect else " (pinned)"
    _cli.console.print(f"[green]{msg}[/] {linkage}: {res.get('concept')} -> "
                  f"{res.get('entity')}{pinned}")


@_cli.main.command()
@click.argument("concept")
@click.argument("entity")
@click.option("--type", "linkage", default="mentions")
def unlink(concept, entity, linkage):
    """Clear bit (linkage, concept, entity)."""
    res = _cli._matrix_verb(action="unlink", concept=concept, entity=entity, linkage=linkage)
    _cli.console.print(f"[yellow]{'unlinked' if res.get('unlinked') else 'not linked'}[/] "
                  f"{linkage}: {res.get('concept')} -> {res.get('entity')}")


def _canon_verb(**kw) -> dict:
    """One `rmx_canon` call (task 3.7 #fam-canon, C2). `link` writes, so it takes its store
    through `_memory_write_root` (L528: refused from a store-less dir other than the home dir;
    before, `_root()` handed it the global store); `find` and `siblings` read."""
    from refmatrix import verbs as _verbs
    root = (_cli._memory_write_root() if kw.get("action") in _verbs.VERBS["rmx_canon"].writes
            else _cli._root())
    try:
        return _verbs.canon(root, **kw)
    except _verbs.VerbError as e:
        raise click.ClickException(str(e)) from e


@_cli.main.group("concept")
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
    res = _cli._graph_verb(action="timeline", concept=concept, hops=hops, since=since,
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
    _cli.console.print(t)
    session_events = [e for e in events if e["type"] == "session"]
    if res.get("truncated"):
        _cli.console.print(f"[dim](+{res.get('session_count', 0) - k} more sessions; "
                      f"raise --k)[/]")
    first = events[0]
    click.echo(f"\nfirst seen: {(first['date'] or '')[:10]}  "
               f"({first['type']} {first['ref']})")
    if session_events:
        lo = session_events[0]["date"][:10]
        hi = session_events[-1]["date"][:10]
        click.echo(f"worked on: {len(session_events)} sessions, {lo} → {hi}")
