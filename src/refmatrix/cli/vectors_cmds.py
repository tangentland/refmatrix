"""`embed`, `search-dense`: `refmatrix.cli.vectors_cmds`, a member of the CLI package (task 29.5, ADR 0006).

Moved out of `cli.py` by `tools/split_module.py` from `tools/split_maps/cli.json`; never
hand-edited in the move. A core name is read late as `_cli.<name>`, so a test's patch on
`refmatrix.cli` reaches this code (ADR 0006 #late-core-list)."""
from __future__ import annotations

import os
import click
from rich.table import Table

from refmatrix import cli as _cli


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


@_cli.main.command("embed")
@click.option(
    "--kinds", "-k", multiple=True, callback=_cli._split_kinds,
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

    root = _cli._root()
    selected = list(kinds) if kinds else list(_cli._DEFAULT_EMBED_KINDS)

    if gc_mode:
        args = {
            "kinds": selected if kinds else None,
            "dry_run": dry_run,
            "partition": _cli._resolve_partition(),
        }
        if daemon_mod.ping(root):
            resp = daemon_mod.call(root, "embed_gc", args, timeout=300.0)
            if not resp.get("ok"):
                raise click.ClickException(resp.get("error", "daemon error"))
            result = resp["result"]
        else:
            from refmatrix.daemon import _op_embed_gc
            with _cli._inproc_daemon(root, _cli._store()) as d:
                result = _op_embed_gc(d, args)
            if result.get("ok") is False:
                raise click.ClickException(result.get("error", "gc failed"))
        by_kind = result.get("by_kind", {})
        if not by_kind:
            _cli.console.print("[yellow]no lance datasets found[/]")
            return
        total_orphans = sum(r["orphans"] for r in by_kind.values())
        total_missing = sum(r.get("missing", 0) for r in by_kind.values())
        tag = "would drop" if dry_run else "dropped"
        for kind, r in sorted(by_kind.items()):
            _cli.console.print(
                f"  {kind}: {tag}={r['orphans']} kept={r['kept']} "
                f"re-queued={r.get('missing', 0)}"
            )
        _cli.console.print(
            f"[{'yellow' if dry_run else 'green'}]total {tag}: "
            f"{total_orphans}[/]"
        )
        if total_missing:
            # The inverse leak: rows claiming a vector Lance never had. They
            # are invisible to `embed` until the stamp is cleared, so say it
            # out loud and name the follow-up rather than fixing it silently.
            _cli.console.print(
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
        plan.append((_cli._resolve_partition(), other_kinds))
    if mem_kinds:
        # Explicit -p / RMX_PARTITION wins for the memory kind too --
        # mirroring the as-memory ingest rule. Without this, an eval store
        # whose dir name differs from its pinned partition (memaware-coref
        # pinned to `memaware`) gets `embed --kinds memory` walking the
        # dir-named partition: 0 rows, exit 0, "done embedded=0" -- a no-op
        # wearing a success suit, and dense recall silently empty.
        if _cli._partition_override or os.environ.get("RMX_PARTITION"):
            mp = _cli._resolve_partition()
        else:
            mp = _cli._memory_partition_default()
        # On a post-merge host the memory partition IS the project partition;
        # fold rather than embed the same partition twice.
        folded = next((i for i, (p, _) in enumerate(plan) if p == mp), None)
        if folded is not None:
            plan[folded] = (mp, plan[folded][1] + mem_kinds)
        else:
            plan.append((mp, mem_kinds))

    if not daemon_mod.ping(root):
        _cli.console.print(
            "[yellow]no daemon up — embed runs faster through `rmx daemon start` "
            "so the model stays loaded between calls.[/]"
        )

    total_embedded = 0
    total_degraded: dict[str, int] = {}
    for part, part_kinds in plan:
        _cli.console.print(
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
                with _cli._inproc_daemon(root, _cli._store()) as d:
                    result = _op_embed(d, args)
            if result.get("ok") is False:
                raise click.ClickException(result.get("error", "embed failed"))
            embedded = int(result.get("embedded", 0))
            remaining = int(result.get("remaining", 0))
            for reason, n in (result.get("degraded") or {}).items():
                total_degraded[reason] = total_degraded.get(reason, 0) + int(n)
            total_embedded += embedded
            _cli.console.print(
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
                _cli.console.print(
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
            _cli._stamp_derive_pass(root, part, "embed")

    _cli.console.print(
        f"[green]done[/] embedded={total_embedded} kinds={','.join(selected)}"
    )
    line = _degraded_embed_line(total_degraded)
    if line:
        _cli.console.print(line)


@_cli.main.command("search-dense")
@click.argument("query")
@click.option("-k", "--k", default=10, show_default=True, help="Top-k hits.")
@click.option(
    "--kinds", "-K", multiple=True, callback=_cli._split_kinds,
    help="Restrict to kinds. Repeat the flag or pass a comma-separated "
         "list (`-K memory,doc`). Default: all kinds with vectors.",
)
def search_dense_cmd(query, k, kinds):
    """Dense ANN search via Lance. Embeds QUERY with the same model
    used at index time, then returns top-k entities sorted by L2
    distance ascending."""
    res = _cli._graph_verb(action="dense", query=query, k=k, kinds=list(kinds) or None)
    for w in res.get("warnings") or []:
        click.echo(f"rmx search-dense: {w}", err=True)
    hits = res.get("hits") or []
    if not hits:
        _cli.console.print("[yellow]no hits[/]")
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
    _cli.console.print(table)
