"""`memory`, `taxonomy`: `refmatrix.cli.memory_cmds`, a member of the CLI package (task 29.5, ADR 0006).

Moved out of `cli.py` by `tools/split_module.py` from `tools/split_maps/cli.json`; never
hand-edited in the move. A core name is read late as `_cli.<name>`, so a test's patch on
`refmatrix.cli` reaches this code (ADR 0006 #late-core-list)."""
from __future__ import annotations

import time
import json
import os
import sys
from pathlib import Path
import click
from rich.console import Console
from rich.markup import escape as rich_escape
from rich.table import Table
from refmatrix import brief as brief_mod
from refmatrix import consolidate as _consolidate_mod
from refmatrix.hook_reports import reported as _reported
from refmatrix.telemetry import log_query

from refmatrix import cli as _cli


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


# In the hook modes, how long the recent/subject recall waits on the daemon
# before the lock-free replica answers instead (only when a replica exists).
RECALL_DAEMON_SLICE_S = float(os.environ.get("RMX_RECALL_DAEMON_SLICE_S", "1.5") or "1.5")


# `memory get --degree N`: the context bundle is a tail on a command whose
# body has already been printed, so it gets its own bound rather than the
# bundle op's 120 s × 3 (ch-bsd plan-3 r6 #b-1). Under 120 s
# `verbs.attach_context` also drops the library's two retries.
MEMORY_CONTEXT_TAIL_S = float(
    os.environ.get("RMX_MEMORY_CONTEXT_TAIL_S", "30") or "30")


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
    both branches.

    A write action resolves its store through `_cli._memory_write_root` first (bug-584 A1,
    ruling L519): from a dir with no project store, `forget`, `bulk-forget`, `link`, `retag`,
    `reclassify` and `dedup` are refused (previews too) unless the dir is the home dir's;
    `score` is a read and keeps the plain root."""
    from refmatrix import verbs as _verbs
    if action in _verbs.MEMORY_WRITE_ACTIONS:
        _cli._memory_write_root()
    try:
        return _verbs.memory(_cli._root(), action=action, partition=_cli._resolve_partition(), **kw)
    except _verbs.VerbAbsentError:
        return local()
    except _verbs.VerbError as e:
        raise click.ClickException(str(e))


@_cli.main.group("taxonomy")
def taxonomy_grp():
    """Shared memory-tag vocabulary (~/.refmatrix/taxonomy.json). Validation is
    soft — off-vocabulary tags warn, never block."""


def _taxonomy_verb(**kw) -> dict:
    """One `rmx_taxonomy` call (task 3.7 #fam-taxonomy, C2); a corrupt vocabulary file
    or a missing argument is a ClickException with the verb's words."""
    from refmatrix import verbs as _verbs
    try:
        return _verbs.taxonomy(_cli._root(), **kw)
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
        _cli.console.print("[yellow]empty taxonomy[/]")
        return
    for cat_name, cat in cats.items():
        _cli.console.print(f"[bold]{cat_name}[/]  [dim]{cat.get('description','')}[/]")
        for tag, meta in (cat.get("tags") or {}).items():
            _cli.console.print(f"  • {tag}  [dim]{meta.get('description','')}[/]")
    _cli.console.print(f"\n[dim]{res.get('path')}[/]")


@taxonomy_grp.command("add")
@click.argument("category")
@click.argument("tag")
@click.option("--desc", default="", help="Tag description.")
@click.option("--color", default="#64748b", help="Hex color for the UI.")
def taxonomy_add(category, tag, desc, color):
    """Add (or update) a tag under a category."""
    res = _taxonomy_verb(action="add", category=category, tag=tag, desc=desc, color=color)
    _cli.console.print(f"[green]added[/] {res.get('tag')} → {res.get('category')}")


@taxonomy_grp.command("remove")
@click.argument("tag")
def taxonomy_remove(tag):
    """Remove a tag from the vocabulary."""
    res = _taxonomy_verb(action="remove", tag=tag)
    if res.get("removed"):
        _cli.console.print(f"[green]removed[/] {res.get('tag')}")
    else:
        _cli.console.print(f"[yellow]not in taxonomy:[/] {res.get('tag')}")


@_cli.main.group("memory")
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
    # bug-584: a store-less dir is refused before anything is logged or written. `--global`
    # keeps its own route (`verbs.global_write`), so the project root stays `_root()`'s.
    if not is_global:
        _cli._memory_write_root()
    _cli._memory_intent("memory_add")
    if content == "-":
        content = sys.stdin.read()
    meta_d = json.loads(meta) if meta else None
    tags_l = list(tags) if tags else None
    if tags_l:
        # The same note the `memory_add` verb returns as `tag_warnings` (task 3.7 r1 M6),
        # printed before the write so the no-daemon bootstrap path shows it too.
        from refmatrix import taxonomy as _tax
        for w in _tax.tag_warnings(tags_l):
            _cli.console.print(f"[yellow]note:[/] {w}", markup=False)
    from refmatrix import verbs as _verbs
    root = _cli._root()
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
        s = _cli._store()
        eid = s.add_memory(name=name, content=content, mtype=mtype, tags=tags_l,
                           metadata=meta_d, protected=protect)
    except _verbs.VerbError as e:
        raise click.ClickException(str(e))
    label = "global memory" if is_global else "memory"
    _cli.console.print(f"[green]{label}[/] {name} (id={eid}) {mtype}")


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
    _cli._memory_intent("memory_get", partition_timeout=min(5.0, _budget))
    root = _cli._root()
    target = int(name_or_id) if name_or_id.isdigit() else name_or_id
    served_by_replica = False
    try:
        m = _verbs.memory(root, action="get", partition=_cli._resolve_partition(),
                          timeout=max(0.5, _budget - (_time.monotonic() - _t0)),
                          **({"id": target} if isinstance(target, int)
                             else {"name": target}))["memory"]
    except (_verbs.VerbAbsentError, _verbs.VerbBusyError) as e:
        # Daemon down OR busy: the lock-free replica reader serves the READ
        # (a CLI courtesy the daemon-routed verb does not offer; ch-bsd
        # plan-3 r3 #m-5). Said on stderr — AFTER the replica opened, so a
        # store with no replica yet gets one read-worded error, not two
        # lines that contradict each other (r4 #m-6).
        s = _cli._read_store()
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
        _cli.console.print()
        _cli.console.print("[bold]--- context ---[/]")
        row = None
        if not served_by_replica:
            # The read leg already proved the daemon answers. Bounded and
            # single-attempt (`attach_context` drops the library's retries
            # under 120 s): a daemon that stalls here must not add three
            # more minutes to a command whose body is already rendered.
            warns: list[str] = []
            row = _verbs.attach_context(
                root, [{"name": m["name"]}], degree,
                partition=_cli._resolve_partition(), warnings=warns,
                timeout=MEMORY_CONTEXT_TAIL_S,
            )[0]
            for w in warns:
                click.echo(f"# rmx: {w}", err=True)
        if row is not None and row.get("context"):
            click.echo(row["context"])
        else:
            # No daemon, busy, or a bundle that failed: the replica renders
            # it locally rather than leaving the flag with nothing to show.
            s = _cli._read_store()
            click.echo(render_text(
                build_context(
                    s, m["name"], degree=degree,
                    _entities_explicit=False, _tokens_explicit=False,
                )
            ))


def _render_memory_row(m: dict) -> None:
    _cli.console.print(f"[bold]{m['name']}[/]  id={m['id']}  mtype={m['mtype']}")
    if m["tags"]:
        _cli.console.print(f"  tags: {', '.join(m['tags'])}")
    if m["metadata"]:
        _cli.console.print(f"  meta: {m['metadata']}")
    _cli.console.print()
    # `click.echo`, NOT `console.print`: Rich's markup parser eats `[[name]]` wikilinks.
    click.echo(m["content"] or "")


def _memory_get_global(name_or_id: str, degree: int) -> None:
    """`rmx memory get X --scope global` (task 25.1 R6, AC-11): the GLOBAL store's row through
    the `rmx_memory` verb's get action, which routes to the global daemon. No replica
    fall-through and no project fallback: a global pointer that cannot be served says why."""
    from refmatrix import verbs as _verbs
    _cli._memory_intent("memory_get", partition_timeout=min(5.0, _verbs.MEMORY_READ_BUDGET_S))
    if degree > 0:
        raise click.ClickException("--degree reads the project graph; it does not combine "
                                   "with --scope global")
    target = int(name_or_id) if name_or_id.isdigit() else name_or_id
    try:
        m = _verbs.memory(_cli._root(), action="get", scope="global",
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
    _cli._memory_intent("memory_get", partition_timeout=min(5.0, _budget))
    root = _cli._root()
    target = int(name_or_id) if name_or_id.isdigit() else name_or_id
    key = {"id": target} if isinstance(target, int) else {"name": target}
    try:
        res = _verbs.memory(root, action="promote",
                            partition=_cli._resolve_partition(),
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
    _cli.console.print(f"[green]promoted to global[/] {name_or_id} "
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
    _cli._memory_intent("memory_reclassify")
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
                _local.append(_cli._store())
            return _local[0].reclassify_memories(**sel, dry_run=dry)
        return _memory_write("reclassify", local, **sel, dry_run=dry)
    prev = _reclassify(True)
    n = prev["matched"]
    if n == 0:
        _cli.console.print("[yellow]no memories matched[/]")
        return
    _cli.console.print(f"[bold]{n}[/] memories → mtype [cyan]{to_mtype}[/]")
    for nm in prev["names"][:10]:
        _cli.console.print(f"  {nm}")
    if n > 10:
        _cli.console.print(f"  … +{n - 10} more")
    if dry_run:
        return
    if not yes and not click.confirm(f"reclassify {n} memories?"):
        return
    res = _reclassify(False)
    _cli.console.print(f"[green]reclassified[/] {res['changed']} → {to_mtype}")


@memory_grp.command("retag")
@click.argument("name_or_id")
@click.option("--add", "add_tags", multiple=True, help="Tag to add (repeatable).")
@click.option("--remove", "rm_tags", multiple=True, help="Tag to remove (repeatable).")
@click.option("--set", "set_tags", multiple=True,
              help="Replace ALL tags with these (overrides --add/--remove).")
def memory_retag(name_or_id, add_tags, rm_tags, set_tags):
    """Add/remove/replace a memory's tags."""
    _cli._memory_intent("memory_retag")
    add_l = list(add_tags) or None
    rm_l = list(rm_tags) or None
    set_l = list(set_tags) if set_tags else None
    check = set_l if set_l is not None else (add_l or [])
    if check:
        from refmatrix import taxonomy as _tax
        for w in _tax.tag_warnings(check):
            _cli.console.print(f"[yellow]note:[/] {w}", markup=False)
    target = int(name_or_id) if name_or_id.isdigit() else name_or_id
    key = {"id": target} if isinstance(target, int) else {"name": target}
    new = _memory_write(
        "retag",
        lambda: {"tags": _cli._store().retag_memory(target, add=add_l, remove=rm_l,
                                               replace=set_l)},
        **key, add=add_l, remove=rm_l, replace=set_l)["tags"]
    if new is None:
        raise click.ClickException(f"no memory matching {name_or_id!r}")
    _cli.console.print(f"[green]retagged[/] {name_or_id}: {', '.join(new) if new else '(none)'}")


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
    _cli._memory_intent("memory_iter", partition_timeout=min(5.0, _budget))
    root = _cli._root()
    tags = list(tags) or None
    tags_match = "any" if tag_any else "all"
    try:
        rows = _verbs.memory(root, action="list", partition=_cli._resolve_partition(),
                             timeout=max(0.5, _budget - (_time.monotonic() - _t0)),
                             mtype=mtype, limit=limit, tags=tags,
                             tags_match=tags_match)["rows"]
    except (_verbs.VerbAbsentError, _verbs.VerbBusyError) as e:
        # Daemon down OR busy: the lock-free replica serves the READ, said
        # AFTER it opened (`_read_store` raises the one read-worded error
        # when there is none — #s-2).
        s = _cli._read_store()
        click.echo(f"# rmx: {e}; reading the replica", err=True)
        rows = list(s.iter_memories(
            mtype=mtype, limit=limit, tags=tags, tags_match=tags_match))
    except _verbs.VerbError as e:
        raise click.ClickException(str(e))
    if not rows:
        _cli.console.print("[yellow]no memories[/]")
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
    _cli.console.print(t)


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
    _cli._memory_intent("memory_search", partition_timeout=min(5.0, _budget))
    root = _cli._root()
    tags = list(tags) or None
    tags_match = "any" if tag_any else "all"
    try:
        rows = _verbs.memory(root, action="search", partition=_cli._resolve_partition(),
                             timeout=max(0.5, _budget - (_time.monotonic() - _t0)),
                             query=query, limit=limit, tags=tags,
                             tags_match=tags_match)["rows"]
    except (_verbs.VerbAbsentError, _verbs.VerbBusyError) as e:
        s = _cli._read_store()
        click.echo(f"# rmx: {e}; reading the replica", err=True)
        rows = s.search_memories(query, limit=limit, tags=tags, tags_match=tags_match)
    except _verbs.VerbError as e:
        raise click.ClickException(str(e))
    if not rows:
        _cli.console.print("[yellow]no matches[/]")
        return
    t = Table("id", "name", "mtype", "content")
    for m in rows:
        t.add_row(
            str(m["id"]), m["name"], m["mtype"] or "",
            (m["content"] or "")[:80],
        )
    _cli.console.print(t)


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
@click.option("--kinds", "-K", "kinds", multiple=True, callback=_cli._split_kinds,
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
@click.option("--trigger", "trigger", type=click.Choice(["prompt", "session_start"]),
              default=None, hidden=True,
              help="The channel this call serves, named instead of inferred from the flags "
                   "(task 24.2a R9). `--stdin-json` and `--session-start` imply theirs.")
@click.option("--session", "session", default=None,
              help="The session this call serves, used as given for its row and events "
                   "(default: resolved from the hook envelope, $RMX_SESSION or the pid pointer).")
@click.option("--timeout", "timeout", type=float, default=30.0, show_default=True,
              help="Budget in seconds for the WHOLE recall (partition probe, "
                   "recall, per-hit fetch, global store, rerank, context) — the "
                   "same default the verb and the MCP tool use; the generated "
                   "hooks pass their own (5 per prompt, 10 at SessionStart, 30 "
                   "at PreCompact). In the hook modes a busy daemon past the "
                   "budget is a stderr warning + an empty result + exit 0 — a "
                   "hook may shout, it may not hold the turn for the store.")
@_reported("memory recall", root=lambda: _cli._root(),
           event=lambda kw: "SessionStart" if kw.get("session_start") else "UserPromptSubmit")
def memory_recall(query, prompt_query, text, stdin_json, k, recent, since,
                  session_start, as_json, as_gmd, kinds, exclude_mtype,
                  include_subjects, pack, max_bytes,
                  include_session, degree, fuse, scope, subject, rerank, verbose, session,
                  trigger, timeout):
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
                      recent=bool(recent or session_start), session=session, trigger=trigger)
    with log_query(None, kind="recall", body="", source="memory-recall", root=_cli._root,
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


def _stm_mod_agent(envelope: dict) -> bool:
    """True when the hook envelope's prompt is a harness delivery, not the user's (bug-475;
    bsd-0904 S1: an agent message, a task notification or a cross-session message)."""
    from refmatrix import stm as stm_mod
    return stm_mod.HookEnvelope(envelope, None).is_agent_message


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
    # L600 (2026-12-08): `rmx switch prompt-recall off` pauses the generated UserPromptSubmit
    # entry (`--stdin-json` under the hook's invocation); the mod's push asks the same gate in
    # `verbs.memory_recall`. Checked first, so a paused prompt costs no store probe. An
    # explicit `rmx memory recall` (any other form or invocation) still answers. Paused: nothing
    # printed and nothing written (no query.log row, no recall events, no capture record).
    if stdin_json and rec.invocation == "hook":
        from refmatrix import switches as _sw
        # An unreadable marker is said on stderr and kept in the hook-reports log by the gate.
        paused, _said = _sw.paused_push(_cli._root(), "prompt-recall")
        if paused:
            rec.nothing_asked = True
            if rec.tlog is not None:
                rec.tlog.suppress = True
            if as_json:
                click.echo("[]")
            return
    _cli._memory_intent("memory_recall", partition_timeout=min(5.0, budget))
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
                                          invocation=rec.invocation, trigger=rec.trigger)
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
    q, _envelope = _cli._resolve_query_env(query, text, prompt_query, stdin_json=stdin_json,
                                      read_stdin=False)
    rec.set_query(q, _envelope)
    if stdin_json and not q and _envelope is not None and _stm_mod_agent(_envelope):
        # bug-475 / bsd-0904 S1: a harness delivery is no prompt: nothing searched, no query.log row, no
        # recall events, nothing printed (`--pack`, the hook's form, prints nothing either way).
        rec.nothing_asked = True
        if rec.tlog is not None:
            rec.tlog.suppress = True
        if as_json:
            click.echo("[]")
        return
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
                partition=_cli._resolve_partition(),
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
            c = _verbs.classify_transport_error(e, op="memory_recall", root=_cli._root(),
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
                                          partition=_cli._resolve_partition()))
        else:
            _cli.console.print(f"[yellow]recall skipped[/] ({_escape(str(c))})")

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
            grows = _cli._global_recall_rows(qq, k=gk, recent=recent_flag, since_s=since,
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
        root = _cli._root()
        if daemon_mod.ping(root):
            ws: list[str] = []
            rows = _verbs.attach_context(root, rows, degree, _cli._resolve_partition(), ws,
                                         timeout=120.0)
            for w in ws:
                _warn(w)
            return rows
        from refmatrix.context import build_context, render_text
        rs = _cli._read_store()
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
        _replica = _cli._reader_store() if hook_mode else None
        try:
            # `_left` raises past the deadline — inside the try, so a probe
            # that spent the budget degrades like every other busy leg
            _verb_timeout = (_left(budget) if _replica is None
                             else min(_left(budget), RECALL_DAEMON_SLICE_S))
            _recall_trace: list = []
            res = _verbs.memory_recall(
                _cli._root(), k=k, scope=scope, since=since, trace=_recall_trace,
                recent=bool(recent), session_start=bool(session_start),
                exclude_mtype=verb_exclude, include_session=verb_include_session,
                # the REMAINING budget: the verb starts its own clock, and the
                # probe above already spent part of ours (r7: 2× budget)
                subject=subject, degree=0 if pack else degree, timeout=_verb_timeout,
                # resolved once above, under this budget (bsd-plan3-r5 #m-4)
                partition=_cli._resolve_partition(),
                include_subjects=include_subjects, pack=pack, max_bytes=pack_bytes,
                channel=rec_channel)
            rows = res["memories"]
            packed = res if pack else None
            rec.supersede = res.get("supersede")
            rec.edge_lines_removed = res.get("edge_lines_removed")
            rec.retrieved = list(_recall_trace) or list(rows)
            widened = bool(res.get("widened"))
            _say_verb_warnings(res)
        except (_verbs.VerbBusyError, _verbs.VerbAbsentError) as e:
            rs = _replica if _replica is not None else (
                _cli._reader_store() if isinstance(e, _verbs.VerbBusyError) else None)
            if rs is None:
                if isinstance(e, _verbs.VerbBusyError) and hook_mode:
                    _degrade_or_raise(e)          # busy and nothing lock-free to read
                    return
                # Absent → in-process; busy without a replica → a read-worded
                # error (r4 #m-6), never the writer slot.
                rs = _cli._read_store()
            # The lock-free replica reader serves the READ, and says so
            # (ch-bsd plan-3 r3 #m-5) — after it opened.
            since_s = _cli._parse_duration(since) if since else (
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
            _merge = ((lambda rr: _merge_scope(
                rr, _global_rows(None, recent_flag=True, since=since_s), k, scope))
                if scope != "project" else None)
            if rec_channel in _supersede.HOOK_CHANNELS:
                # bug-325 (bsd-325 r1 S1): the replica fall-through bypasses the verb, so the
                # hook's push row step runs here, on the same replica (the verb's
                # `push_rows`: the live successors, said and counted, then the global merge,
                # then task 34.2's strip of every row's `rel:` lines, counted).
                _sws: list[str] = []
                rows, rec.supersede, rec.edge_lines_removed = _verbs.push_rows(
                    lambda fn: fn(rs), rows, _sws,
                    budget - (_time.monotonic() - _t_start),
                    project=scope != "global", merge=_merge)
                for w in _sws:
                    _warn(w)
            elif _merge is not None:
                rows = _merge(rows)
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
                        _cli._root(), rows, k=k, query=None, max_bytes=pack_bytes,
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
                                                   partition=_cli._resolve_partition())
            rec.echo(text, spans=spans)
            return
        if not rows:
            _cli.console.print(f"[yellow]no memories filed under subject[/] {subject!r}"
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
    root = _cli._root()
    kinds_list = list(kinds) if kinds else ["memory"]
    # Resolve the memory partition ONCE under the budget (the legacy probe
    # takes the writer lock daemon-side) and pin it on the verb call.
    try:
        if not _cli._partition_override and not os.environ.get("RMX_PARTITION"):
            _dense_partition = _cli._memory_partition_default(timeout=_left(10.0))
        else:
            _dense_partition = _cli._resolve_partition()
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
    rec.edge_lines_removed = res.get("edge_lines_removed")
    _say_verb_warnings(res)
    rows = res["memories"]
    if pack:
        _echo_pack(rec, res)
        return
    if not rows:
        if as_gmd:
            click.echo(_render_memory_gmd(
                [], query=q, mode="hybrid",
                partition=_cli._resolve_partition(),
            ))
            return
        if as_json:
            click.echo("[]")          # a JSON consumer gets JSON, not prose
            return
        _cli.console.print("[yellow]no recall hits[/] (have memories been embedded? "
                      "rmx embed --kinds memory)")
        return
    if as_json or as_gmd:
        rows = _attach_context(rows)
        rec.delivered = rows
        if as_gmd:
            text, spans = _render_memory_gmd_spans(rows, query=q, mode="hybrid",
                                                   partition=_cli._resolve_partition())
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
    # Task U1 D3 through the verb's `recall_pack_holdout` (one implementation for the CLI hook
    # and the verb's push, 24.6 AC-11): the chosen hits' hook lines leave the pack.
    from refmatrix import verbs as _verbs
    view = _verbs.recall_pack_holdout(_cli._root(), rec.holdout_plan(), rows, res)
    text, spans = view["text"], view["spans"]
    if view["held"]:
        rec.held = view["held"]
        rec.delivered = view["delivered"]
        rec.delivered_ranks = view["ranks"]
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

    def __init__(self, *, stdin_json: bool, session_start: bool, recent: bool,
                 session: "str | None" = None, trigger: "str | None" = None):
        from refmatrix import telemetry as _tel
        self.stdin_json, self.session_start, self.recent = stdin_json, session_start, recent
        # Task 24.2a R2/R9: the session the caller NAMED (`--session`, used verbatim), and the
        # trigger this call serves, which `recall_channel` reads before any inference.
        self.explicit_session = session
        self.trigger = trigger or ("session_start" if session_start else
                                   "prompt" if stdin_json else None)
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
        # Task 34.2 D3: the `rel:` edge lines the push strip removed from the delivered bodies
        # (None when the call is not a push and the strip did not run).
        self.edge_lines_removed: "int | None" = None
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
            self.session = _tel.resolve_event_session(_cli._root(), self.envelope,
                                                      session=self.explicit_session)
            self._session_resolved = True
        return self.session

    def holdout_plan(self):
        """Task U1: the plan of this call when it is the hook's prompt recall, else None."""
        from refmatrix import telemetry as _tel, use_observations as _uo
        channel = _tel.recall_channel(session_start=self.session_start,
                                      stdin_json=self.stdin_json, recent=self.recent,
                                      invocation=self.invocation, trigger=self.trigger)
        if self.json_mode:
            return None
        if self.uo_plan is None:
            self.uo_plan = _uo.plan(_cli._root(), channel=channel, invocation=self.invocation,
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
        if self.edge_lines_removed is not None:
            # task 34.2 D3: its own field, beside the supersede counts, never inside them
            self.tlog.extra["edge_lines_removed"] = int(self.edge_lines_removed)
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
        """Why an observed prompt recall that served rows has no cue ids, else None (the
        verb's `recall_cue_error`, one rule for both transports)."""
        from refmatrix import verbs as _verbs
        return _verbs.recall_cue_error(self.cue_req,
                                       served=bool(self.delivered or self.held))

    def emit(self) -> None:
        """The call's recall events (21.1 R11), then its injection-capture record (task 31.5
        S0) when it is a `--pack` hook payload on a capture channel. The capture is written on
        every exit that reaches here, an empty or degraded one included (a prompt the
        pipeline had nothing for is part of the denominator, R0.2)."""
        from refmatrix import telemetry as _tel
        if self.tlog is not None and self.tlog.suppress:
            return                      # bug-475: an agent's report is no prompt: no capture
        channel = _tel.recall_channel(session_start=self.session_start,
                                      stdin_json=self.stdin_json, recent=self.recent,
                                      invocation=self.invocation, trigger=self.trigger)
        stm_error = None
        if not (self.skipped or self.nothing_asked or not (self.retrieved or self.delivered)):
            stm_error = self._emit_events(channel)
        if (self.pack and not self.json_mode and self.tlog is not None
                and channel in _tel.CAPTURE_CHANNELS):
            root = _cli._root()
            mode = _tel.capture_state(root).mode
            if mode is not None:
                _tel.write_capture(root, channel=channel, invocation=self.invocation,
                                   session=self.session, query_id=self.tlog.query_id,
                                   prompt=self.query, budget_bytes=self.pack_bytes,
                                   max_tokens=None, payload=self.payload, mode=mode,
                                   blocks=self._capture_blocks, stm_error=stm_error,
                                   t0=time.perf_counter())

    def _capture_blocks(self) -> "list[dict]":
        """The pack as capture blocks (task 31.5 R0.2): the verb's `recall_capture_blocks` over
        the packer's own result, one implementation for the CLI hook and the verb's push (24.6
        AC-11)."""
        from refmatrix import verbs as _verbs
        return _verbs.recall_capture_blocks(self.pack_res)

    def _emit_events(self, channel: str) -> "str | None":
        """The ONE emission of the call's recall events; returns the `stm_error` (bug-268) of
        its phase read, else None."""
        from refmatrix import stm as stm_mod, telemetry as _tel
        root = _cli._root()
        phase = None
        stm_error = None
        # bug-268 (2026-11-15): a focus graph of the wrong shape raised here, after the pack
        # was printed, and the hook exited 1 with no events; it is counted, never raised.
        if channel == "prompt_recall":
            phase, stm_error = stm_mod.phase_fields_checked(
                root, self.session, self.query, t0=_cli._PROC_WALL_T0, prompt_time=True)
        elif channel in ("session_start", "precompact"):
            phase, stm_error = stm_mod.phase_fields_checked(
                root, self.session, None, t0=_cli._PROC_WALL_T0, prompt_time=False)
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
            # A text payload's spans are its renderer's (a `--pack`'s or a table's); a text
            # payload without them (or a count that disagrees) spans nothing, and `call_events`
            # counts every row as `delivered_unspanned` -- never a guess.
            from refmatrix import verbs as _verbs
            _verbs.recall_pack_spans(delivered, self.spans)
        _tel.emit_call(root, channel=channel, invocation=self.invocation,
                       session=self.session, query_id=self.tlog.query_id,
                       retrieved=retrieved, delivered=delivered, payload=self.payload,
                       block_id=_tel.RECALL_BLOCK_IDS[channel], phase=phase,
                       held=held, obs=obs)
        return stm_error

    def _observe(self, root: Path, channel: str, retrieved: list, delivered: list, held: list,
                 phase: "dict | None") -> dict:
        """Task U1 D2/D2b for the hook prompt recall: the verb's `recall_observe` (one
        implementation for the CLI hook and the verb's push, 24.6 AC-11)."""
        from refmatrix import verbs as _verbs
        return _verbs.recall_observe(root, self.uo_plan, query=self.query, session=self.session,
                                     cue_req=self.cue_req, delivered=delivered,
                                     delivered_rows=self.delivered, held=held,
                                     held_rows=self.held, phase=phase)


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
    _cli._memory_intent("memory_link")
    key = {"id": int(src)} if src.isdigit() else {"name": src}

    def local() -> dict:
        s = _cli._store()
        m = s.get_memory(int(src) if src.isdigit() else src)
        if m is None:
            raise click.ClickException(f"no memory matching {src!r}")
        cid = s.add_concept(concept)
        s.link(linkage, cid, m["id"], weight=weight)
        return {"src_id": m["id"], "concept_id": cid}
    result = _memory_write("link", local, **key, linkage=linkage, concept=concept,
                           weight=weight)
    _cli.console.print(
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
    _cli._memory_intent("memory_score")
    from refmatrix import reinforcement as rein

    def local() -> dict:
        # The `memory_score` op's result shape, computed in-process.
        s = _cli._store()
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
    _cli.console.print(
        f"[bold]{concept}[/]  signal={total:+.4f}  "
        f"(concepts={len(cids)}, halflife={halflife:g}d, cap=±{cap_used:g})"
    )
    if explain:
        s = _cli._store()
        for cid in cids:
            rows = components_by_cid.get(cid, [])
            if not rows:
                continue
            ent = s.get_entity_by_id(cid)
            _cli.console.print(f"  [cyan]concept_id={cid}[/]  {ent.name if ent else '?'}")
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
            _cli.console.print(t)


@memory_grp.command("sync-disk")
@click.argument("paths", type=click.Path(exists=True, path_type=Path),
                nargs=-1, required=False)
@click.option("--global", "is_global", is_flag=True,
              help="Write to the shared global store (~/.refmatrix). Without it, a directory "
                   "with no project store is refused (bug-584).")
def memory_sync_disk(paths: tuple[Path, ...], is_global: bool = False):
    """Alias of `rmx ingest-gmd --as-memory <dir>` — the memory bridge.

    Kept because the p20-0 guardrail compiler shipped to every cat-herder
    project calls it on SessionStart (bsd-plan5-r2 #b-2-r2); removal trigger
    in workflow/deferral_registry.md. No PATHS = this project's memory dir.
    """
    # bug-584: a store-less dir is refused before anything is logged or written
    _cli._memory_write_root(to_global=is_global, sources=[Path(p).resolve() for p in paths])
    _cli._memory_intent("memory_sync_disk")
    click.echo("# rmx: `memory sync-disk` = `rmx ingest-gmd --as-memory <dir>`", err=True)
    if not paths:
        default_dir = _cli._default_memory_dir(_cli._root().parent)
        if not default_dir.is_dir():
            raise click.ClickException(
                f"no PATHS given and default memory dir does not exist: {default_dir}")
        paths = (default_dir,)
    failed = 0
    for p in paths:
        target = p.resolve()
        if target.is_file():
            target = target.parent
        out = _cli._sync_memory_dir(target)
        _cli.console.print(f"[bold]{target}[/]")
        if out.get("error"):
            failed += 1
            _cli.console.print(f"[red]memory bridge FAILED:[/] {out['error']}")
        elif out.get("deferred"):
            # Deferred behind another running ingest job (bug-212 r6, L98): said on stderr,
            # never an empty report; not a failure.
            click.echo(f"warning: memory bridge deferred: {out['deferred']['reason']}",
                       err=True)
        else:
            click.echo(out.get("report") or "")
    if failed:
        raise click.ClickException(f"{failed} path(s) failed")


@memory_grp.command("index")
@click.argument("memdir", type=click.Path(exists=True, file_okay=False, path_type=Path))
@click.option("--check", "check_only", is_flag=True,
              help="Exit 1 when MEMORY.md is not what a write would produce, or a class map has a "
                   "finding (a feedback memory in no class or two, a stale lesson, a successor "
                   "ranked below its target, an unreadable map); write nothing.")
@click.option("--check-reach", is_flag=True,
              help="Run every route command the index prints; exit 1 when a memory on disk "
                   "is neither inline, returned by a route nor exempt.")
@click.option("--allow-shrink", is_flag=True,
              help="Let THIS one write keep under half the old content lines; it prints "
                   "every memory that lost its line. Never a default.")
@click.option("--root", "store_root", type=click.Path(file_okay=False, path_type=Path),
              default=None,
              help="With --check-reach: the store root the route commands read.")
def memory_index_command(memdir: Path, check_only: bool, check_reach: bool,
                         allow_shrink: bool, store_root: "Path | None"):
    """Write, check or reach-check a memory dir's MEMORY.md (task 26.7, AC-B5).

    The same run as `python3 -m refmatrix.memory_index` (`memory_index.run`): a write, the
    `--check` drift test, `--check-reach` (19.3 R4: each printed route command run
    literally) or the ONE `--allow-shrink` write a shrink refusal names as its remedy. A
    refused write exits 1 (bsd-267 M6). It writes files only: no store, no partition, so no
    intent row (`_memory_intent` resolves both)."""
    from refmatrix import memory_index as _mi

    if sum((check_only, check_reach, allow_shrink)) > 1:
        raise click.UsageError("--check, --check-reach and --allow-shrink are separate runs")
    if store_root is not None and not check_reach:
        raise click.UsageError("--root belongs to --check-reach")
    rc, _refused = _mi.run(memdir, check_only=check_only, reach=check_reach,
                           allow_shrink=allow_shrink, root=store_root, out=sys.stdout)
    if rc:
        click.get_current_context().exit(rc)


@memory_grp.command("organise")
@click.argument("memory_dir", type=str)
@click.option("--apply", "do_apply", is_flag=True,
              help="Back up the dir, then move its files into ADR-0005's type folders (git mv "
                   "where tracked: staged, never committed), write the marker and the index, "
                   "and bridge the memory dir's store.")
@click.option("--rollback", "rollback", default=None, metavar="ARCHIVE",
              help="Restore the dir from an archive an apply printed, per id: a file edited "
                   "after the apply keeps its bytes, the archive copy is set aside.")
@click.option("--check", "check", is_flag=True,
              help="Change nothing; exit 1 on a file to move, a misfiled or mis-typed "
                   "save-state, a duplicate id, a row to repair or a pending refresh.")
@click.option("--only", "only", default=None, metavar="FOLDER",
              help="Narrow the moves to those into one table folder.")
@click.option("--store-from-memdir", "store_from_memdir", is_flag=True,
              help="The default: the store is the memory dir's own (its slug), never the "
                   "caller's. Named so callers can say it.")
@click.option("--require-cwd-match", "require_cwd_match", is_flag=True,
              help="Refuse (exit 2) when the caller's store is not the memory dir's.")
@click.option("--prefer-archive", "prefer_archive", multiple=True, metavar="ID",
              help="With --rollback: this id's archive copy wins over its edited current file "
                   "(the current one is set aside). Repeatable.")
@click.option("--json", "as_json", is_flag=True, help="Print the result as one JSON object.")
def memory_organise_command(memory_dir: str, do_apply: bool, rollback: "str | None",
                            check: bool, only: "str | None", store_from_memdir: bool,
                            require_cwd_match: bool, prefer_archive: tuple, as_json: bool):
    """Move a memory dir's files into ADR-0005's type folders (task 26.5).

    MEMORY_DIR is `~/.claude/projects/<slug>/memory`, absolute, never its symlink target. With
    no flag it previews and changes nothing. Exit: 0 done (or a clean check), 1 a check
    finding or a failure after the backup (the rollback command is printed), 2 refused before
    any change, 3 done in a git-tracked dir (staged; the commit command is printed), 4 the
    apply refused by the index verdict."""
    from refmatrix import verbs as _verbs
    if sum((do_apply, rollback is not None, check)) > 1:
        raise click.UsageError("--apply, --rollback and --check are separate runs")
    if store_from_memdir and require_cwd_match:
        raise click.UsageError("--store-from-memdir and --require-cwd-match are two modes; "
                               "pass one")
    action = ("apply" if do_apply else "rollback" if rollback is not None
              else "check" if check else "preview")
    from refmatrix import memory_organise as _mo
    ctx = click.get_current_context()
    try:
        # 265-S2: the backup and rollback lines reach stderr the moment the archive exists,
        # so a run interrupted after it (Ctrl-C, a killed agent) has named both.
        with _mo.progress_to(lambda line: click.echo(line, err=True)):
            res = _verbs.memory_organise(
                _cli._root(), memory_dir=memory_dir, action=action, archive=rollback,
                only=only, require_cwd_match=require_cwd_match,
                prefer_archive=list(prefer_archive) or None)
    except (_verbs.VerbArgsError, _verbs.OrganiseRefusedError) as e:
        if as_json:
            click.echo(json.dumps({"action": action, "memdir": memory_dir, "status": "refused",
                                   "error": str(e), "exit": 2}))
        click.echo(f"Error: {e}", err=True)
        ctx.exit(2)
        return
    except _verbs.VerbError as e:
        raise click.ClickException(str(e)) from e
    if as_json:
        click.echo(json.dumps(res, default=str))
    else:
        for line in _organise_lines(res):
            click.echo(line)
    code = int(res.get("exit") or 0)
    if code:
        ctx.exit(code)


def _organise_lines(res: dict) -> list:
    """The text rendering of `rmx_memory_organise`'s result, in the order the steps ran: the
    survey, then (a write) `backup:` and its `rollback:` line, the rewrites, the moves, the
    record, the marker, the index, `forced`, `bridge:` with its terms, the staging, and the
    rollback line again as the last line."""
    from refmatrix import memory_organise as _mo
    out: list = []
    act = res.get("action") or "preview"
    out.append(f"memory organise {act}: {res.get('memdir')} (resolved {res.get('resolved')})"
               + (f"; a symlink to {res['symlink']}" if res.get("symlink") else ""))
    part = res.get("partition")
    out.append(f"store: {res.get('store')}" + (f" (partition {part})"
                                               if part and part != res.get("store") else ""))
    if res.get("git") is not None:
        out.append(f"git: {res['git']}")
    if res.get("marker") is not None:
        mk = res["marker"]
        out.append(f"marker: {mk if isinstance(mk, str) else 'keys ' + ', '.join(mk)}")
    plan = res.get("plan")
    if isinstance(plan, dict):
        moves = plan.get("moves") or []
        out.append(f"moves: {len(moves)}")
        out += [f"  {m['from']} -> {m['to']}" for m in moves]
        for key in ("by_prefix", "type_mismatch", "misfiled_savestates", "conflicts"):
            items = plan.get(key) or []
            out.append(f"{key}: {len(items)}" + (f" ({', '.join(items)})" if items else ""))
        un = plan.get("unplaceable") or []
        out.append(f"unplaceable: {len(un)}")
        out += [f"  {u['path']}: {u['reason']}" for u in un]
        dups = plan.get("duplicate_ids") or []
        out.append(f"duplicate_ids: {len(dups)}")
        out += [f"  {i}: {', '.join(ps)}" for i, ps in dups]
        sk = plan.get("skipped") or []
        if sk:
            out.append(f"skipped by the walk: {len(sk)} ({', '.join(map(str, sk[:10]))}"
                       f"{' ...' if len(sk) > 10 else ''})")
        norm = plan.get("normalise") or []
        out.append(f"save-state type rewrites: {len(norm)}")
        out += [f"  {e['id']}: {e.get('from')} -> {e.get('to')}"
                + (f" (cannot: {e['error']})" if e.get("error") else "") for e in norm]
        rep = plan.get("mtype_repair")
        out.append(f"mtype_repair: {rep if isinstance(rep, str) else len(rep or [])}"
                   + (f" ({', '.join(rep)})" if isinstance(rep, list) and rep else ""))
        out.append(f"preview moved_legacy: {plan.get('moved_legacy')}")
        out.append(f"refresh_pending: {plan.get('refresh_pending')}")
    refresh = res.get("refresh")
    if act == "check" and isinstance(refresh, dict):
        for t in ("moved", "stale_before", "moved_legacy"):
            out.append(f"  {t}: {refresh.get(t)}")
    pr = res.get("prose")
    if isinstance(pr, dict):
        out.append(f"prose_lines: {pr.get('prose_lines')} (prose_chars {pr.get('prose_chars')})")
    idx = res.get("index")
    if isinstance(idx, dict):
        out.append(f"index: {idx.get('verdict')}"
                   + (f" (rendered {idx['rendered']})" if idx.get("rendered") else ""))
    if res.get("backup") and act == "apply":
        out.append(f"backup: {res['backup']}")
        out.append(f"rollback: {res.get('rollback_command')}")
        for e in res.get("rewrites") or []:
            out.append(f"rewrote {e['id']}: {e.get('from')} -> {e.get('to')}" if not e.get("error")
                       else f"could not rewrite {e['id']} ({e['path']}): {e['error']}")
        moved = res.get("moved") or []
        out.append(f"moved: {len(moved)} file(s)")
        out += [f"  {m['from']} -> {m['to']}" for m in moved]
        for key in ("vanished", "appeared"):
            if res.get(key):
                out.append(f"{key} (skipped, never overwritten): {', '.join(res[key])}")
        if res.get("record"):
            out.append(f"record: {res['record']}")
    rb = res.get("rollback") if isinstance(res.get("rollback"), dict) else None
    if rb is not None:
        out.append(f"rolled back from {res.get('backup')}: restored {len(rb.get('restored') or [])}, "
                   f"kept current {len(rb.get('kept') or [])}")
        out += list(rb.get("lines") or [])
        if rb.get("only_now"):
            out.append(f"new after the apply, kept: {', '.join(rb['only_now'])}")
        for c in rb.get("conflicts") or []:
            out.append(f"conflict, untouched: {c['id']} at {', '.join(c['paths'])}")
    forced = res.get("forced")
    if forced not in (None, 0):
        out.append(f"forced: {forced}" + (f" ({res['forced_error']})"
                                          if res.get("forced_error") else ""))
    br = res.get("bridge")
    if isinstance(br, str):
        out.append(f"bridge: {br} (files organised, no bridge run)")
    elif isinstance(br, dict):
        if br.get("deferred"):
            d = br["deferred"]
            out.append(f"bridge: DEFERRED behind ingest job {d.get('job')}: {d.get('reason')}")
            out.append(_mo.ORGANISE_LINES["deferred-check"].format(
                memdir=_mo.quote(res.get("memdir"))))
        elif br.get("error"):
            out.append(f"bridge: FAILED: {br['error']}")
            out.append(f"  re-run: rmx ingest-gmd --as-memory {res.get('memdir')}")
        else:
            out.append(f"bridge: {res.get('store')}")
            for t in ("moved", "stale_before", "forced", "moved_legacy"):
                out.append(f"  {t}: {br.get(t) or 0}")
            if br.get("mtype_normalised"):
                out.append(f"  mtype_normalised: {len(br['mtype_normalised'])}")
    st = res.get("staged")
    if isinstance(st, dict):
        out.append(f"staged: {len(st.get('paths') or [])} path(s); {st.get('dirty_outside')} "
                   f"dirty entr(ies) outside them"
                   + (f", under the memory dir: {', '.join(st['dirty_under_memdir'])}"
                      if st.get("dirty_under_memdir") else ""))
        out.append(f"commit (yours to run): {st['commit_command']}" if st.get("commit_command")
                   else "commit: none (this run touched no path git tracks)")
    for f in res.get("findings") or []:
        out.append(f"finding: {f}")
    if res.get("error"):
        out.append(f"error: {res['error']}")
    out.append(f"status: {res.get('status')} (exit {res.get('exit')})")
    if res.get("rollback_command") and act == "apply":
        out.append(f"rollback: {res['rollback_command']}")
    return out


@memory_grp.command("forget")
@click.argument("name_or_id")
@click.confirmation_option(prompt="Delete this memory and all its linkages?")
def memory_forget(name_or_id):
    """Drop a memory: its entity row, sidecar, and every entity_link."""
    _cli._memory_intent("memory_forget")
    key = {"id": int(name_or_id)} if name_or_id.isdigit() else {"name": name_or_id}

    def local() -> dict:
        s = _cli._store()
        failed0 = getattr(s, "vector_delete_failures", 0)
        blocks0 = getattr(s, "memory_blocks_purged", 0)
        ok = s.forget_memory(int(name_or_id) if name_or_id.isdigit() else name_or_id)
        return {"forgotten": ok,
                "vector_delete_failed": getattr(s, "vector_delete_failures", 0) - failed0,
                "blocks_purged": getattr(s, "memory_blocks_purged", 0) - blocks0}
    res = _memory_write("forget", local, **key)
    ok = res.get("forgotten")
    _cli._say_vector_delete_failures(res, "memory forget")
    if ok:
        _cli.console.print(f"[green]forgot[/] {name_or_id}{_cli._blocks_said(res)}")
    else:
        _cli.console.print(f"[yellow]no memory matching[/] {name_or_id}")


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
    _cli._memory_intent("memory_dedup")
    if orphan_blocks:
        res = _memory_write(
            "dedup", lambda: _cli._store(write=True).purge_orphan_gmd_blocks(dry_run=dry_run),
            dry_run=dry_run, orphan_blocks=True)
        _cli._say_vector_delete_failures(res, "memory dedup --orphan-blocks")
        names = res.get("orphan_block_names") or []
        verb = "would purge" if res.get("dry_run") else "purged"
        _cli.console.print(f"[green]{verb}[/] {res.get('orphan_blocks', len(names))} "
                      f"orphan GMD block node(s)")
        for name in names[:50]:
            _cli.console.print(f"  {name}")
        if len(names) > 50:
            _cli.console.print(f"  … +{len(names) - 50} more")
        bad = res.get("orphan_blocks_unreadable") or []
        if bad:
            click.echo(f"rmx memory dedup: {len(bad)} block node(s) with unreadable meta "
                       f"kept, not judged: {', '.join(bad[:5])}"
                       f"{' …' if len(bad) > 5 else ''}", err=True)
        return
    res = _memory_write("dedup", lambda: _cli._store(write=True).fold_concept_dups(dry_run=dry_run),
                        dry_run=dry_run)
    _cli._say_vector_delete_failures(res, "memory dedup")
    verb = "would fold" if res.get("dry_run") else "folded"
    _cli.console.print(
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

    # bug-584 A1 (L519): `--apply` writes subject rows; a store-less dir is refused first.
    root = _cli._memory_write_root() if do_apply else _cli._root()
    _cli._memory_intent("memory_compile")
    kw = dict(k=k, threshold=threshold, threshold_pct=threshold_pct,
              mutual=mutual, beta=beta, gamma=gamma, bridge_min=bridge_min,
              hub_df_frac=hub_df_frac, min_size=min_size, signal=signal,
              max_subjects=max_subjects,
              exclude_mtypes=list(exclude_mtypes) or None)
    try:
        res = _verbs.memory_compile(root, scope=scope, apply=do_apply,
                                    prune=not no_prune, invoked_by="cli",
                                    partition=_cli._resolve_partition(), **kw)
    except _verbs.VerbAbsentError as e:
        click.echo(f"# rmx: {e}; compiling in-process", err=True)
        store = _cli._store(write=True) if do_apply else _cli._read_store()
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
        _cli.console.print_json(json.dumps(plan))
        if not do_apply:
            return

    st, clusters = plan["stats"], plan["clusters"]
    if not as_json:
        if st.get("unembedded"):
            # Loud, not swallowed: an unembedded memory is INVISIBLE to
            # clustering, so a quiet run would under-report coverage.
            _cli.console.print(
                f"[yellow]{st['unembedded']} memory(ies) have no vector[/] — "
                f"excluded from clustering; run `rmx embed` first."
            )
        _cli.console.print(
            f"[dim]scope {res.get('scope', scope)} · "
            f"{st['candidates']} candidates · {st['embedded']} embedded · "
            f"{st.get('concept_space', 0)} informative concepts · "
            f"{st.get('edges', 0)} edges "
            f"({st.get('confirmed', 0)} concept-confirmed, "
            f"{st.get('bridges', 0)} bridges)[/]"
        )
        if not clusters:
            _cli.console.print("[yellow]no clusters[/] — loosen --threshold or "
                          "lower --min-size")
        else:
            t = Table("subject", "size", "evidence (concept, lift)")
            for c in clusters:
                t.add_row(
                    rich_escape(c["label"]), str(c["size"]),
                    rich_escape(", ".join(f'{e["concept"]}×{e["lift"]}'
                                          for e in c["evidence"][:3])) or "—",
                )
            _cli.console.print(t)
        if plan["crosscutting"]:
            _cli.console.print(
                "\n[bold]crosscutting[/] (bridge score = df × idf ÷ spread):")
            for x in plan["crosscutting"]:
                _cli.console.print(f"  {rich_escape(x['concept'])} — {x['spread']} subjects, "
                              f"{x.get('df', 0)} memories "
                              f"(score {x['score']})")
        if plan["unclustered"]:
            _cli.console.print(
                f"\n[dim]{len(plan['unclustered'])} memory(ies) unclustered[/]")
        if st.get("dropped_clusters"):
            _cli.console.print(
                f"[yellow]--max-subjects dropped {st['dropped_clusters']} "
                f"cluster(s) / {st['dropped_members']} member(s)[/]")

    if not do_apply:
        if not as_json:
            _cli.console.print("\n[dim]preview only — re-run with --apply to "
                          "write subjects + part-of edges[/]")
        return

    # R7 (19.4): every count, including what was marked and un-marked stale.
    _cli.console.print(
        f"[green]applied[/] {len(res.get('subjects') or [])} subject(s), "
        f"{res.get('linked', 0)} part-of edge(s) linked, "
        f"{res.get('unlinked', 0)} stale edge(s) unlinked; "
        f"{res.get('stale_new', 0)} marked stale, "
        f"{res.get('stale_unmarked', 0)} un-marked, "
        f"{res.get('stale_total', 0)} stale in scope {res.get('scope', scope)}"
    )
    if res.get("stamp_error"):
        _cli.console.print(f"[yellow]derive stamp `{rich_escape(str(res.get('stamp_pass')))}` "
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
    _cli.console.print(f"[green]index[/] {dest}")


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

    _cli._memory_intent("memory_brief")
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
        # bug-584 A1 (L519): `--save` writes memory rows; a store-less dir is refused first.
        _cli._memory_write_root()
        kw["save"] = True

    res = _verbs.memory(_cli._root(), "brief", **kw)
    briefs = res.get("briefs") or []
    stats = res.get("stats") or {}

    if as_json:
        _cli.console.print_json(json.dumps(res))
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
        _cli.console.print(f"[yellow]{cls}[/] not run — {why}")
    if stats.get("skipped"):
        # Say WHY. "unresolvable ids" was the wrong explanation three rounds
        # running, and a breakdown is what makes a future over-filter visible
        # (ch-bsd r3).
        why = stats.get("skipped_by") or {}
        detail = ", ".join(f"{k}={v}" for k, v in sorted(why.items())) or "?"
        _cli.console.print(f"[yellow]{stats['skipped']} row(s) skipped[/] "
                      f"({detail}) — counted, not dropped")
    if not briefs:
        _cli.console.print("[dim]no briefs[/]")
        return

    rows = briefs[:limit] if limit else briefs
    t = Table("class", "label", "finding", "evidence")
    for b in rows:
        ev = b["evidence"]
        t.add_row(b["class"], b["label"], b["finding"],
                  f"{len(ev)} row(s): " + ",".join(str(e) for e in ev[:4])
                  + ("…" if len(ev) > 4 else ""))
    _cli.console.print(t)
    by = stats.get("by_class") or {}
    _cli.console.print(f"[dim]{len(briefs)} brief(s) over {stats.get('memories', 0)} "
                  f"memories · {by}[/]")
    if res.get("saved"):
        # The write lands on the writer slot; the replica catches up on the next
        # snapshot tick, so an immediately following `memory list` will not show
        # them yet (ch-bsd r1 #m-19). Say so rather than look wrong.
        _cli.console.print(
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
    _cli._memory_intent("memory_bulk_forget")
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
                _local.append(_cli._store())
            return _local[0].bulk_forget_memories(**sel, dry_run=dry)
        return _memory_write("bulk_forget", local, **sel, dry_run=dry, **kw)

    # Always run a dry-run first to drive the confirmation prompt; this both
    # gives the user a real count and short-circuits the confirm when the
    # filter matches nothing. Both calls go through the verb (task 3.4 R3).
    result = _bulk(True)
    count = len(result.get("ids", []))
    by_mtype = result.get("by_mtype", {})
    _cli.console.print(
        f"[bold]bulk-forget preview:[/] {count} memories selected"
    )
    for mt, n in sorted(by_mtype.items()):
        _cli.console.print(f"  {mt}: {n}")

    if count == 0 or dry_run:
        return

    if not yes and not click.confirm(
        f"Delete {count} memories and all their linkages?", default=False,
    ):
        _cli.console.print("[yellow]aborted[/]")
        return

    # The real delete keeps its 600 s: the 271-card viascope cleanup is the
    # size this command exists for, and the verb's write default is 120 s.
    result = _bulk(False, timeout=600.0)
    _cli.console.print(
        f"[green]forgot[/] {result.get('forgotten', 0)} memories{_cli._blocks_said(result)}"
    )
    _cli._say_vector_delete_failures(result, "memory bulk-forget")
