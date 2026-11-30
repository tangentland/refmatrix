"""`focus`: `refmatrix.cli.focus_cmds`, a member of the CLI package (task 29.5, ADR 0006).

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
from rich.table import Table
from refmatrix.handoff import _SS_FOCUS_NOISE, _focus_digest, _ss_clean_focus
from refmatrix.handoff import NEWEST_RING_LABEL as _NEWEST_RING_LABEL
import re as _re_mod

from refmatrix import cli as _cli


@_cli.main.group()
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
        return tuple(_verbs.resolve_session_source(_cli._root(), explicit, purpose=purpose))
    except _verbs.SessionUnresolved as e:
        click.echo(f"rmx: {e}", err=True)
        raise SystemExit(2)


def _stm(session: str | None = None, *, prefer_latest: bool = False, purpose: str = "read"):
    from refmatrix import stm as stm_mod
    return stm_mod.Stm(_cli._root(), _resolve_stm_session(session, prefer_latest=prefer_latest,
                                                     purpose=purpose))


@focus.command("record")
@click.option("--kind", type=click.Choice(["input", "tool", "rmx", "result"]),
              default="tool")
@click.option("--terse", required=True, help="Terse one-line event text.")
@click.option("--ref", "refs", multiple=True, help="Explicit ref (repeatable).")
def focus_record(kind, terse, refs):
    """Append an event to short-term memory (used by hooks)."""
    ev = _stm().record(kind, terse, refs=list(refs) or None)
    _cli.console.print(f"[dim]stm[/] {ev['kind']}: {', '.join(ev['refs']) or '—'}")


def _focus_verb(**kw) -> dict:
    """Run one `rmx_focus` action for a `focus` subcommand (task 3.7 #fam-focus, C2: the
    command parses options, CALLS the verb, renders its dict). A refused write (task 21.1
    D2) exits 2 with ONE stderr line naming the sources tried; any other verb error is a
    ClickException with the verb's words."""
    from refmatrix import verbs as _verbs
    try:
        return _verbs.focus(_cli._root(), partition=_cli._resolve_partition(), **kw)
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
        _cli.console.print(f"[dim]{ev.get('ts', '')}[/] [cyan]{ev.get('kind', '')}[/]{task}: "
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
    fres = _verbs.focus(_cli._root(), top=max(top * 3, 30), session=sess,
                        partition=_cli._resolve_partition())
    g = fres["graph"]
    nodes = _ss_clean_focus(g["nodes"], limit=top)
    if not nodes:
        _cli.console.print("[yellow]no focus yet[/]")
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
    if _cli.console.is_terminal:
        for ln in lines[:f.kept]:
            _cli.console.print(ln, soft_wrap=True)
        if f.dropped:
            _cli.console.print(f"[dim]{_esc(f.text.rstrip(chr(10)).splitlines()[-1])}[/]")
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
        _cli.console.print(f"[green]exported[/] {len(events)} events → {out}")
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
        _cli.console.print(f"{mark} [dim]L{i}[/] [dim]{e.get('ts', '')}[/] "
                      f"[cyan]{e.get('kind', '')}[/]{task}")
        _cli.console.print(f"    {e.get('terse', '')}")
        if e.get("refs"):
            _cli.console.print(f"    [dim]refs: {', '.join(e['refs'])}[/]")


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
        _cli.console.print("[yellow]no topics yet[/]")
    else:
        _cli.console.print(f"[bold]topics[/] · {res.get('events_total', 0)} events · "
                      f"session {res.get('session')}")
        for t in topics:
            lo, hi = t.get("first_line"), t.get("last_line")
            rng = f"L{lo}–L{hi}" if lo is not None else ""
            _cli.console.print(f"[bold]● {t['lead']}[/] [dim]{rng}[/]")
            _cli.console.print(f"    [dim]{', '.join((t.get('members') or [])[:8])}[/]")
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
        root = _cli._root()
        # The authoring time, stamped into the ONE payload the dial and the queued entry
        # share (R11.3 item 2): whichever lands second is skipped by `add_memory`'s guard.
        args["updated_at"] = _time.time()
        subj = s.get_subject()
        label = (subj.get("label") or subj.get("subject")) if subj else None
        try:
            res = _verbs._write_or_local(
                root, "memory_add", args, timeout=float(timeout), local=None,
                partition=_cli._resolve_partition(), queue=_verbs.HOOK_WRITES_QUEUE,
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
    _cli.console.print(f"[green]promoted[/] {name} (id={eid}) — recall with "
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
        sid = _cli._subject_upsert(label, timeout=_left(), retries=retries,
                              daemon_up=daemon_up)
        if sid:
            op = "subject_link"
            _cli._subject_link(int(leaf_eid), int(sid), timeout=_left(), retries=retries,
                          daemon_up=daemon_up)
    except (TimeoutError, _socket.timeout, OSError) as e:
        # Typed and worded by THE classifier, as a WRITE (task 3.6
        # #r11-amend, ch-bsd plan-3 r11 #s-1, 2026-10-19): this said "the
        # daemon may still complete it" for a refused socket too — the claim
        # `write=True` exists to make only for a timeout — 75 lines below the
        # `memory_add` leg r10 fixed, two wrappers deep from the dial.
        from refmatrix import verbs as _verbs
        c = _verbs.classify_transport_error(e, op=op, root=_cli._root(), timeout=timeout,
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
        c = _verbs.classify_transport_error(e, op=op, root=_cli._root(), timeout=timeout,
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
    _cli.console.print(f"[dim]  filed under subject {label}[/]")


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
        ev = _verbs.focus_note(_cli._root(), text, session=None)
    except _verbs.SessionUnresolved as e:
        click.echo(f"rmx: {e}", err=True)
        raise SystemExit(2)
    _cli.console.print(f"[blue]✎ noted[/]  [dim]{', '.join(ev['refs'][:6]) or '—'}[/]")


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
        _cli.console.print(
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
    res = _cli._memory_daemon_call("promote_edges", args, timeout=300.0)
    if not res.get("ok"):
        raise click.ClickException(res.get("error", "daemon error"))
    r = res["result"]
    n = r.get("promoted") or r.get("would_promote") or 0
    verb = "promoted" if not dry_run else "would promote"
    _cli.console.print(
        f"{verb} [bold]{n}[/] edge(s) "
        f"(threshold {r.get('threshold')}, "
        f"{r.get('skipped_below_threshold', 0)} below, "
        f"{r.get('skipped_ungated', 0)} unresolved/gated)"
    )
    for pair in r.get("pairs", [])[:20]:
        a, b, w = pair
        _cli.console.print(f"  [dim]w={w:>5}[/]  {a}  <->  {b}")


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
    root = Path(root_override) if root_override else _cli._root()
    d = stm_mod.stm_dir(root)
    if not d.is_dir():
        _cli.console.print(f"[dim]no STM at {d}[/]")
        return
    if all_rings:
        stems = sorted(
            p.stem for p in d.glob("*.jsonl") if not p.name.endswith(".tmp"))
    elif session:
        stems = [session]
    else:
        stems = [_resolve_stm_session(None, prefer_latest=True, purpose="write")]
    if not stems:
        _cli.console.print("[dim]no rings to rebuild[/]")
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
            _cli.console.print(
                f"{tag}[cyan]{stem[:40]}[/]  events={st['events']} "
                f"[red]−{st['dropped_events']}amb[/] "
                f"[red]−{st['dropped_refs']}junk[/] "
                f"→ nodes={st['nodes']} edges={st['edges']}")
    verb = "would rewrite" if dry_run else "rewrote"
    _cli.console.print(
        f"{tag}[bold]{len(stems)} rings scanned[/] · {verb} {rewritten} · "
        f"events={tot_ev} dropped_ambient={tot_amb} dropped_junk={tot_ref}")


@focus.command("detour")
@click.argument("label", required=False)
def focus_detour(label):
    """Soft branch detour — bookmark the current focus before chasing a
    related-but-off-task tangent, so you can rewind to it with `focus return`.
    No git, no stash; just a focus return-point on the L-ref'd log."""
    m = _focus_verb(action="detour", label=label)
    _cli.console.print(f"[magenta]⤴ detour[/] [bold]{m['label']}[/]  "
                  f"[dim]return-point at L{m.get('line')} · /return to rewind[/]")


@focus.command("detours")
@click.option("-s", "--session", default=None,
              help="Session id. Default: active Claude session.")
def focus_detours(session):
    """List open soft-detour return-points (most recent first)."""
    marks = _focus_verb(action="detours", session=session).get("detours") or []
    if not marks:
        _cli.console.print("[yellow]no open detours[/]")
        return
    for m in marks:
        _cli.console.print(f"[bold]{m['index']}[/] {m['label']}  [dim]L{m.get('line')} · "
                      f"{m.get('ts')}[/]")


@focus.command("return")
@click.argument("selector", required=False)
def focus_return(selector):
    """Return from a soft detour — rewind focus to the bookmark. Default = most
    recent; SELECTOR (index from `focus detours` or label substring) returns
    from a specific detour. The tangent stays in the full log."""
    r = _focus_verb(action="return", selector=selector)
    if r.get("returned") is None:
        _cli.console.print(f"[yellow]{r.get('error') or 'no open detours'}[/]")
        return
    _cli.console.print(f"[green]⤶ returned[/] from [bold]{r['returned']}[/] "
                  f"[dim](L{r.get('line')}, {r.get('remaining', 0)} detour(s) left)[/]")
    if r.get("focus"):
        _cli.console.print(f"  [dim]focus: {', '.join(r['focus'][:8])}[/]")


@focus.command("clear")
@click.option("-s", "--session", default=None,
              help="Session id to clear. Default: the resolved active session.")
def focus_clear(session):
    """Clear short-term memory + task stack for this session.

    The session resolves like every STM write (task 3.7 #fam-focus-clear): an
    unresolved one is refused, never the literal `default` ring."""
    res = _focus_verb(action="clear", session=session)
    _cli.console.print(f"[green]focus cleared[/] (session {res.get('session')})")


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
        rec = _verbs.change_subject(_cli._root(), label, session=session)
    except _verbs.VerbError as exc:
        # One `Error:` line (bug-212 r4, ruling L82, 2026-11-13): a refused in-process
        # subject write (a catalog git tracks) or a busy daemon, never a traceback.
        raise click.ClickException(str(exc)) from exc
    _cli.console.print(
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
        _cli.console.print("[yellow]no active subject[/] (bare session ring) — set one "
                      "with `rmx focus change-subject \"<label>\"`")
        return
    _cli.console.print(f"[bold]{cur.get('label')}[/]  [dim](slug={cur.get('subject')}, "
                  f"since {cur.get('ts')})[/]")


@focus.command("subjects")
def focus_subjects():
    """List durable subjects in this project (newest-active first) with leaf
    counts — the cross-session map of pursuits.

    Read from the memory partition `change-subject` writes; a daemon refusal
    fails loudly (task 3.7 #fam-focus-subjects)."""
    rows = _focus_verb(action="subjects").get("rows") or []
    if not rows:
        _cli.console.print("[yellow]no subjects yet[/] — `rmx focus change-subject "
                      "\"<label>\"`")
        return
    t = Table("subject", "leaves", "updated", "id")
    for r in rows:
        t.add_row(r.get("label") or r.get("name"), str(r.get("leaves", 0)),
                  str(r.get("updated_at") or ""), str(r.get("id")))
    _cli.console.print(t)


@focus.command("clear-subject")
@click.option("-s", "--session", default=None,
              help="Session id. Default: active Claude session.")
def focus_clear_subject(session):
    """Unset the active subject (revert to the bare session ring). The durable
    subject node + its filed leaves are untouched."""
    res = _focus_verb(action="clear_subject", session=session)
    _cli.console.print("[green]subject cleared[/]" if res.get("cleared")
                  else "[yellow]no active subject[/]")


@focus.command("size")
@click.option("-s", "--session", default=None,
              help="Session id to read. Default: active Claude session.")
def focus_size(session):
    """Show the STM ring size + current event count."""
    s = _stm(session, prefer_latest=True)
    _cli.console.print(f"size={s.size}  events={len(s.all_events())}  "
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


_CONTENT_VERBS = ("commit", "merge", "cherry-pick", "revert")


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
    raw = _cli._hook_stdin_text("compaction marker not written")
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
    root = _cli._root()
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
                for _verb, prepo in _cli._git_milestone_calls(cmd, d.get("cwd") or str(_cli._root().parent)):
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
            calls = (_cli._git_milestone_calls(cmd, d.get("cwd") or str(_cli._root().parent))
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
