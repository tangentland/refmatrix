"""`forget`, `untrack`, `vacuum`, `prune-noise`, `noise`, `unnoise`, `protect`, `unprotect`, `audit-same-as`: `refmatrix.cli.removal_cmds`, a member of the CLI package (task 29.5, ADR 0006).

Moved out of `cli.py` by `tools/split_module.py` from `tools/split_maps/cli.json`; never
hand-edited in the move. A core name is read late as `_cli.<name>`, so a test's patch on
`refmatrix.cli` reaches this code (ADR 0006 #late-core-list)."""
from __future__ import annotations

import click
from rich.table import Table

from refmatrix import cli as _cli


@_cli.main.command("audit-same-as")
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
    out = _cli._replica_read(lambda st: st.same_as_audit())
    if as_json:
        _cli.console.print_json(data=out)
    else:
        _cli.console.print(f"[bold]same_as edges:[/] {out['edges']}")
        dist = ", ".join(f"{k}→{v}" for k, v in sorted(out["distribution"].items()))
        _cli.console.print(f"variants-per-canonical (size→#canonicals): {dist or '(none)'}")
        if out["divergent_count"]:
            _cli.console.print(
                f"[red]⚠ over-merge tripwire: {out['divergent_count']} edge(s) "
                f"fuse different canonical_names[/]"
            )
            t = Table("variant", "variant_canon", "canonical", "canonical_canon")
            for d in out["divergent"]:
                t.add_row(d["variant"], d["variant_canon"],
                          d["canonical"], d["canonical_canon"])
            _cli.console.print(t)
            if out["divergent_count"] > len(out["divergent"]):
                _cli.console.print(
                    f"[dim]… {out['divergent_count'] - len(out['divergent'])} "
                    f"more not shown[/]"
                )
        else:
            _cli.console.print("[green]✓ no over-merge — every same_as edge unifies "
                          "one identifier[/]")
    if out["divergent_count"]:
        raise SystemExit(1)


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
    _cli.console.print(f"[green]{action}[/] {n} entit{'y' if n == 1 else 'ies'}")
    for name in r.get("names", [])[:20]:
        _cli.console.print(f"  {name}")
    extra = len(r.get("names", [])) - 20
    if extra > 0:
        _cli.console.print(f"  … +{extra} more")


def _curate(action: str, names, like, namespace, kind, *, write: bool = True, **kw) -> dict:
    """One `rmx_curate` call for a curation command (task 3.7 #fam-curation, C2): the
    command parses the selector, CALLS the verb with the CLI's `-p` partition, renders
    the dict. No daemon → the verb's in-process write; busy / refused → the verb's words.

    `write` (every flag command, and `forget` without `--dry-run`) takes the store through
    `_memory_write_root`, so from a store-less dir other than the home dir the command is
    refused with L516's line before the verb runs (bsd-0930 B3, bug-597, L525): before, it
    resolved `_root()`, the global store there, and `rmx forget <name> -y` deleted global
    memory rows. `forget`'s preview passes `write=not dry_run`, so the refusal comes before
    any preview or prompt; `--dry-run` writes nothing and keeps `_root()` (A1 (7))."""
    from refmatrix import verbs as _verbs
    root = _cli._memory_write_root() if write else _cli._root()
    try:
        return _verbs.curate(root, action=action, names=list(names) or None, like=like,
                             namespace=namespace, kind=kind, partition=_cli._resolve_partition(),
                             **kw)
    except _verbs.VerbError as e:
        raise click.ClickException(str(e)) from e


@_cli.main.command("protect")
@click.argument("names", nargs=-1)
@_selector_opts
def protect_cmd(names, like, namespace, kind):
    """Pin entities (protected=1) so prune-noise / vacuum never reap them.

        rmx protect MyConcept                 # by name
        rmx protect --namespace query         # every learned query/* concept
        rmx protect --like 'src/%' --kind code
    """
    _report_flag("protected", _curate("protect", names, like, namespace, kind))


@_cli.main.command("unprotect")
@click.argument("names", nargs=-1)
@_selector_opts
def unprotect_cmd(names, like, namespace, kind):
    """Clear protected so an entity can be pruned or forgotten."""
    _report_flag("unprotected", _curate("unprotect", names, like, namespace, kind))


@_cli.main.command("noise")
@click.argument("names", nargs=-1)
@_selector_opts
def noise_cmd(names, like, namespace, kind):
    """Flag entities as noise (hidden from default queries; reaped by
    prune-noise --drop unless also protected)."""
    _report_flag("flagged noise", _curate("noise", names, like, namespace, kind))


@_cli.main.command("unnoise")
@click.argument("names", nargs=-1)
@_selector_opts
def unnoise_cmd(names, like, namespace, kind):
    """Clear the noise flag."""
    _report_flag("cleared noise", _curate("unnoise", names, like, namespace, kind))


@_cli.main.command("forget")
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
    # The write's store is resolved first (`write=not dry_run`): a store-less refusal comes
    # before the preview and the prompt (bug-597).
    preview = _curate("forget", names, like, namespace, kind, write=not dry_run, dry_run=True)
    matched = preview.get("names", [])
    if not matched:
        _cli.console.print("[dim]no matching entities[/]")
        return
    if dry_run:
        _cli.console.print(f"[yellow]would forget[/] {len(matched)}:")
        for name in matched[:50]:
            _cli.console.print(f"  {name}")
        if len(matched) > 50:
            _cli.console.print(f"  … +{len(matched) - 50} more")
        return
    if not yes:
        _cli.console.print(f"[red]forget {len(matched)} entit"
                      f"{'y' if len(matched) == 1 else 'ies'}?[/]")
        for name in matched[:20]:
            _cli.console.print(f"  {name}")
        if len(matched) > 20:
            _cli.console.print(f"  … +{len(matched) - 20} more")
        click.confirm("proceed", abort=True)
    r = _curate("forget", names, like, namespace, kind, dry_run=False, broad=True)
    _cli._say_vector_delete_failures(r, "forget")
    _cli.console.print(f"[red]forgot[/] {r.get('forgotten', 0)} entities{_cli._blocks_said(r)}")


@_cli.main.command("untrack")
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
    s = _cli._store(write=True)
    preview = s.untrack_by_path(like=like, paths=list(paths) or None,
                                dry_run=True)
    matched = preview.get("paths", [])
    n_ent = preview.get("entities_purged", 0)
    if not matched:
        _cli.console.print("[dim]no tracked files match[/]")
        return
    summary = (f"{len(matched)} file{'' if len(matched) == 1 else 's'} "
               f"({n_ent} entit{'y' if n_ent == 1 else 'ies'})")
    if dry_run:
        _cli.console.print(f"[yellow]would untrack[/] {summary}:")
        _print_paths(matched, 50)
        return
    if not yes:
        _cli.console.print(f"[red]untrack {summary}?[/]")
        _print_paths(matched, 20)
        click.confirm("proceed", abort=True)
    r = s.untrack_by_path(like=like, paths=list(paths) or None, dry_run=False)
    _cli.console.print(f"[red]untracked[/] {r.get('files_untracked', 0)} files, "
                  f"purged {r.get('entities_purged', 0)} entities")
    _cli._say_vector_delete_failures(r, "untrack")


def _print_paths(paths, limit):
    for pth in paths[:limit]:
        _cli.console.print(f"  {pth}")
    if len(paths) > limit:
        _cli.console.print(f"  … +{len(paths) - limit} more")


@_cli.main.command()
def vacuum():
    """Drop empty concepts and tracked files that no longer exist."""
    out = _cli._store(write=True).vacuum()
    _cli._say_vector_delete_failures(out, "vacuum")
    _cli.console.print(
        f"[green]vacuumed[/] dropped {out['concepts_dropped']} empty concepts, "
        f"purged {out['files_purged']} missing files"
    )


@_cli.main.command("prune-noise")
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
    out = _cli._store(write=True).prune_noise(
        namespaces=tuple(namespace), min_df=min_df,
        max_df_ratio=max_df_ratio, drop=drop,
    )
    _cli._say_vector_delete_failures(out, "prune-noise")
    if drop:
        _cli.console.print(
            f"[green]dropped[/] {out['dropped']} concepts "
            f"(kept {out['kept']} of {out['total_seen']} in "
            f"{','.join(namespace)} namespaces) | "
            f"min_df={out['min_df']} max_df={out['max_df']}"
        )
    else:
        _cli.console.print(
            f"[green]marked[/] {out['marked']} noise / "
            f"[yellow]unmarked[/] {out['unmarked']} "
            f"(kept {out['kept']} of {out['total_seen']} in "
            f"{','.join(namespace)} namespaces) | "
            f"min_df={out['min_df']} max_df={out['max_df']} | "
            f"queries hide these by default; pass --full to include"
        )
