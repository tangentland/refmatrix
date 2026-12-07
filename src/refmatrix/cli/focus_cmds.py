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
    ClickException with the verb's words.

    It forwards its caller's action, so a write the store-less refusal covers (`summarize`
    with `promote`) takes its store through `_memory_write_root` (A2, the lead, 2026-12-06:
    the resolver guard counts a `**kw`-forwarded action as a write); today's callers pass
    reads and session-ring actions, which keep `_root()`."""
    from refmatrix import verbs as _verbs
    root = (_cli._memory_write_root() if _verbs.writes_memory("rmx_focus", kw)
            else _cli._root())
    try:
        return _verbs.focus(root, partition=_cli._resolve_partition(), **kw)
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
                   "one-line omitted trailer. Default: 1,500 B, the bound of the handoff "
                   "file's focus block (handoff.FOCUS_BLOCK_MAX_BYTES).")
def focus_context(top, session, max_bytes):
    """Show the current focus mini-graph (recency-weighted)."""
    from rich.markup import escape as _esc
    from refmatrix import handoff as _handoff, verbs as _verbs
    if max_bytes is not None and max_bytes <= 0:
        raise click.ClickException(f"max_bytes must be a positive byte count, got {max_bytes!r}")
    cap = max_bytes or _handoff.FOCUS_BLOCK_MAX_BYTES
    sess = _resolve_stm_session(session, prefer_latest=True)
    s = _stm(sess)
    # Pull a wider slice, then drop shell-token noise at render time so a graph
    # polluted by pre-noise-fix events (the ring isn't retroactively cleaned)
    # still displays the real symbols. _ss_clean_focus is the shared filter.
    # The graph comes from the verb (what rmx_focus returns); the L<n>
    # provenance below is CLI rendering over the same ring.
    fres = _verbs.focus(_cli._root(), top=max(top * 3, 30), session=sess,
                        partition=_cli._resolve_partition())
    # Task 25.1 R0b (2026-11-11): every line is one BLOCK of markup, fitted as plain text to
    # `cap` UTF-8 bytes in render order. The lines are `handoff.focus_context_lines`, the ONE
    # renderer the handoff file's focus block (task 1k D9 10) fits too; everything renders the
    # VERB's result (what rmx_focus returns: ch-bsd plan-3 r2 #s-3).
    lines = _handoff.focus_context_lines(fres, top)
    if not lines:
        _cli.console.print("[yellow]no focus yet[/]")
        return
    text, kept = _handoff.fit_focus_lines(lines, cap)
    if _cli.console.is_terminal:
        for ln in lines[:kept]:
            _cli.console.print(ln, soft_wrap=True)
        if kept < len(lines):
            _cli.console.print(f"[dim]{_esc(text.rstrip(chr(10)).splitlines()[-1])}[/]")
        return
    click.echo(text, nl=False)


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
    # Task 24.2a R7: the body is the `rmx_focus` action `summarize`; this command maps its
    # options to it and renders the answer (the words below are this command's, the verb raises
    # typed errors and returns data).
    from refmatrix import verbs as _verbs
    if promote and not is_global:
        # bug-584 (L516): a project promote from a store-less dir is refused before the write;
        # `--global` keeps its own route and the session ring stays under `_root()`.
        _cli._memory_write_root()
    try:
        res = _verbs.focus(_cli._root(), action="summarize", session=session, promote=promote,
                           global_=is_global, timeout=float(timeout),
                           partition=_cli._resolve_partition())
    except _verbs.SessionUnresolved as e:
        click.echo(f"rmx: {e}", err=True)
        raise SystemExit(2)
    except _verbs.VerbAbsentError as e:
        if is_global:
            raise click.ClickException(
                f"promote --global: {e} — the next PreCompact / save-state promote "
                f"catches up") from e
        # Store-through-daemon (constitution VII): the Stop hook runs this every turn; opening
        # the active slot from a CLI process while a daemon may hold it is how the 2026-09-14
        # lock crashes started. Refuse loudly instead (plan-2 Q4). An absent daemon will not
        # drain a queue either, so nothing is queued.
        raise click.ClickException(
            f"daemon not running for {_cli._root()} — `focus summarize --promote` "
            f"writes durable memory through the daemon; start it "
            f"(`rmx daemon start`) or run `rmx focus summarize` without "
            f"--promote to print the digest only") from e
    except _verbs.VerbError as e:
        # Refused, undiallable, or a spool that could not take the entry: worded by the verb
        # (the transport classifier / the enqueue), never a queued success.
        what = "promote --global" if is_global else "promote"
        raise click.ClickException(
            f"{what}: {e} — the next PreCompact / save-state promote catches up") from e
    if not promote:
        click.echo(res["digest"])
        return
    name = res["name"]
    if res.get("queued"):
        # Plain echo, not rich: the name and the message carry no markup to parse.
        click.echo(f"queued: {res['queued']}")
        click.echo(_verbs.QUEUED_WRITE_MSG.format(name=res["queued"]))
        return
    eid = res.get("id")
    _cli.console.print(f"[green]promoted[/] {name} (id={eid}) — recall with "
                  f"`rmx memory recall summary` or `rmx context {name}`")
    if not is_global:
        fe = res.get("filing_error")
        if fe:
            # A failure is loud (ClickException), never a quiet `pass` — the promote already
            # landed and the operator must know the subject index does not reach it. A daemon
            # REFUSAL is named as such; only a timeout is "not confirmed" (bsd-plan2-r4 #m-4).
            if fe["kind"] == "refused":
                raise click.ClickException(
                    f"promoted id={fe['id']} but the daemon refused the subject filing "
                    f"under {fe['label']!r}: {fe['message']} — `rmx focus subject` to inspect")
            raise click.ClickException(
                f"promoted id={fe['id']} but subject filing under {fe['label']!r}: "
                f"{fe['message']} — `rmx focus subject` / `rmx memory recall --subject "
                f"{fe['label']}` to verify")
        if res.get("subject"):
            _cli.console.print(f"[dim]  filed under subject {res['subject']}[/]")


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


@focus.command("call-text")
@click.argument("tool_use_id")
@click.option("-s", "--session", default=None,
              help="Session id. Default: the resolved active session.")
def focus_call_text(tool_use_id, session):
    """Print the full text of one Agent, Task, SendMessage or MCP call the ring keeps by name
    only (task 24.6 R9: the mod path's call log, read by TOOL_USE_ID; the ring's tool event
    carries the id). The one read of that log: nothing injects it."""
    res = _focus_verb(action="call_text", session=session, tool_use_id=tool_use_id)
    click.echo(res.get("text", ""))
    if res.get("truncated"):
        click.echo(f"rmx: the call text was cut at {len(res['text'].encode('utf-8'))} of "
                   f"{res.get('length')} bytes", err=True)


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
    # bug-584 A1 (L519): the subject is a durable memory row; a store-less dir is refused first.
    _cli._memory_write_root()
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


# The STM capture helpers moved to `refmatrix.stm_capture` with the body of `focus hook` (task
# 24.2a R3): one copy for this command and the `rmx_focus_observe` verb. Kept under their old
# names here because callers and tests read them as `cli._last_assistant_text` and the like.
from refmatrix.stm_capture import (  # noqa: E402,F401
    _git_added_comments, _git_commit_rationale, _git_diff_summary, _git_head_line,
    _git_ref_sig, _last_assistant_text, _tool_call_key,
)


def _is_ambient_prompt(text: str) -> bool:
    """True for machine-injected turns that are NOT user intent (`stm.is_ambient_text`, the one
    predicate the capture verb reads too, task 24.2a): hub/bus channel messages and
    system/task notifications."""
    from refmatrix import stm as stm_mod
    return stm_mod.is_ambient_text(text)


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
    # The body is the `rmx_focus_observe` verb's (task 24.2a R3, D7): this command maps the
    # envelope to its parameters and calls it. The pid pointer stays HERE (d4): it exists only
    # for callers that cannot name the session.
    from refmatrix import verbs as _verbs
    owner = None
    if event == "input":
        # Task 21.1 R9, in THIS order: (1) bug-109's pointer write, then the verb: (2) the
        # pre-prompt snapshot, (3) the sweep of parked calls, (4) the input record.
        owner = _hook_write_pointer(stm_mod, root, session, hook="input")
    try:
        _verbs.focus_observe(
            root, event=event, session=session, tool=d.get("tool_name"),
            input=d.get("tool_input"), result=d.get("tool_response"),
            tool_use_id=d.get("tool_use_id") or d.get("toolUseId"), prompt=env.prompt,
            transcript_path=d.get("transcript_path"), agent_id=d.get("agent_id"),
            cwd=d.get("cwd"), owner_pid=owner)
    except _verbs.VerbError as e:
        raise click.ClickException(" ".join(f"focus hook {event}: {e}".split())) from None
