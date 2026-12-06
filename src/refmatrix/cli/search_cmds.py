"""`context`, `recall`, `locate`: `refmatrix.cli.search_cmds`, a member of the CLI package (task 29.5, ADR 0006).

Moved out of `cli.py` by `tools/split_module.py` from `tools/split_maps/cli.json`; never
hand-edited in the move. A core name is read late as `_cli.<name>`, so a test's patch on
`refmatrix.cli` reaches this code (ADR 0006 #late-core-list)."""
from __future__ import annotations

import json
from pathlib import Path
import click
from rich.table import Table
from refmatrix.telemetry import log_query

from refmatrix import cli as _cli


def _maybe_learn_grep_backstop(root, daemon_mod, ref, bundle, grep_backstop):
    """When the grep backstop fired (index miss → grep hit), fold its hits into
    a protected `query/<ref>` concept via the daemon writer so the next lookup
    is indexed and survives `prune_noise`. The read path (replica) can't write,
    so the CLI brokers the learn through the daemon. Best-effort: a read command
    never fails on a learn miss, and with no daemon up nothing is learned."""
    if not grep_backstop or not ref:
        return
    from refmatrix import learn_switch as _ls
    if not _ls.learning_enabled(root):
        # Checked before the hits are built, not just before the write: with
        # learning off there is no reason to walk the bundle at all.
        return
    grep_entries = bundle.groups.get("grep") or []
    if not grep_entries or not daemon_mod.ping(root):
        return
    hits: list[dict] = []
    for e in grep_entries:
        path = e.entity.path
        if not path:
            continue
        for ln in (e.lines or ([e.line] if e.line is not None else [])):
            hits.append({"file": path, "line": ln})
    if not hits:
        return
    _cli._broker_learn_from_grep(root, ref, hits)


@_cli.main.command()
@click.argument("symbol", nargs=-1)
@click.option("--linkage", "-l", multiple=True,
              help="Restrict to these linkage types (repeatable).")
@click.option("--max-entities", default=20, type=int)
@click.option("--max-tokens", default=4000, type=int)
@click.option("--format", "fmt", type=click.Choice(["text", "json"]), default="text")
@click.option("--since", default=None,
              help="Branch-scoped: bundle for concepts touched by `git diff --name-only <ref>`.")
@click.option("--fuse", is_flag=True,
              help="Reciprocal Rank Fusion across linkages. Avoids biasing truncation toward early linkage order.")
@click.option("--strict", is_flag=True,
              help="Disable surface-form variant expansion. By default `JSONParser`, "
                   "`json_parser`, `json-parser`, and `json parser` resolve to the "
                   "same canonical concept; --strict requires exact-name match.")
@click.option("--via-replica", is_flag=True,
              help="Read from the rotation reader slot instead of the daemon. "
                   "Lock-free; sees stale-by-N-seconds data.")
@click.option("--degree", default=1, type=int,
              help="Walk reach via seeded PPR (0.63.x). Default 1: one notch "
                   "of expansion beyond the one-hop view — surfaces "
                   "implementation+tests for symbol phrases and ADR-impact "
                   "chains on typed-edge stores. --degree 0 disables; higher "
                   "degrees walk further (lower restart, finer residual).")
@click.option("--include-sessions", is_flag=True,
              help="Include session-summary cards in the co-mention view. Off "
                   "by default: session cards are transient activity logs that "
                   "co-mention everything and drown out durable docs/code. Use "
                   "`rmx session recall <term>` to search sessions instead.")
@click.option("--expand", default=0, type=int,
              help="Context lines around each CONTENT MATCH snippet (grep -C "
                   "style). 0 (default) = the whole matched line only; N = ±N "
                   "surrounding source lines.")
@click.option("--hit-lines", "hit_lines",
              type=click.Choice(["first", "nums", "text"]), default="first",
              help="How many source lines to show per MENTIONED-IN entry. "
                   "first (default) = the first occurrence as a `file:line` "
                   "jump target; nums = every hit line number, compact "
                   "(`file:12,40,77`); text = every hit line WITH its source "
                   "(grep -n). Capped per entry with a `(+N more)` marker.")
@click.option("--grep/--no-grep", "grep_backstop", default=True,
              help="Grep backstop (default on): when the index returns no "
                   "CONTENT hit for the terms, literally `rg` the source tree "
                   "so context is never worse than a plain grep. Hits surface "
                   "in a GREP group; when the daemon is up they're learned into "
                   "the index as a protected `query/<ref>` concept (survives "
                   "prune). --no-grep disables both.")
@click.option("--text", "text", default=None,
              help="Query text — alias of the positional SYMBOL, for parity "
                   "with scan-prompt / memory recall.")
@click.option("--stdin-json", is_flag=True,
              help="Read the query from a UserPromptSubmit JSON envelope on "
                   "stdin ({\"prompt\": ...}) instead of an argument.")
@click.option("--session", "session", default=None,
              help="The session this call serves, used as given for its row and events "
                   "(default: resolved from the hook envelope, $RMX_SESSION or the pid pointer).")
def context(symbol, linkage, max_entities, max_tokens, fmt, since, fuse, strict,
            via_replica, degree, include_sessions, expand, hit_lines,
            grep_backstop, text, stdin_json, session):
    """Token-budgeted context bundle: anchor + neighbors + their tldr blobs.

    One or more SYMBOLs (task 24.6 A3 (1)): each is built and printed in turn, exactly as a
    single symbol is, a blank line between them, so the scan's overflow line (`+N more: rmx
    context <id> <id> …`) runs as printed. A trailing `…` (the line had no room for more ids)
    is said on stderr and skipped, alone or last (bug-569)."""
    syms = list(symbol)
    if syms and syms[-1] == "…":
        # bug-569: a lone `…` (no id fit the line) was queried as a symbol, and the grep
        # backstop could learn a protected `query/…`. It is never a query, alone or last.
        syms.pop()
        click.echo("rmx context: `…`: the overflow line had no room for more ids; the scan's "
                   "own budget cut them (a smaller prompt or a narrower scan names them)",
                   err=True)
        if not syms and text is None and not stdin_json:
            return
    if len(syms) <= 1:
        return _context_one(syms[0] if syms else None, linkage, max_entities, max_tokens, fmt,
                            since, fuse, strict, via_replica, degree, include_sessions, expand,
                            hit_lines, grep_backstop, text, stdin_json, session)
    if text is not None or stdin_json or since:
        raise click.ClickException("several SYMBOLs take no --text, --stdin-json or --since "
                                   "(each SYMBOL is its own query)")
    for i, sym in enumerate(syms):
        if i:
            click.echo("")
        _context_one(sym, linkage, max_entities, max_tokens, fmt, since, fuse, strict,
                     via_replica, degree, include_sessions, expand, hit_lines, grep_backstop,
                     text, stdin_json, session)


def _context_one(symbol, linkage, max_entities, max_tokens, fmt, since, fuse, strict,
                 via_replica, degree, include_sessions, expand, hit_lines,
                 grep_backstop, text, stdin_json, session):
    """One `rmx context` query: the command's body as it was for a single SYMBOL."""
    _cli.phase_mark("click-parse")
    from refmatrix.context import (annotate_items, build_context, render_json,
                                   render_json_spans, render_text, render_text_spans)
    from refmatrix import daemon as daemon_mod, telemetry as _tel
    _cli.phase_mark("context-import")
    # Uniform query resolution: positional SYMBOL > --text > --stdin-json
    # envelope. Shared with scan-prompt / memory recall. read_stdin=False so a
    # bare `rmx context` in a pipeline doesn't silently consume stdin.
    symbol, _envelope = _cli._resolve_query_env(symbol, text, stdin_json=stdin_json,
                                           read_stdin=False)
    # Task 21.1 R3/R4: every route writes ONE `kind=context` row carrying the session,
    # resolved ONCE here for the row and the call's recall events.
    _ctx_session = (_tel.resolve_event_session(_cli._root(), _envelope, session=session)
                    if symbol and not since else _tel.SESSION_UNRESOLVED)
    _cli.phase_mark("dispatch")
    # Detect whether the user actually passed --max-entities / --max-tokens
    # so the auto-scale (degree>0) knows whether to multiply or not. An
    # explicit override always wins, even if it happens to match the
    # default.
    ctx = click.get_current_context()
    entities_explicit = (
        ctx.get_parameter_source("max_entities")
        != click.core.ParameterSource.DEFAULT
    )
    tokens_explicit = (
        ctx.get_parameter_source("max_tokens")
        != click.core.ParameterSource.DEFAULT
    )

    # `--since` requires a writer-slot connection (the diff lookup hits
    # path metadata that the replica may not cover yet); honor that case
    # below by leaving via_replica False. Same for the no-symbol path
    # which streams from the writer.
    if not since and symbol:
        via_replica = _cli._should_via_replica(via_replica)
    _cli.phase_mark("route-decision")

    if via_replica:
        if since:
            raise click.ClickException("--via-replica does not support --since")
        if not symbol:
            raise click.ClickException("--via-replica requires a symbol")
        def _run(s):
            with log_query(s, kind="context", body=symbol,
                           source="context-replica", session=_ctx_session) as t:
                b = build_context(
                    s, symbol,
                    linkages=list(linkage) or None,
                    max_entities=max_entities,
                    max_tokens=max_tokens,
                    fuse=fuse,
                    strict=strict,
                    degree=degree,
                    include_sessions=include_sessions,
                    expand=expand,
                    hit_lines=hit_lines,
                    grep_backstop=grep_backstop,
                    _entities_explicit=entities_explicit,
                    _tokens_explicit=tokens_explicit,
                )
                t.cardinality = b.total_entities() if b.anchor else 0
            # The renderer returns the spans; the item rows' partitions are read on the
            # store that served the bundle, while it is open (task 21.1 R11).
            out, items = render_json_spans(b) if fmt == "json" else render_text_spans(b)
            return b, out, annotate_items(s, items), t.query_id
        bundle, _out, _items, _qid = _cli._replica_read(_run)
        _cli.phase_mark("replica-build_context")
        click.echo(_out)
        _context_emit(_cli._root(), ref=symbol, text=_out, items=_items, query_id=_qid,
                      session=_ctx_session)
        # The replica read is read-only, so the grep backstop can only DISPLAY
        # the floor here. Fold its hits into a protected `query/<ref>` concept
        # via the daemon writer so the next lookup is indexed (and survives
        # prune). Best-effort; never fails the read.
        _maybe_learn_grep_backstop(_cli._root(), daemon_mod, symbol, bundle,
                                   grep_backstop)
        return

    # If a daemon is up, route the simple `context <symbol>` path through
    # the socket before trying to open the catalog ourselves — DuckDB
    # blocks cross-process reads while the daemon holds the write lock.
    if symbol and not since:
        root = _cli._root()
        pinged = daemon_mod.ping(root)
        _cli.phase_mark("daemon-ping")
        if pinged:
            from refmatrix.verbs import payload_context
            payload = payload_context(
                symbol, degree=degree, expand=expand, hit_lines=hit_lines,
                max_entities=max_entities, max_tokens=max_tokens,
                fuse=fuse, strict=strict, include_sessions=include_sessions,
                grep_backstop=grep_backstop, fmt=fmt)
            # Multi-linkage + explicitness are CLI-surface extras the shared
            # builder doesn't model; override on top, never inline the dict.
            payload["linkages"] = list(linkage) or None
            payload["entities_explicit"] = entities_explicit
            payload["tokens_explicit"] = tokens_explicit
            # Task 21.1 R3: the daemon route's row (`context-daemon`) was missing — the
            # exploration counted only replica/direct calls. Written HERE, on the caller
            # side, never inside the op or under the daemon's writer lock.
            with log_query(None, kind="context", body=symbol, source="context-daemon",
                           root=root, session=_ctx_session) as t:
                resp = daemon_mod.call(root, "context", payload, timeout=120.0)
                # The daemon-routed branch is the DEFAULT on a live machine and had
                # no marks at all, so ~1.5 s of RPC landed in `exit` — the one path
                # the instrument was never pointed at (ch-bsd plan-12 r2).
                _cli.phase_mark("daemon-rpc")
                if not resp.get("ok"):
                    raise click.ClickException(
                        f"daemon context failed: {resp.get('error')}"
                    )
                _out = resp["result"]["body"]
                click.echo(_out)
                for w in resp["result"].get("warnings") or []:
                    click.echo(f"rmx context: {w}", err=True)
            _cli.phase_mark("render")
            _context_emit(root, ref=symbol, text=_out,
                          items=resp["result"].get("items") or [], query_id=t.query_id,
                          session=_ctx_session)
            return

    # `--since` path + symbol fallback are read-only — entity / link
    # lookups + build_context rendering. Use the lock-free reader so the
    # command works while the daemon owns the writer slot.
    s = _cli._read_store()
    _cli.phase_mark("store-bind")

    if since:
        import shutil
        import subprocess
        if not shutil.which("git"):
            raise click.ClickException("git not on PATH")
        proj = s.root.parent
        out = subprocess.run(
            ["git", "-C", str(proj), "diff", "--name-only", since],
            capture_output=True, text=True, check=True,
        )
        paths = [p for p in out.stdout.splitlines() if p.strip()]
        if not paths:
            _cli.console.print(f"[yellow]no files changed since {since}[/]")
            return
        # collect unique concepts that link to entities under those paths
        concept_ids: set[int] = set()
        for relp in paths:
            ap = (proj / relp).resolve()
            for eid in (
                r[0] for r in s._connect().execute(
                    "SELECT id FROM entities WHERE path=?", (str(ap),)
                )
            ):
                for r in s._connect().execute(
                    "SELECT DISTINCT concept_id FROM entity_links WHERE entity_id=?",
                    (eid,),
                ):
                    concept_ids.add(r[0])
        if not concept_ids:
            _cli.console.print(f"[yellow]no indexed concepts touch the {len(paths)} changed file(s)[/]")
            return
        # Render a small bundle per concept.
        concept_ents = (s.get_entity_by_id(cid) for cid in concept_ids)
        concept_names = [e.name for e in concept_ents if e is not None]
        per = max(200, max_tokens // max(1, min(len(concept_names), 8)))
        rendered: list[str] = [
            f"# context for changes since {since} — {len(concept_names)} concepts"
        ]
        used = 0
        for name in sorted(concept_names)[:8]:
            b = build_context(s, name, max_tokens=per, max_entities=10,
                              linkages=list(linkage) or None, fuse=fuse,
                              strict=strict, degree=degree)
            if b.anchor is None or not b.groups:
                continue
            block = render_json(b) if fmt == "json" else render_text(b)
            cost = len(block) // 4
            if used + cost > max_tokens:
                rendered.append("# [truncated]")
                break
            rendered.append("")
            rendered.append(block)
            used += cost
        click.echo("\n".join(rendered))
        return

    if not symbol:
        raise click.ClickException("provide a symbol or use --since <git-ref>")
    with log_query(s, kind="context", body=symbol, source="context",
                   session=_ctx_session) as t:
        bundle = build_context(
            s, symbol,
            linkages=list(linkage) or None,
            max_entities=max_entities,
            max_tokens=max_tokens,
            fuse=fuse,
            strict=strict,
            degree=degree,
            include_sessions=include_sessions,
            expand=expand,
            hit_lines=hit_lines,
            grep_backstop=grep_backstop,
            _entities_explicit=entities_explicit,
            _tokens_explicit=tokens_explicit,
        )
        t.cardinality = bundle.total_entities() if bundle.anchor else 0
    _cli.phase_mark("build_context")
    _out, _items = render_json_spans(bundle) if fmt == "json" else render_text_spans(bundle)
    click.echo(_out)
    _context_emit(s.root, ref=symbol, text=_out, items=annotate_items(s, _items),
                  query_id=t.query_id, session=_ctx_session)


def _context_emit(root: Path, *, ref: str, text: str, items: list, query_id: str,
                  session: "str | None") -> None:
    """The CLI context routes' ONE emission of `context` events (task 21.1 R11) over the
    payload `click.echo` wrote (the text plus its newline)."""
    from refmatrix import stm as stm_mod, telemetry as _tel
    _tel.emit_context_call(root, ref=ref, items=items,
                           payload=(text + "\n").encode("utf-8"), query_id=query_id,
                           session=session, invocation=_tel.invocation_source(),
                           turn=stm_mod.live_turn(root, session))


@_cli.main.command("locate")
@click.argument("terms", nargs=-1)
@click.option("-f", "--file", "filename", default=None,
              help="Filename to locate (basename only; a path is reduced to "
                   "its basename).")
@click.option("-n", "limit", default=10, type=int, show_default=True,
              help="Max number of full paths to return.")
@click.option("--json", "as_json", is_flag=True,
              help="JSON output (paths + scores + why).")
def locate(terms, filename, limit, as_json):
    """Locate full filesystem paths by FILENAME and/or keywords/concepts.

    Searches every live store. A positional token that looks like a filename
    (has an extension, no slash) becomes the filename filter; the remaining
    tokens are keywords/concepts that rank the results by relevance. `-f` sets
    the filename explicitly.

    \b
    Examples:
      rmx locate cli.py                 # where is cli.py
      rmx locate ingest semantic        # files most about these concepts
      rmx locate store.py partition     # store.py ranked by 'partition' relevance
    """
    import re as _re

    keywords: list[str] = []
    fname = filename
    for t in terms:
        looks_file = "/" not in t and bool(_re.match(r'^[\w.\-]+\.\w+$', t))
        if looks_file and fname is None:
            fname = t
        else:
            keywords.append(t)
    if fname and "/" in fname:
        fname = Path(fname).name
    if not fname and not keywords:
        raise click.ClickException("give a filename and/or keywords to locate")

    from refmatrix import verbs as _verbs
    res = _verbs.locate(_cli._root(), file=fname, keywords=keywords, n=limit)
    rows = res["results"]
    skipped = res.get("skipped") or []
    # A store that could not be searched is said so, in every mode — a busy
    # daemon used to turn into "no matches" (ch-bsd plan-3 r3 #b-2).
    suffix = _cli._echo_skipped(skipped)
    if as_json:
        _cli.console.print_json(data=res)
        return
    if not rows:
        _cli.console.print(f"[yellow]no matches[/]{suffix}")
        return
    for r in rows:
        click.echo(r["path"])


@_cli.main.command("recall")
@click.argument("query")
@click.option("-k", "--k", default=10, show_default=True, help="Top-k hits.")
@click.option(
    "--kinds", "-K", multiple=True, callback=_cli._split_kinds,
    help="Restrict to kinds. Repeat the flag or pass a comma-separated "
         "list (`-K memory,doc`). Default: all kinds with vectors.",
)
@click.option(
    "--concept", "-c", multiple=True,
    help="Concept name(s) for bitmap pre-filter. Each concept's "
         "`mentions` bitmap is OR'd to narrow the ANN candidate set.",
)
@click.option(
    "--symbolic", "-s", multiple=True,
    help="Symbolic-side ranked ids (best-first). Repeat the flag in "
         "rank order. RRF-fuses with the dense side.",
)
@click.option(
    "--json", "as_json", is_flag=True,
    help="Emit ranked hits as JSON (rank/id/score/kind/name/path). Parity "
         "with context / memory recall / scan-prompt.",
)
@click.option(
    "--no-dense", is_flag=True,
    help="Skip the dense side entirely. Just returns the symbolic list "
         "(or empty if no --symbolic given). Use when [dense] isn't "
         "installed.",
)
def recall_cmd(query, k, kinds, concept, symbolic, as_json, no_dense):
    """Hybrid retrieval: bitmap-prefiltered Lance ANN + RRF fusion
    with an optional symbolic ranking.

    Common shapes:
        rmx recall "explain the parser"
            -- pure dense ANN over every kind that has vectors.
        rmx recall "parser entrypoint" -c parser -c lexer
            -- bitmap-narrow to entities that mention either concept,
               then ANN-rank within that subset.
        rmx recall "parser" -s 42 -s 17 -s 88
            -- fuse a symbolic top-3 with the dense side via RRF.

    The daemon embeds and ranks (`graph_recall`); with no daemon the same
    algorithm runs here (task 3.7 #fam-graph-read-recall).
    """
    res = _cli._graph_verb(action="recall", query=query, k=k, kinds=list(kinds) or None,
                      concept=list(concept) or None, symbolic=list(symbolic) or None,
                      no_dense=no_dense)
    for w in res.get("warnings") or []:
        click.echo(f"rmx recall: {w}", err=True)
    hits = res.get("hits") or []
    if as_json:
        # Emitted before the empty check so "no hits" is a parseable [].
        click.echo(json.dumps(hits))
        return
    if not hits:
        _cli.console.print("[yellow]no hits[/]")
        return
    table = Table(show_header=True, header_style="bold")
    table.add_column("rank", justify="right")
    table.add_column("score", justify="right")
    table.add_column("id", justify="right")
    table.add_column("kind")
    table.add_column("name")
    for h in hits:
        table.add_row(str(h["rank"]), f"{float(h['score']):.4f}", str(h["id"]),
                      h.get("kind") or "?", h.get("name") or "?")
    _cli.console.print(table)
