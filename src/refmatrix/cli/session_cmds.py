"""`session`, `task`, `cctree`: `refmatrix.cli.session_cmds`, a member of the CLI package (task 29.5, ADR 0006).

Moved out of `cli.py` by `tools/split_module.py` from `tools/split_maps/cli.json`; never
hand-edited in the move. A core name is read late as `_cli.<name>`, so a test's patch on
`refmatrix.cli` reaches this code (ADR 0006 #late-core-list)."""
from __future__ import annotations

import json
import os
from pathlib import Path
import click
from refmatrix.store import Store
from refmatrix import graphread as _graphread

from refmatrix import cli as _cli


@_cli.main.group()
def task():
    """Pushdown task stack — track interrupted work when tangents get
    explored. Push snapshots the current focus; pop restores it."""


def _task_verb(action: str, *, session: "str | None" = None, **kw) -> dict:
    """Every `rmx task` subcommand is a render over verbs.task — the same
    ring (`verbs.resolve_session_source`, purpose by action) reads and writes."""
    from refmatrix import verbs as _verbs
    try:
        return _verbs.task(_cli._root(), action=action,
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
    _cli.console.print(f"[green]▸[/] {r['current']}  [dim]depth={r['depth']}[/]")


@task.command("pop")
@click.argument("selector", required=False)
def task_pop(selector):
    """Pop a stash and restore ITS focus (git-stash semantics). Default = top;
    SELECTOR (a 1-based index from `task list`, or a desc substring) pops out
    of order."""
    r = _task_verb("pop", selector=selector)
    if r["popped"] is None:
        msg = r.get("error") or "task stack empty"
        _cli.console.print(f"[yellow]{msg}[/]")
        return
    _cli.console.print(f"[green]✓[/] resumed: {r['popped']}  [dim]depth={r['depth']}[/]")
    if r.get("restored_focus"):
        _cli.console.print(f"  [dim]focus: {', '.join(r['restored_focus'][:8])}[/]")


@task.command("list")
@click.option("-s", "--session", default=None,
              help="Session id to read. Default: active Claude session.")
def task_list(session):
    """Show the stash stack with 1-based indices (top = 1 = most recent)."""
    stack = _task_verb("list", session=session)["tasks"]
    if not stack:
        _cli.console.print("[yellow]no tasks[/]")
        return
    for i, t in enumerate(reversed(stack), 1):
        marker = "[green]▸[/]" if i == 1 else " "
        _cli.console.print(f"{marker} [bold]{i}[/] {t['desc']}  [dim]{t['ts']}[/]")


@task.command("current")
@click.option("-s", "--session", default=None,
              help="Session id to read. Default: active Claude session.")
def task_current(session):
    """Show the current (top) task."""
    t = _task_verb("current", session=session)["current"]
    _cli.console.print(t["desc"] if t else "[yellow](none)[/]")


@task.command("swap")
def task_swap():
    """Swap the top two tasks."""
    r = _task_verb("swap")
    _cli.console.print(f"[green]current:[/] {r['current']}" if r["swapped"]
                  else "[yellow]need ≥2 tasks to swap[/]")


def _encode_claude_project_dir(cwd: Path) -> str:
    """Replicate Claude Code's project-dir slug encoder. Used to find the
    `~/.claude/projects/<slug>/` directory matching the current cwd.

    Claude Code maps both `/` and `_` to `-` in the directory name, so the
    encoding is lossy in reverse — but for lookups (cwd known) it's exact."""
    return str(cwd).replace("/", "-").replace("_", "-")


@_cli.main.group("session")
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
    from refmatrix import retention

    # Task 33.2 D8 (bug-524's cap): the indexer's launchd logs, first thing at start
    for line in retention.cap_launchd_logs(_cli._root(), "session-indexer"):
        click.echo(f"session ingest: launchd log: {line}", err=True)

    # bug-584 (L516): session cards are memory rows; indexing them from a store-less dir is
    # refused (`--no-index` writes no row, so it keeps the plain root).
    root = _cli._root() if no_index else _cli._memory_write_root()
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
        _cli.console.print("[yellow]no session JSONLs found[/]")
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
                    _cli.console.print(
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
                        _cli.console.print(f"  skip {session_id} (hash match) [raw: {_st}]")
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
            _cli.console.print(
                f"  card {session_id}: {data.turn_count} turns, "
                f"{data.user_prompt_count} prompts, "
                f"{len(data.files_touched)} files"
            )

    _cli.console.print(
        f"cards: built={len(built)} skipped={skipped} "
        f"active-skipped={active_skipped} total_jsonl={len(jsonls)}"
    )
    if link_counts:
        _cli.console.print("raw transcripts protected (hard links, 0 bytes): "
                      + " ".join(f"{k}={v}" for k, v in sorted(link_counts.items())))
    # A protection failure is never silent: the source may be the only copy.
    for failure in link_failures:
        _cli.console.print(f"[red]raw link FAILED[/] {failure}")

    def _index() -> None:
        if no_index:
            # Cards on disk, store untouched: nothing was derived, so nothing is
            # stamped (task 15.4). A stamp here would claim a sessions graph that
            # this run deliberately did not build.
            return

        # Route through ingest_gmd with as_memory=True + sessions partition.
        partition = (
            _cli._partition_override
            or os.environ.get("RMX_PARTITION")
            or _cli._sessions_partition_default()
        )
        if not built:
            # Every card already matched its content hash. The sessions graph IS
            # the product of this code — a derive that changed nothing is still a
            # derive (task 15.2), and NOT stamping here would leave a fully
            # current partition reading as never-derived forever, since the next
            # run skips the same cards again.
            _cli._stamp_derive_pass(root, partition, "sessions",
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
            _cli.console.print(resp["result"]["report"])
            # At the END, and only on a clean return: the raise above leaves the
            # previous stamp standing rather than claiming a derive that failed.
            _cli._stamp_derive_pass(root, partition, "sessions",
                               duration_s=_time.time() - now)
            return

        files = collect_gmd_files([cards_dir])
        if not files:
            _cli.console.print("[yellow]no cards to index[/]")
            return
        s = _cli._store()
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
        _cli.console.print(stats.report())
        _cli._stamp_derive_pass(root, partition, "sessions",
                           duration_s=_time.time() - now)


    _index()
    # The cards were indexed; a failed raw-transcript link still fails the command (bug-096's
    # census, fix-g1): `rmx reingest`'s sessions step and a hook loop read exit 0 as done, and
    # an unprotected transcript may be the only copy.
    if link_failures:
        raise click.ClickException(
            f"session ingest: {len(link_failures)} raw transcript link(s) FAILED: "
            + "; ".join(link_failures))

def _session_partition() -> str:
    """Resolve the partition for session ops. Explicit -p / RMX_PARTITION
    wins; otherwise default to sessions-<project>."""
    return (
        _cli._partition_override
        or os.environ.get("RMX_PARTITION")
        or _cli._sessions_partition_default()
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
        return _verbs.session(_cli._root(), partition=_session_partition(), **kw)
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
        _cli.console.print("[yellow]no matching sessions[/]")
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
    _cli.console.print(t)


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
        res = _verbs.session(_cli._root(), action="show", session_id=session_id,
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
        _cli.console.print(f"[bold cyan]Session {data.session_id}[/]")
        _cli.console.print(
            f"[dim]{data.started} → {data.ended}  "
            f"branch={data.branch}  turns={data.turn_count}[/]"
        )
        _cli.console.print()
        _cli.console.print("[bold]User prompts:[/]")
        for p in data.user_prompts:
            _cli.console.print(f"  • {p}")
        _cli.console.print()
        _cli.console.print("[bold]Assistant decisions:[/]")
        for d in data.assistant_decisions:
            _cli.console.print(d)
            _cli.console.print()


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
        _cli.console.print("[yellow]no sessions matching[/]")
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
    _cli.console.print(t)
    _cli.console.print(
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
        _cli.console.print("[yellow]no sessions matching[/]")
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

    _cli.console.print(f"[bold]sessions:[/] {len(filtered)}")
    _cli.console.print(f"[bold]total turns:[/] {total_turns}")
    _cli.console.print(f"[bold]total user prompts:[/] {total_prompts}")
    if branch_counter:
        _cli.console.print(
            "[bold]branches:[/] "
            + ", ".join(f"{b}({n})" for b, n in branch_counter.most_common(5))
        )
    if project_counter:
        _cli.console.print(
            "[bold]projects:[/] "
            + ", ".join(
                f"{p.split('/')[-1]}({n})"
                for p, n in project_counter.most_common(5)
            )
        )
    if model_counter:
        _cli.console.print(
            "[bold]models:[/] "
            + ", ".join(f"{m}({n})" for m, n in model_counter.most_common())
        )
    if files_counter:
        _cli.console.print("[bold]top files touched:[/]")
        for f, n in files_counter.most_common(10):
            _cli.console.print(f"  {n:>3} × {f}")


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
    root = _cli._root()
    rmx = _cli._plist_rmx()
    if check_only:
        ok, why = sl.check(root, rmx=rmx)
        if ok:
            _cli.console.print(f"[green]session plist in sync[/] {sl.plist_path(root)}")
            return
        if lc.reason_kind(why) == "identity":
            _cli.console.print(f"[red]binary not verified[/] — {why}")
            raise SystemExit(1)
        _cli.console.print(f"[red]session plist DRIFT[/] {why}")
        _cli.console.print("fix: `rmx session launchctl install --force` (or `rmx hub relaunch-fleet`)")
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
    _cli.console.print(f"[green]installed[/] {p}")
    flags = sl.installed_flags(root)
    step = flags["interval_seconds"] // 60
    minutes = ",".join(str(m) for m in range(flags["offset_minutes"], 60, step))
    _cli.console.print(
        f"label: {sl.label_for_root(root)}  "
        f"every {step} min at minutes {minutes}  "
        f"all_projects: {all_projects}"
    )


@session_launchctl_grp.command("uninstall")
def session_launchctl_uninstall():
    """Bootout + remove the session-indexer LaunchAgent."""
    from refmatrix import session_launchctl as sl
    root = _cli._root()
    try:
        removed = sl.uninstall(root)
    except RuntimeError as e:
        raise click.ClickException(str(e))
    if removed:
        _cli.console.print(f"[yellow]uninstalled[/] {sl.plist_path(root)}")
    else:
        _cli.console.print("[dim]no session-indexer agent to remove[/]")


@session_launchctl_grp.command("status")
def session_launchctl_status():
    """Report whether the session-indexer agent is installed + loaded."""
    from refmatrix import session_launchctl as sl
    root = _cli._root()
    p = sl.plist_path(root)
    inst = sl.is_installed(root)
    loaded = sl.is_loaded(root) if inst else False
    _cli.console.print(f"plist:     {p}")
    _cli.console.print(f"label:     {sl.label_for_root(root)}")
    _cli.console.print(f"installed: {'[green]yes[/]' if inst else '[red]no[/]'}")
    _cli.console.print(f"loaded:    {'[green]yes[/]' if loaded else '[red]no[/]'}")


@_cli.main.command("cctree", context_settings={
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
