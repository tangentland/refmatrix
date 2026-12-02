"""`hub`, `bus`, `schedule`, `ui`, `projects`, `mcp`, `curator`, `refine`: `refmatrix.cli.hub_cmds`, a member of the CLI package (task 29.5, ADR 0006).

Moved out of `cli.py` by `tools/split_module.py` from `tools/split_maps/cli.json`; never
hand-edited in the move. A core name is read late as `_cli.<name>`, so a test's patch on
`refmatrix.cli` reaches this code (ADR 0006 #late-core-list)."""
from __future__ import annotations

import json
import os
from pathlib import Path
import click
from rich.table import Table

from refmatrix import cli as _cli


@_cli.main.command("ui")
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
        _cli.console.print("[dim]starting hub…[/]")
        hub_mod.spawn_hub(port=port, host=host)
    if not hub_mod.is_running():
        raise click.ClickException(f"hub failed to start (see {hub_mod.hub_log_path()})")
    url = f"http://{host}:{port}"
    _cli.console.print(f"[green]refmatrix hub UI[/] → {url}")
    if not no_browser:
        import webbrowser
        webbrowser.open(url)


@_cli.main.group()
def bus():
    """Agent message bus (hub-hosted). Intra-project (proj:<name>:<topic>) +
    inter-project (global:<topic>) pub/sub for live agent coordination."""


def _require_hub():
    from refmatrix import hub as hub_mod
    if not hub_mod.is_running():
        raise click.ClickException("hub not running — start it with `rmx hub start`")
    return hub_mod


@_cli.main.group("refine")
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
        return _verbs.refine(_cli._root(), **kw)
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
        _cli.console.print_json(json.dumps(res))
        return
    if not total:
        _cli.console.print(f"[dim]no {status} candidates[/]")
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
    _cli.console.print(t)
    if len(shown) < total:
        # Never let a -n cap read as "that is all there is".
        _cli.console.print(f"[dim]showing {len(shown)} of {total}; -n 0 for all[/]")


@refine_grp.command("show")
@click.argument("cand_id")
def refine_show(cand_id):
    """Show one candidate in full, including the body that would be written."""
    c = _refine_verb(action="show", cand_id=cand_id)["candidate"]
    sug = c.get("suggested") or {}
    _cli.console.print(f"[bold]{c['id']}[/]  [dim]{c.get('ts', '')}[/]  "
                  f"status=[magenta]{c.get('status')}[/]")
    _cli.console.print(f"  scope={c.get('scope')} project={c.get('project')} "
                  f"channel={c.get('channel')} origin={c.get('origin')}")
    _cli.console.print(f"  → memory [bold]{sug.get('name')}[/] "
                  f"mtype={sug.get('mtype')} tags={sug.get('tags') or []}")
    if c.get("memory_id"):
        _cli.console.print(f"  written as entity {c['memory_id']}")
    _cli.console.print()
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
            _cli.console.print(f"[green]accepted[/] {c['id']} → "
                          f"{sug.get('name')} (entity {r.get('memory_id')})")
        else:
            # Report per-candidate and keep going: a batch that dies on the
            # first already-accepted id would strand the rest.
            _cli.console.print(f"[red]failed[/] {c['id']}: "
                          f"{r.get('error', 'unknown error')}")
    _cli.console.print(f"[dim]{ok}/{len(cand_ids)} accepted[/]")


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
            _cli.console.print(f"[yellow]rejected[/] {c['id']}")
        else:
            _cli.console.print(f"[red]failed[/] {c['id']}: "
                          f"{r.get('error', 'unknown error')}")
    _cli.console.print(f"[dim]{ok}/{len(cand_ids)} rejected[/]")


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
    _cli.console.print(f"[green]published[/] {r['message']['id']} → {channel}")


@bus.command("sub")
@click.argument("channels", nargs=-1, required=True)
@click.option("--history", "-H", type=int, default=0,
              help="Replay the last N messages before streaming (single exact channel).")
def bus_sub(channels, history):
    """Subscribe and stream messages (Ctrl-C to stop). Patterns: exact,
    `prefix:` or `prefix*`, or `*` for everything."""
    hub_mod = _require_hub()
    _cli.console.print(f"[dim]subscribed to {', '.join(channels)} — Ctrl-C to stop[/]")
    try:
        for m in hub_mod.subscribe_stream(list(channels), history=history):
            who = m.get("from", "?")
            proj = f" [{m['project']}]" if m.get("project") else ""
            _cli.console.print(f"[dim]{m['ts']}[/] [cyan]{m['channel']}[/] "
                          f"[bold]{who}[/]{proj} [magenta]{m['type']}[/]: {m['body']}")
    except KeyboardInterrupt:
        _cli.console.print("\n[dim]unsubscribed[/]")
    except (ConnectionError, OSError) as e:
        raise click.ClickException(f"bus connection lost: {e}")


@bus.command("channels")
@click.option("--glob", default=None, help="Filter channels by glob (proj:*, proj:cliquedb:*).")
def bus_channels(glob):
    """List channels with message counts."""
    chans = _bus_verb("bus_channels", glob=glob).get("channels", [])
    if not chans:
        _cli.console.print("[yellow]no channels yet[/]")
        return
    t = Table("channel", "messages")
    for c in chans:
        t.add_row(c["channel"], str(c["messages"]))
    _cli.console.print(t)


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
        _cli.console.print(f"[dim]{m['ts']}[/] [bold]{who}[/] [magenta]{m['type']}[/] "
                      f"[dim]#{m['id']}[/]: {m['body']}")


def _bus_verb(name: str, *args, **kw) -> dict:
    """Every `rmx bus` subcommand renders over its verb (sender resolution
    lives in verbs._bus_sender: explicit → $RMX_AGENT → project → host)."""
    from refmatrix import verbs as _verbs
    try:
        return getattr(_verbs, name)(_cli._root(), *args, **kw)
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
        _cli.console.print("[dim]no unread messages[/]")
        return
    for m in msgs:
        who = m.get("from", "?")
        proj = f" [{m['project']}]" if m.get("project") else ""
        _cli.console.print(f"[dim]{m['ts']}[/] [cyan]{m['channel']}[/] [bold]{who}[/]{proj} "
                      f"[magenta]{m['type']}[/] [dim]#{m['id']}[/]: {m['body']}")
    tail = " (peek — cursor unchanged)" if peek else ""
    _cli.console.print(f"[dim]{len(msgs)} message(s){tail}[/]")


@bus.command("mark-read")
@click.argument("channel")
@click.option("--from", "agent", default=None, help="Agent whose cursor to set.")
@click.option("--upto-seq", type=int, default=None,
              help="Cursor position; default = channel max (mark everything read).")
def bus_mark_read(channel, agent, upto_seq):
    """Mark a channel read up to a point (default: everything)."""
    r = _bus_verb("bus_mark_read", channel, agent=agent, upto_seq=upto_seq)
    _cli.console.print(f"[green]marked read[/] {channel} → seq {r.get('last_seq')}")


@bus.command("delete")
@click.argument("msg_id")
def bus_delete(msg_id):
    """Soft-delete a message by id (hidden from history/read, recoverable until purge)."""
    r = _bus_verb("bus_delete", msg_id)
    if r.get("deleted"):
        _cli.console.print(f"[green]deleted[/] {msg_id}")
    else:
        _cli.console.print(f"[yellow]not found or already deleted[/] {msg_id}")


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
    _cli.console.print(f"[green]archived[/] {r.get('archived', 0)} message(s)")


@bus.command("unarchive")
@click.argument("msg_id")
def bus_unarchive(msg_id):
    """Restore an archived message to active."""
    r = _bus_verb("bus_unarchive", msg_id)
    _cli.console.print(f"[green]restored[/] {msg_id}" if r.get("restored")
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
    _cli.console.print(f"[green]purged[/] {r.get('purged', 0)} row(s)")


@bus.command("stats")
@click.option("--from", "agent", default=None,
              help="Include unread counts for this agent (default: $RMX_AGENT or host).")
def bus_stats(agent):
    """Per-status totals + per-channel breakdown (+ unread counts)."""
    r = _bus_verb("bus_stats", agent=agent)
    totals = r.get("totals", {})
    _cli.console.print("[bold]totals[/] " +
                  (", ".join(f"{k}={v}" for k, v in totals.items()) or "empty"))
    unread = r.get("unread", {})
    t = Table("channel", "active", "archived", "deleted", "unread")
    for c in r.get("channels", []):
        t.add_row(c["channel"], str(c["messages"]), str(c.get("archived", 0)),
                  str(c.get("deleted", 0)), str(unread.get(c["channel"], 0)))
    _cli.console.print(t)


@_cli.main.command("mcp")
def mcp_cmd():
    """Run the refmatrix MCP server over stdio. Configure in Claude Code as an
    MCP server with command `rmx mcp` — Claude then calls where/context/
    memory_recall/query/bus/queues/focus as native tools."""
    from refmatrix.mcp import serve_stdio
    serve_stdio()


@_cli.main.group()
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
    secs = _cli._parse_duration(every)
    if not secs:
        raise click.ClickException(f"bad interval: {every}")
    sch.add_job(_cli._root(), op, int(secs))
    _cli.console.print(f"[green]scheduled[/] {op} every {every} for {_cli._root().parent.name}")


@schedule.command("list")
def schedule_list():
    """Show all scheduled jobs across projects."""
    from refmatrix import scheduler as sch
    data = sch.load_schedule()
    if not data:
        _cli.console.print("[yellow]no scheduled jobs[/]")
        return
    t = Table("project", "op", "every (s)")
    for root, ops in data.items():
        for op, interval in ops.items():
            t.add_row(Path(root).parent.name, op, str(interval))
    _cli.console.print(t)


@schedule.command("remove")
@click.argument("op")
def schedule_remove(op):
    """Remove a scheduled OP for the current project."""
    from refmatrix import scheduler as sch
    if sch.remove_job(_cli._root(), op):
        _cli.console.print(f"[green]removed[/] {op}")
    else:
        _cli.console.print(f"[yellow]no such job:[/] {op}")


@_cli.main.group()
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
    from refmatrix import verbs_host  # noqa: F401 -- the verb host registers (ADR 0008)
    # FIRST: every child this hub spawns (the UI's `-m refmatrix.cli daemon
    # launchctl install`, the scheduler, the detached fork) inherits the
    # binary the hub runs (ch-bsd plan-4 r6 #b-1; task 4.6 R6-1).
    _lc.export_service_binary(log=lambda m: click.echo(m, err=True))
    port = port or hub_mod.DEFAULT_PORT
    if no_detach:
        hub_mod.Hub(port=port).run(host=host, serve_http=not no_http)
        return
    if hub_mod.is_running():
        _cli.console.print(f"[yellow]hub already running[/] pid={hub_mod.hub_pid()}")
        return
    # A foreign process on the port (orphaned uvicorn from a hub whose control
    # socket died) blocks startup — uvicorn can't bind, the hub self-stops, and
    # the user sees a confusing "started then gone". Catch it before spawning.
    orphan = hub_mod._pid_on_port(port)
    if orphan:
        _cli.console.print(f"[red]port {port} is held by pid {orphan}[/] but no live "
                      f"hub answers — run `rmx hub stop` to reap it, then retry")
        return
    pid = hub_mod.spawn_hub(port=port, host=host)
    if hub_mod.is_running():
        _cli.console.print(f"[green]hub started[/] pid={pid} http://{host}:{port}")
    else:
        _cli.console.print(f"[red]hub failed to start[/] (see {hub_mod.hub_log_path()})")


@hub.command("stop")
def hub_stop():
    """Stop the hub."""
    from refmatrix import hub as hub_mod
    if hub_mod.stop_hub():
        _cli.console.print("[green]hub stopped[/]")
    else:
        _cli.console.print("[yellow]hub did not stop cleanly[/]")


def _hub_resolve_root(target: "str | None") -> Path:
    """Resolve a pause/resume TARGET to a store root. Accepts a project name
    (matched against discovered stores), a path, or nothing (cwd project)."""
    from refmatrix import discovery
    if not target:
        return _cli._root()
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
    _cli.console.print(f"[green]watchdog paused[/] {root} {when}")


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
    _cli.console.print(f"[green]watchdog resumed[/] {root}"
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
    rmx = _cli._plist_rmx()
    if do_check:
        ok, why = launchctl.check_hub(rmx=rmx, port=port, host=host)
        if ok:
            _cli.console.print("[green]hub plist in sync[/]")
            return
        if launchctl.reason_kind(why) == "identity":
            _cli.console.print(f"[red]binary not verified[/] — {why}")
            raise SystemExit(1)
        raise click.ClickException(why)
    try:
        p = launchctl.install_hub(port=port, host=host, force=force,
                                  rmx=rmx, allow_dev=allow_dev)
    except Exception as e:
        raise click.ClickException(str(e))
    _cli.console.print(f"[green]hub supervised[/] {launchctl.HUB_LABEL}\n[dim]{p}[/]")


@hub_launchctl.command("uninstall")
def hub_launchctl_uninstall():
    """Unload + remove the hub LaunchAgent."""
    from refmatrix import launchctl
    if launchctl.uninstall_hub():
        _cli.console.print("[green]hub LaunchAgent removed[/]")
    else:
        _cli.console.print("[yellow]no hub LaunchAgent to remove[/]")


@hub_launchctl.command("status")
def hub_launchctl_status():
    """Show hub LaunchAgent status."""
    from refmatrix import launchctl
    st = launchctl.hub_status()
    dot = "[green]●[/]" if st["loaded"] else "[red]●[/]"
    _cli.console.print(f"{dot} {st['label']}  installed={st['installed']} "
                  f"loaded={st['loaded']}")
    _cli.console.print(f"[dim]{st['plist_path']}[/]")
    # A check nobody runs is a check that does not exist: the daemon plists
    # are compared on every relaunch-fleet and the hub's was compared by
    # nothing at all (bug-028). Drift is LOUD here, never a silent pass.
    # An identity objection is NOT drift (r5 #m-1): the binary cannot be
    # verified, so the plist was not compared at all.
    if st["installed"]:
        try:
            rmx = launchctl._rmx_path()
        except FileNotFoundError as e:
            _cli.console.print(f"[yellow]plist not checked[/] — {e}")
            return
        ok, why = launchctl.check_hub(rmx=rmx)
        if ok:
            _cli.console.print("[green]plist in sync with its render[/]")
        elif launchctl.reason_kind(why) == "identity":
            _cli.console.print(f"[yellow]binary not verified[/] — {why}")
        else:
            _cli.console.print(f"[yellow]plist drift[/] — {why}")


@hub.command("status")
@click.option("--json", "as_json", is_flag=True,
              help="Print the hub's status record (`hub_info` fields included) as JSON and "
                   "exit 0, running or not (task 24.3 AC-1).")
def hub_status(as_json):
    """Show hub + supervised-store health."""
    from refmatrix import hub as hub_mod
    st = hub_mod.status()
    if as_json:
        click.echo(json.dumps(st, indent=2, default=str))
        return
    if not st["running"]:
        _cli.console.print("[yellow]hub not running[/]")
        _cli.console.print(f"[dim]start with `rmx hub start` ({st['sock']})[/]")
        return
    _cli.console.print(f"[green]hub running[/] pid={st.get('pid')} "
                  f"port={st.get('port')} registry={st.get('registry_size')}")
    if st.get("identity_error"):
        # the hub's own fallback identity is a guess, not a verification
        _cli.console.print(
            f"code: {st.get('code_path')}  [yellow][UNVERIFIED][/] — hub could "
            f"not compute its identity: {st['identity_error']}")
    elif st.get("code_path"):
        _cli._print_code_identity(st["code_path"], bool(st.get("dev_tree")), st)
    resp = hub_mod.rpc("health")
    if resp.get("ok"):
        health = resp["result"]["health"]
        if not health:
            _cli.console.print("[dim]no health samples yet[/]")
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
            _cli.console.print(f"  {dot} {root}  policy={h['policy']} "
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
    rmx = rmx_bin or _cli._plist_rmx()
    objection = lc._identity_objection(rmx)
    if objection is not None:
        _cli.console.print(f"[red]binary not verified[/] — {objection}")
        _cli.console.print("fix: rerun with `--rmx <the deployed rmx>` (e.g. `--rmx ~/bin/rmx`); "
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
                    _cli.console.print(f"[yellow]reinstalled[/] {root} session-indexer plist ({why})", soft_wrap=True)
                except Exception as e:  # noqa: BLE001 — named per store, then counted
                    failed += 1
                    _cli.console.print(f"[red]FAILED[/] {root}  session-indexer plist reinstall: {e}", soft_wrap=True)
        if not lc.is_loaded(root):
            _cli.console.print(f"[dim]skip[/] {root} (not supervised)", soft_wrap=True)
            continue
        # A plist rendered before a setting existed keeps the old behaviour
        # across every relaunch (r2 #b-1: two stores without RMX_SUPERVISED
        # looped on exit 1). Re-install on drift, verified loaded, THEN
        # restart the process on it.
        ok, why = lc.check(root, rmx=rmx)
        if not ok:
            try:
                lc.reinstall(root, rmx=rmx)
                _cli.console.print(f"[yellow]reinstalled[/] {root} plist ({why})", soft_wrap=True)
            except Exception as e:  # noqa: BLE001 — named per store, then counted
                failed += 1
                _cli.console.print(f"[red]FAILED[/] {root}  plist reinstall: {e}", soft_wrap=True)
                continue
        env = {**os.environ, "REFMATRIX_ROOT": str(root)}
        r = subprocess.run([rmx, "daemon", "restart", "--relaunch"], env=env,
                           capture_output=True, text=True)
        tail = (r.stdout or r.stderr or "").strip().splitlines()
        line = tail[-1] if tail else "(no output)"
        if r.returncode == 0:
            _cli.console.print(f"[green]relaunched[/] {root}  {line}", soft_wrap=True)
        else:
            failed += 1
            _cli.console.print(f"[red]FAILED[/] {root}  {line}", soft_wrap=True)
    if failed:
        raise click.ClickException(f"{failed} store(s) failed to relaunch")


@hub.command("queues")
@click.option("--json", "as_json", is_flag=True, help="Raw rows (what rmx_queues returns).")
def hub_queues(as_json):
    """Change-queue visibility: pending sync/stale work per project + the
    refinement-queue depth (the CLI twin of the rmx_queues tool)."""
    from refmatrix import verbs as _verbs
    try:
        res = _verbs.queues(_cli._root())
    except _verbs.VerbError as e:
        raise click.ClickException(str(e))   # _hub_rpc names a busy/wedged hub
    rows = res.get("queues", [])
    if as_json:
        import json as _json
        click.echo(_json.dumps(res, indent=2, default=str))
        return
    if not rows:
        _cli.console.print("[dim]no projects reported[/]")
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
    _cli.console.print(t)
    if res.get("refinement_pending"):
        _cli.console.print(f"[dim]refinement pending: {res['refinement_pending']}[/]")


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


@_cli.main.group()
def curator():
    """gmd-curator coordination — watcher-populated queue + dispatch
    signals. Wired into SessionStart so Claude knows when the
    documentation graph needs the curator's attention.
    """


def _curator_verb(**kw) -> dict:
    """One `rmx_curator` call (task 3.7 #fam-refine-drain, C2)."""
    from refmatrix import verbs as _verbs
    try:
        return _verbs.curator(_cli._root(), **kw)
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
    root = _cli._root()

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
            _cli.console.print("curator queue: empty")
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
        if not _curator_line_already_said(root, f.text, drain=drain):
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


def _curator_line_already_said(root: Path, line: str, *, drain: bool) -> bool:
    """bug-476 (2026-12-01): `curator-queue: 249 ... change(s)` came back unchanged on every
    prompt of a session, ~500 B each. Claude Code sets `CLAUDE_CODE_SESSION_ID` in every child
    of a session; with it set, the HOOK's line is said once per session and again only when it
    changes (the last line said is kept under the store, one file per session, so parallel
    sessions never share a write). Without it, True is never returned: every call prints, as
    before. A state that cannot be read or written is said on stderr and the line prints.

    bsd-0904 B1 (L426, 2026-12-01): the session id alone was the key, and every child of a
    session carries it, so an agent's explicit `rmx curator status` printed '' after the hook
    had said the line, and `status --drain` printed '' and drained the spool it never showed
    (bug-157's loss, again). Only the hook invocation (`RMX_INVOCATION_SOURCE=hook`, which
    HOOK_ENV exports) is ever suppressed, and never with `--drain`: a drain prints every entry
    it drains. Any other call returns False without reading or writing the state."""
    import hashlib
    import re
    from refmatrix import telemetry as _tel
    if drain or _tel.invocation_source() != "hook":
        return False
    session = os.environ.get("CLAUDE_CODE_SESSION_ID", "").strip()
    if not session:
        return False
    name = re.sub(r"[^A-Za-z0-9._-]", "_", session)[:120]
    p = root / "curator_said" / f"{name}.sha"
    digest = hashlib.sha256(line.encode("utf-8")).hexdigest()
    try:
        if p.read_text(encoding="ascii").strip() == digest:
            return True
    except FileNotFoundError:
        pass
    except (OSError, ValueError) as e:
        click.echo(f"rmx curator: could not read the said-line state {p}: "
                   f"{type(e).__name__}: {e}", err=True)
    tmp = p.with_name(f".{p.name}.{os.getpid()}.tmp")
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_text(digest + "\n", encoding="ascii")
        os.replace(tmp, p)
    except OSError as e:
        click.echo(f"rmx curator: could not keep the said-line state {p}: "
                   f"{type(e).__name__}: {e}; the line prints again next prompt", err=True)
        try:
            tmp.unlink(missing_ok=True)
        except OSError as e2:
            click.echo(f"rmx curator: could not remove the temp {tmp}: "
                       f"{type(e2).__name__}: {e2}", err=True)
    return False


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
    _cli.console.print(f"[green]drained[/] {len(drained)} spool file(s)")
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
    root = _cli._root()
    if dry_run:
        cands = gmd_curator.scan(root)
        if not cands:
            _cli.console.print("[dim]no curation candidates[/]")
            return
        for c in cands:
            _cli.console.print(f"[yellow]{c['kind']}[/] {c['path']}")
            _cli.console.print(f"  [dim]{c['detail'].strip()[:200]}[/]")
        _cli.console.print(f"\n[dim]{len(cands)} candidate(s) — run without --dry-run "
                      f"to enqueue[/]")
        return
    res = gmd_curator.scan_and_enqueue(root, drain=not no_drain)
    for w in res.get("warnings") or []:
        click.echo(f"rmx curator scan: {w}", err=True)
    _cli.console.print(f"[green]curator scan:[/] {res['candidates']} candidate(s) "
                  f"queued for review"
                  + (f" · drained the {res.get('files', 0)} spool file(s) it read"
                     if res["drained"] else ""))
    if res["candidates"]:
        _cli.console.print("[dim]review/accept in the UI Bus tab or `rmx bus` "
                      "refinement queue; dispatch the gmd-curator subagent to fix[/]")


@_cli.main.command("discover")
@click.option("--cwd", "cwd", default=None,
              help="The directory to find the store of (default: the current one, unless "
                   "--project is given).")
@click.option("--project", "project", default=None,
              help="A registered project name instead of a directory.")
def discover_cmd(cwd, project):
    """Which store owns a directory or a named project, and what its daemon is doing: the
    answer `rmx_discover` gives the mod (task 24.3 R2), as JSON. Starts nothing."""
    from refmatrix import verbs as _verbs
    if cwd is None and project is None:
        cwd = str(_cli._cwd())
    res = _verbs.discover(_cli._root(), cwd=cwd, project=project)
    click.echo(json.dumps(res, indent=2, default=str))


@_cli.main.command("projects")
@click.option("--footprint", is_flag=True,
              help="Add per-store disk usage (slower — stats every store).")
@click.option("--format", "fmt", type=click.Choice(["text", "json"]),
              default="text")
def projects_cmd(footprint, fmt):
    """List all refmatrix projects on this machine: name, store root,
    daemon + supervision state. CLI twin of the MCP rmx_projects tool
    (same verb underneath)."""
    from refmatrix import verbs as _verbs
    rows = _verbs.projects(_cli._root(), footprint=footprint)["projects"]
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
    _cli.console.print(t)
