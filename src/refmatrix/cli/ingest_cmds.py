"""`ingest`, `ingest-gmd`, `ingest-status`, `sync`, `reingest`, `tldr-warm`, `graphify-warm`, `init`, `import`, `export`: `refmatrix.cli.ingest_cmds`, a member of the CLI package (task 29.5, ADR 0006).

Moved out of `cli.py` by `tools/split_module.py` from `tools/split_maps/cli.json`; never
hand-edited in the move. A core name is read late as `_cli.<name>`, so a test's patch on
`refmatrix.cli` reaches this code (ADR 0006 #late-core-list)."""
from __future__ import annotations

import contextlib
import json
import os
from pathlib import Path
import click
from rich.table import Table
from refmatrix import __version__
from refmatrix.store import Store

from refmatrix import cli as _cli


@contextlib.contextmanager
def _stream_ingest_progress(root: Path):
    """Surface the daemon's per-pass `ingest-progress` live while a blocking
    ingest RPC runs, so the CLI isn't a black box during the long code+docs
    pass. Tails `rmxd.log` from EOF in a daemon thread; best-effort — if the
    log is unreadable nothing prints and the ingest is unaffected."""
    import threading
    import time as _t
    log_path = root / "rmxd.log"
    stop = threading.Event()

    from refmatrix.jsonl_ledger import path_moved

    def _say(line: str) -> None:
        if "ingest-progress " in line:
            msg = line.split("ingest-progress ", 1)[1]
            msg = msg.split(" job=", 1)[0].strip()
            _cli.console.print(f"[dim]  ⋯ {msg}[/]")

    def _tail():
        try:
            f = log_path.open("r")
        except OSError:
            return
        try:
            f.seek(0, 2)  # only NEW lines from here
            while not stop.is_set():
                line = f.readline()
                if line:
                    _say(line)
                    continue
                if path_moved(f, log_path):
                    # task 33.2 D7: the daemon rotated rmxd.log at its cap (renamed to .1);
                    # the old file (no longer written) is read to its end, then the new one
                    # from its start
                    for rest in f:
                        _say(rest)
                    f.close()
                    f = log_path.open("r")
                    continue
                _t.sleep(0.2)
            for line in f:            # the lines written before the stop, once
                _say(line)
        except OSError:
            return
        finally:
            f.close()

    t = threading.Thread(target=_tail, daemon=True)
    t.start()
    try:
        yield
    finally:
        stop.set()
        t.join(timeout=1.0)


def _ingest(writer: "Store | _DaemonWriter", path, *,
            source: str = "auto", semantic: bool = False) -> int:
    """Uniform whole-path ingest through the write control point.

    When `writer` is a `_DaemonWriter` the entire ingest runs as ONE daemon
    op (never per-entity RPC); otherwise it runs in-process against the
    direct Store. Returns the entity count. Lets `ingest` / `tldr-warm` /
    `graphify-warm` share one call shape regardless of daemon state.

    A failed markdown GMD pass is an ERROR here, on both routes (ch-bsd r1 #s2,
    ruling L112, 2026-11-14): the pass registers the files as plain docs and
    the rest of the ingest lands, but the user asked for a GMD parse and did
    not get one. Its stderr line reaches only `daemon.stderr.log` on the daemon
    route, so the count rides back (`gmd_pass_failed`) and becomes one `Error:`
    line and exit 1 -- the `_say_vector_delete_failures` rule, made fatal."""
    if isinstance(writer, _cli._DaemonWriter):
        # Blocking RPC — stream the daemon's per-pass progress so the user sees
        # movement instead of a frozen prompt for minutes.
        with _stream_ingest_progress(writer._root):
            n = writer.ingest_path(path, source=source, semantic=semantic)
        res = writer.last_ingest_result
    else:
        from refmatrix.ingest import ingest_path as _ip
        failed0 = getattr(writer, "gmd_pass_failures", 0)
        writer.gmd_anchors_removed = []      # this ingest's (task 31.1 R6)
        writer.gmd_memory_ownership_refused = []
        writer.gmd_files_skipped = []        # this ingest's (task 31.1 R2)
        writer.gmd_files_covered = 0
        writer.gmd_reports = []              # the pass's report() text (bsd-350 B1)
        n = _ip(writer, Path(path), source=source, semantic=semantic)
        failed = getattr(writer, "gmd_pass_failures", 0) - failed0
        removed = list(getattr(writer, "gmd_anchors_removed", []))
        res = {"entities": n, "gmd_pass_failed": failed,
               "gmd_pass_error": getattr(writer, "gmd_pass_last_error", None),
               "anchors_removed": len(removed), "anchors_removed_names": removed,
               "memory_ownership_errors":
                   list(getattr(writer, "gmd_memory_ownership_refused", [])),
               # the same fields the daemon's op returns (task 31.1 R2 `#r2-ingest`)
               "gmd_files_skipped": list(getattr(writer, "gmd_files_skipped", [])),
               "gmd_files_covered": int(getattr(writer, "gmd_files_covered", 0)),
               "gmd_report": "\n".join(getattr(writer, "gmd_reports", []))}
    # Before a failure verdict: the GMD pass's report (every counter, bsd-350 B1) and what it
    # removed are said either way.
    _cli._say_gmd_report(res)
    _cli._say_anchors_removed(res)
    from refmatrix.ingest import gmd_pass_failure_message
    why = gmd_pass_failure_message(res, path)
    if why:
        raise click.ClickException(why)
    # A GMD doc the removal step refused per path (ruling L322; L325 (3) G1):
    # the rest of the ingest committed; the refusal is one `Error:` line and
    # exit 1 on both routes, as `rmx sync` says it (26.2 r2 #s2-1).
    refused = list((res or {}).get("memory_ownership_errors") or [])
    if refused:
        from refmatrix.sync import refusal_summary
        raise click.ClickException(f"ingest failed: {refusal_summary(refused)}")
    return n


@_cli.main.command()
@click.option("--path", type=click.Path(file_okay=False, path_type=Path), default=None,
              help="Where to create .refmatrix/ (defaults to ./.refmatrix)")
@click.option("--hooks/--no-hooks", default=True,
              help="Install git + Claude Code hooks so the index stays "
                   "fresh on every commit and Edit/Write call.")
@click.option("--memory-hooks/--no-memory-hooks", default=True,
              help="Also install ADR-0001 Phase C memory hooks: "
                   "SessionStart recall, UserPromptSubmit recall, "
                   "PreCompact recent-recall. Templates documented at "
                   "docs/hooks/intuition-style-hooks.md.")
@click.option("--agents/--no-agents", default=True,
              help="In a project with no .claude/rmx-hooks.json, record the roster `all` "
                   "(--no-agents: `none`) and compose: the packaged agents into "
                   ".claude/agents/, slash commands into .claude/commands/, /save-state and "
                   "/recall-state into ~/.claude/commands/ (user level, shared by every "
                   "project). A project that has the file keeps its recorded roster.")
@click.option("--force", is_flag=True,
              help="Overwrite existing hook / agent / briefing / command files. A "
                   "user-level command (~/.claude/commands/save-state.md, recall-state.md) "
                   "is backed up before it is replaced.")
def init(path: Path | None, hooks: bool, memory_hooks: bool, agents: bool,
         force: bool):
    """Initialize a refmatrix in the given directory (default: cwd).

    By default also installs hooks and packaged subagent descriptions so
    the project is fully wired on first run. Pass --no-hooks / --no-agents
    to opt out.
    """
    project_root = (path or _cli._cwd()).resolve()
    target = project_root / ".refmatrix"
    store_root = target.resolve()
    # If a daemon already owns this catalog, skip Store.init() — it would
    # try to acquire the DuckDB write lock and crash. The store is already
    # initialized (the daemon proves it).
    from refmatrix import verbs as _verbs
    # Busy is not absent (bug-212 r5, ch-bsd r4 m-5, L95, 2026-11-14): `daemon.ping` false
    # sent a daemon that is alive but not answering to the in-process route below, which
    # opens the writer slot under it. Only an ABSENT daemon may take that route.
    try:
        _verbs.require_daemon(store_root)
        daemon_up = True
    except _verbs.VerbBusyError as exc:
        # names the command refused, no route: not a hint (H1.c3 AC-40's census)
        raise click.ClickException(
            f"{exc} -- rmx init will not open the catalog in-process under it") from exc
    except _verbs.VerbAbsentError:
        daemon_up = False
    if daemon_up:
        _cli.console.print(
            f"[yellow]reusing[/] existing {store_root} (daemon pid present; "
            f"skipped catalog reinit)"
        )
    else:
        # Through `verbs.local_write`, the checked opener (bug-212 r4, ruling L72,
        # 2026-11-13): a re-init of a store whose catalog git tracks wrote the committed
        # file. `create=True`: a first init has no catalog yet. `local_write` closes the
        # handle before returning (task 3.7: a writer held for the life of the process
        # makes a later read-only open fail with bug-135's "Unique file handle conflict").
        def _init(st) -> dict:
            st.init()
            return {"partition": st.partition_name}
        try:
            out = _verbs.local_write(target, _init, partition=_cli._resolve_partition(),
                                     create=True)
        except _verbs.VerbError as exc:
            raise click.ClickException(str(exc)) from exc
        _cli.console.print(f"[green]initialized[/] {store_root} (partition={out['partition']})")
    # bug-261: the store dir ignores itself, whatever the repo's own .gitignore says
    from refmatrix.store import ensure_store_gitignore
    _gi_state, _gi_line = ensure_store_gitignore(store_root)
    if _gi_line:
        _cli.console.print(_gi_line, soft_wrap=True, markup=False)

    # task-H1.c D1/D3 (AC-10): `rmx init` and `install-hooks --apply --roster all` are one
    # engine. In a project with no flags file init records the roster (`all`, or `none` under
    # --no-agents) and the composition writes the agents and commands (the copy loop of
    # init_agents is gone). A project that already has a flags file keeps what it recorded:
    # one with no roster stays uncomposed (a consumer is composed in its H1.f window).
    from refmatrix import compose, instructions, stacks
    from refmatrix.hooks import install, install_composition
    roster = compose.init_roster(project_root, agents=agents)
    plan: list = []
    try:
        uncomposed = bool(agents and roster is None and compose.load(project_root) is None)
        if uncomposed:
            # bsd-h1c1 c-S1 (L334): the cores this branch writes are preflighted BEFORE
            # install() writes the git hooks and settings.json, so a refusal is true to its
            # "nothing was written" (install() preflights its own artifacts the same way)
            # bsd-h1c2 r1 B2 (bug-392): the user-level pair is checked and backed up here too
            compose.preflight_targets(project_root,
                                      compose.uncomposed_init_targets(project_root),
                                      force=force)
        if hooks:
            plan = install(
                project_root=project_root, refmatrix_root=store_root,
                git=True, claude=True, briefing=True, scope="project",
                apply=True, force=force, memory_hooks=memory_hooks, roster=roster,
            )
        elif agents:
            plan = install_composition(project_root, roster=roster, apply=True, force=force)
        if uncomposed:
            # An UNCOMPOSED project (a flags file, no roster: every fleet repo until its H1.f
            # window) keeps what `rmx init` always gave it: the packaged agents and commands,
            # missing files written, a differing copy kept unless --force. Without this the
            # first c1 build copied nothing there (the lead's review, 2026-11-26).
            from refmatrix.init_agents import install_agents, install_commands
            plan.append("rmx init: this project is not composed, so the packaged agents and "
                        "commands are installed as before (missing files; --force overwrites)")
            plan += install_agents(project_root=project_root, force=force)
            plan += install_commands(project_root=project_root, force=force)
    except compose.ComposeAtHome as exc:
        # bsd-h1c1 c-M2 (L334): name `rmx init`, which the user typed, not `--roster`; the
        # line is an INSTALL_LINES class, its route followed (H1.c3 AC-40)
        raise click.ClickException(compose.install_line("init-at-home",
                                                        where=str(exc.where))) from exc
    except compose.ComposeRefused as exc:
        # bsd-h1c2 confirm MEH: the refusal names the command the user typed
        raise click.ClickException(exc.message("rmx init")) from exc
    except (instructions.CompileRefused, stacks.DetectionError) as exc:
        # task-I1.b1 #d3: a refused instruction unit stops the hook install, loudly; so does a
        # refused composition or a stack detection that could not run (task-H1.c).
        raise click.ClickException(str(exc)) from exc
    except ValueError as exc:
        raise click.ClickException(" ".join(str(exc).split())) from exc
    for line in plan:
        _cli.console.print(line, soft_wrap=True)
    # CF2 (task-cf2 D3, Q-a): what init wrote is said against its runtime, never refused
    _cli.say_runtime_misses(project_root)


@_cli.main.command()
@click.option("--out", "-o", type=click.Path(path_type=Path), required=True)
def export(out):
    """Export the entire matrix as a single JSON file (entities, linkages, bitmaps)."""
    def _run(s):
        payload: dict = {
            "version": __version__,
            "entities": [
                {"id": e.id, "kind": e.kind, "name": e.name, "path": e.path,
                 "tldr": e.tldr, "meta": e.meta,
                 "protected": e.protected, "noise": e.noise}
                for e in s.iter_entities()
            ],
            "linkage_types": s.list_linkages(),
            "bitmaps": {},
        }
        for lk in s.list_linkages():
            ln = lk["name"]
            payload["bitmaps"][ln] = {
                str(cid): list(s.load_bitmap(ln, cid))
                for cid in s.iter_concept_ids_for_linkage(ln)
            }
        return payload
    payload = _cli._replica_read(_run)
    Path(out).write_text(json.dumps(payload, indent=2))
    _cli.console.print(f"[green]exported[/] {out}")


@_cli.main.command("import")
@click.argument("path", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("--merge", is_flag=True, help="Merge into existing matrix instead of failing on conflicts.")
def import_(path, merge):
    """Import a JSON dump produced by `rmx export`."""
    # `import` does a large write (entities + linkages + bitmaps + commit)
    # straight against the catalog. Refuse to run while the daemon owns
    # the writer lock — would crash with "Could not set lock on
    # catalog.B.duckdb". Caller should stop the daemon, run the import,
    # and restart.
    from refmatrix import daemon as daemon_mod
    if daemon_mod.ping(_cli._root()):
        raise click.ClickException(
            "daemon is running — stop it first (`rmx daemon stop`), run "
            "the import, then restart. The import bypasses the daemon's "
            "write path and would deadlock on the catalog lock."
        )
    s = _cli._store()
    payload = json.loads(Path(path).read_text())
    id_remap: dict[int, int] = {}
    for e in payload["entities"]:
        new_id = s.upsert_entity(
            kind=e["kind"], name=e["name"], path=e.get("path"),
            tldr=e.get("tldr"), meta=e.get("meta"),
            protected=bool(e.get("protected", False)),
        )
        if e.get("noise"):
            s._connect().execute(
                "UPDATE entities SET noise=1 WHERE id=?", (new_id,)
            )
        id_remap[e["id"]] = new_id
    s._connect().commit()
    for lk in payload.get("linkage_types", []):
        s.add_linkage_type(name=lk["name"], directed=bool(lk["directed"]),
                           description=lk.get("description"))
    for ln, rows in payload.get("bitmaps", {}).items():
        for old_cid, eids in rows.items():
            new_cid = id_remap.get(int(old_cid))
            if new_cid is None:
                continue
            new_eids = [id_remap[e] for e in eids if e in id_remap]
            s.link_many(ln, new_cid, new_eids)
    _cli.console.print(f"[green]imported[/] {path}")


@_cli.main.command()
@click.argument("path", type=click.Path(exists=True, path_type=Path))
@click.option("--source",
              type=click.Choice(["auto", "metadata", "tldr", "tree", "graphify"]),
              default="auto",
              help="auto picks metadata > tldr > tree (with graphify layered "
                   "additively if graphify-out/graph.json exists). metadata "
                   "reads llm-tldr's per-unit semantic dump for the richest "
                   "graph; tldr falls back to call_graph.json; graphify forces "
                   "the knowledge-graph JSON to be the only CODE source. --source "
                   "picks where code structure comes from; markdown always goes "
                   "to the GMD pass, whatever the source.")
@click.option("--semantic/--no-semantic", default=True, show_default=True,
              help="Extract Python imports + docstring keywords. ON by default: without it code entities carry NO searchable terms, and measured across the live fleet 44-83% of code entities had none because no daemon ran with the old opt-in flag. The 0.7.5 bulk-gate made it cheap -- measured warm no-op delta 0.0-0.6s, single-file watcher sync +0.8s.")
def ingest(path, source, semantic):
    """Ingest a directory. Prefers .tldr/cache/semantic/metadata.json when present."""
    resolved = Path(path).resolve()
    # A file is refused BEFORE `_store(write=True)` (bug-240; ch-bsd r1 #m1, ruling L112): with
    # the daemon busy, `_store` would answer "busy -- writes go through the daemon" first, and
    # with it absent it would open the catalog read-write only to refuse. Same helper the verb
    # and the daemon ops call -- one check, not a copy.
    from refmatrix.ingest import IngestFileTargetError, refuse_file_target
    try:
        refuse_file_target(resolved)
    except IngestFileTargetError as e:
        raise click.ClickException(str(e)) from e
    # Uniform write path: routes the whole ingest through the daemon (single
    # op) when one owns the store, else runs in-process. Single-owner lock.
    n = _ingest(_cli._store(write=True), resolved, source=source, semantic=semantic)
    _cli.console.print(f"[green]ingested[/] {n} entities from {path}")


@_cli.main.command("tldr-warm")
@click.argument("path", type=click.Path(exists=True, path_type=Path), default=".")
@click.option("--tldr-bin", default=None, type=click.Path(path_type=Path),
              help="Path to llm-tldr's `tldr` binary. Default: search PATH "
                   "(env REFMATRIX_TLDR_BIN also honored).")
@click.option("--semantic", is_flag=True,
              help="Run `tldr semantic` (writes the per-unit metadata cache rmx reads) "
         "AND rmx's own Python AST pass (docstring bodies + imports).")
@click.option("--lang", default=None,
              help="Restrict tldr warm to a language (e.g. python).")
def tldr_warm(path, tldr_bin, semantic, lang):
    """Run `tldr warm <path>`, then ingest the resulting call graph into rmx.

    Single-step UX so you don't have to remember both tools — the rmx ingest
    runs in tldr-mode against the freshly-built `.tldr/cache/call_graph.json`.

    `--semantic` runs BOTH halves of the semantic story: `tldr semantic`, which
    writes the per-unit metadata cache refmatrix reads, and rmx's own Python
    AST pass, which supplies docstring bodies. It previously ran only the
    second, so the cache the first produces was never generated by anything.
    """
    import shutil
    import subprocess

    proj = Path(path).resolve()

    binpath = (
        str(tldr_bin)
        if tldr_bin
        else os.environ.get("REFMATRIX_TLDR_BIN")
        or shutil.which("tldr")
    )
    if not binpath:
        raise click.ClickException(
            "no `tldr` binary on PATH. Install llm-tldr (`pip install llm-tldr`) "
            "or pass --tldr-bin /path/to/tldr."
        )

    cmd: list[str] = [binpath, "warm", str(proj)]
    if lang:
        cmd += ["--lang", lang]
    _cli.console.print(f"[dim]$ {' '.join(cmd)}[/]")
    rv = subprocess.run(cmd)
    if rv.returncode != 0:
        raise click.ClickException(f"`tldr warm` failed (rc={rv.returncode})")

    cache = proj / ".tldr" / "cache" / "call_graph.json"
    if not cache.exists():
        _cli.console.print(
            f"[yellow]warning:[/] expected {cache} after warm; "
            "this may not be llm-tldr (the tldr-pages tool also ships as `tldr`). "
            "Pass --tldr-bin to point at llm-tldr."
        )

    if semantic:
        # `tldr semantic` is a SEPARATE subcommand from `warm`, and it is the
        # only thing that writes `.tldr/cache/semantic/metadata.json` — the
        # per-unit dump carrying signature / dependencies / cfg_summary /
        # dfg_summary / code_preview that `_ingest_tldr_metadata` reads.
        #
        # `--semantic` used to mean ONLY "run rmx's own Python AST pass after
        # the warm", so the flag read like it produced that cache and never
        # did: refmatrix shipped a fully-built reader for a file nothing in
        # refmatrix generated. Running both is what the flag always implied.
        # `semantic` takes a subcommand (`index` / `search`); a bare path is a
        # usage error, not a run.
        sem_cmd = [binpath, "semantic", "index", str(proj)]
        if lang:
            sem_cmd += ["--lang", lang]
        _cli.console.print(f"[dim]$ {' '.join(sem_cmd)}[/]")
        rv = subprocess.run(sem_cmd)
        if rv.returncode != 0:
            # Non-fatal: the native AST pass below still supplies docstring
            # bodies, which is the half that moves dense retrieval. Losing the
            # tldr dump costs structural metadata, not the bodies.
            _cli.console.print(
                f"[yellow]warning:[/] `tldr semantic` failed "
                f"(rc={rv.returncode}); continuing with the native Python "
                "semantic pass only."
            )
        else:
            sem_cache = proj / ".tldr" / "cache" / "semantic" / "metadata.json"
            if not sem_cache.exists():
                _cli.console.print(
                    f"[yellow]warning:[/] expected {sem_cache} after "
                    "`tldr semantic`; the per-unit metadata pass will find "
                    "nothing to ingest."
                )

    # Uniform write path — single daemon op when supervised, else in-process.
    n = _ingest(_cli._store(write=True), proj, source="tldr", semantic=semantic)
    _cli.console.print(f"[green]ingested[/] {n} entities from {proj}")


@_cli.main.command("graphify-warm")
@click.argument("path", type=click.Path(exists=True, path_type=Path), default=".")
@click.option("--graphify-bin", default=None, type=click.Path(path_type=Path),
              help="Path to the `graphify` binary. Default: search PATH "
                   "(env REFMATRIX_GRAPHIFY_BIN also honored).")
@click.option("--mode", type=click.Choice(["fast", "deep"]), default=None,
              help="Pass --mode to graphify (deep = richer INFERRED edges).")
@click.option("--update", is_flag=True,
              help="Pass --update to graphify for incremental re-extract.")
def graphify_warm(path, graphify_bin, mode, update):
    """Run `graphify <path>`, then ingest the resulting graph.json into rmx.

    Mirrors `rmx tldr-warm` — single-step UX so you don't have to drive both
    tools. The rmx ingest runs against the freshly-built
    `graphify-out/graph.json`. Graphify edges (rationale_for,
    semantically_similar_to, conceptually_related_to, etc.) layer additively
    on top of any existing tldr-derived index.
    """
    import shutil
    import subprocess

    proj = Path(path).resolve()

    binpath = (
        str(graphify_bin)
        if graphify_bin
        else os.environ.get("REFMATRIX_GRAPHIFY_BIN")
        or shutil.which("graphify")
    )
    if not binpath:
        raise click.ClickException(
            "no `graphify` binary on PATH. Install it or pass "
            "--graphify-bin /path/to/graphify."
        )

    cmd: list[str] = [binpath, str(proj)]
    if mode:
        cmd += ["--mode", mode]
    if update:
        cmd += ["--update"]
    _cli.console.print(f"[dim]$ {' '.join(cmd)}[/]")
    rv = subprocess.run(cmd)
    if rv.returncode != 0:
        raise click.ClickException(f"`graphify` failed (rc={rv.returncode})")

    cache = proj / "graphify-out" / "graph.json"
    if not cache.exists():
        raise click.ClickException(
            f"expected {cache} after graphify run; not found."
        )

    # Uniform write path — single daemon op when supervised, else in-process.
    n = _ingest(_cli._store(write=True), proj, source="graphify")
    _cli.console.print(f"[green]ingested[/] {n} graphify edges from {proj}")


def _sync_stale(project_root, semantic, *, batch: int) -> None:
    """Re-sync every `status=stale` file the daemon reports (mtime ahead of
    last_synced), in jetsam-safe batches. The incremental hook/queue path only
    re-syncs files it was told about; edits that bypass it (git ops, external
    tools) sit stale forever with no lever to drain them. This is that lever:
    the counterpart to `vacuum` (which handles `missing`), not a duplicate."""
    from refmatrix import daemon as daemon_mod
    root = _cli._root()
    if not daemon_mod.ping(root):
        raise click.ClickException(
            "--stale needs the daemon (it holds the Store open and serves the "
            "stale list: the writer's, or its read snapshot's when the writer is "
            "busy, said on a line); start it and retry.")
    r = daemon_mod.call(root, "stats", {"include_stale": True}, timeout=60.0)
    if not r.get("ok"):
        raise click.ClickException(f"stats failed: {r.get('error')}")
    _cli._say_busy(r["result"])
    sf = r["result"].get("stale_files") or []
    paths = [e["path"] for e in sf if e.get("status") == "stale"]
    missing = sum(1 for e in sf if e.get("status") == "missing")
    if missing:
        _cli.console.print(f"[dim]{missing} missing file(s) — run `rmx vacuum` "
                      f"for those (this only re-syncs stale)[/]")
    if not paths:
        _cli.console.print("[green]no stale files to sync[/]")
        return
    proot = str((project_root or _cli._cwd()).resolve())
    total = len(paths)
    added = updated = purged = done = 0
    def _bail(i, why):
        # Daemon died (jetsam is the usual cause — inline embed spikes RSS) or
        # errored mid-run. Enqueue the remainder so a later flush drains it, and
        # report honestly rather than crashing with a socket traceback.
        from refmatrix import sync as syncmod
        remaining = paths[i:]
        try:
            syncmod.enqueue(root, remaining)
            queued = (f"enqueued {len(remaining)} remaining to dirty.queue (recover with "
                      f"`rmx sync --flush-queue`; if it keeps dying on embed, drain in a lean "
                      f"process per the jetsam recipe)")
        except Exception as exc:  # noqa: BLE001 -- named in the error below
            queued = (f"and enqueueing the {len(remaining)} remaining FAILED "
                      f"({type(exc).__name__}: {exc}); re-run `rmx sync --stale`")
        # A stopped batch is a failed run (bug-096's census, fix-g1): it exited 0 with a yellow
        # line, so a loop read the store as synced.
        raise click.ClickException(f"sync --stale stopped at {done}/{total} ({why}); {queued}")

    for i in range(0, total, batch):
        chunk = paths[i:i + batch]
        try:
            resp = daemon_mod.call(root, "sync_files", {
                "project_root": proot, "semantic": semantic,
                "files": chunk}, timeout=600.0)
        except (ConnectionError, OSError) as e:
            _bail(i, type(e).__name__)
        if not resp.get("ok"):
            _bail(i, resp.get("error") or "op failed")
        res = resp["result"]
        added += res.get("added", 0); updated += res.get("updated", 0)
        purged += res.get("purged", 0); done += len(chunk)
        _cli.console.print(
            f"[dim]{done}/{total}[/] +{res.get('added',0)} "
            f"~{res.get('updated',0)} -{res.get('purged',0)}")
    _cli.console.print(
        f"[green]stale-sync done[/] {done} files · "
        f"+{added} ~{updated} -{purged}")


@_cli.main.command()
@click.option("--files", "-f", multiple=True, type=click.Path(path_type=Path),
              help="Specific files to (re)ingest. Repeat or use shell glob.")
@click.option("--since", default=None, help="Sync paths changed since this git ref.")
@click.option("--flush-queue", is_flag=True,
              help="Drain .refmatrix/dirty.queue (populated by hooks).")
@click.option("--invalidate", "-i", multiple=True, type=click.Path(path_type=Path),
              help="Force-purge these paths regardless of existence.")
@click.option("--project-root", type=click.Path(path_type=Path), default=None,
              help="Project root for relative resolution (default: cwd).")
@click.option("--semantic", is_flag=True,
              help="Re-run Python semantic enrichment for touched files.")
@click.option("--enqueue-only", is_flag=True,
              help="Just append paths to dirty.queue and return; don't sync.")
@click.option("--async", "async_flag", is_flag=True,
              help="Fire-and-forget: hand the flush to the daemon and return "
                   "immediately. Hook-friendly. No-op without a running daemon.")
@click.option("--stale", "stale_flag", is_flag=True,
              help="Re-sync every file `stats --stale` reports (on-disk mtime "
                   "ahead of last_synced) — drains a stuck stale count without "
                   "naming paths. Batched jetsam-safe; enqueues the remainder "
                   "if the daemon dies mid-run.")
@click.option("--stale-batch", default=25, type=int, show_default=True,
              help="Files per batch for --stale (small keeps a fat daemon "
                   "under the jetsam ceiling).")
def sync(files, since, flush_queue, invalidate, project_root, semantic,
         enqueue_only, async_flag, stale_flag, stale_batch):
    """Incrementally update the matrix for given files / git changes / queued paths."""
    from refmatrix import sync as syncmod

    if stale_flag:
        _sync_stale(project_root, semantic, batch=max(1, stale_batch))
        return

    # --enqueue-only is the hottest hook path (fires on every Edit/Write).
    # Don't open the DuckDB catalog just to append to a text queue file —
    # that triggers a write-lock acquisition that contends with concurrent
    # rmx invocations from other hooks. Task 24.2a R6: it is the `rmx_sync` verb's `enqueue`
    # action; with no store directory the verb is a no-op (a hook fires on edits outside any
    # indexed project), so the command prints nothing there.
    from refmatrix import verbs as _verbs
    if enqueue_only:
        if not files:
            raise click.ClickException("--enqueue-only requires --files")
        root = _cli._root()
        if not root.is_dir():
            return
        # bug-677: a relative `-f` is this command's cwd's, so it is made absolute here; the verb
        # enqueues only the paths the store owns and records the rest in its hook-failure ledger
        # (said at the next SessionStart). Exit 0 on a refusal: the row is written once, by the
        # verb, and a non-zero exit would make the hook's `_counted` wrapper write a second.
        cwd = _cli._cwd() if any(not p.is_absolute() for p in files) else None
        try:
            r = _verbs.sync(root, action="enqueue",
                            files=[str(p if p.is_absolute() else cwd / p) for p in files])
        except _verbs.VerbError as e:
            raise click.ClickException(str(e)) from e
        _cli.console.print(f"[green]enqueued[/] {r.get('enqueued', 0)} paths")
        refused = r.get("refused") or []
        if refused:
            click.echo(f"rmx sync: refused {len(refused)} path(s) outside the store's project "
                       f"{root.resolve().parent} (recorded in {root / 'hook_failures.jsonl'}): "
                       + " | ".join(refused), err=True)
        return

    # `--flush-queue` is the `rmx_sync` verb's `flush` action (task 24.2a R6): ONE attempt on the
    # daemon, `--async` handing the flush over and returning (`wait=False`). A daemon that is
    # absent or busy (the verb raises, it never falls back in-process) takes the branches below
    # as it always did: the store is daemon-managed, so the work is queued; otherwise the flush
    # runs in this process.
    root = _cli._root()
    r = None
    daemon_answered = False
    if flush_queue:
        proot = (project_root or _cli._cwd()).resolve()
        op = "flush_queue_async" if async_flag else "flush_queue"
        try:
            r = _verbs.sync(root, action="flush", wait=not async_flag,
                            handoff=bool(async_flag), project_root=str(proot),
                            semantic=semantic)
            daemon_answered = True
        except (_verbs.VerbAbsentError, _verbs.VerbBusyError):
            pass
        except _verbs.VerbError as e:
            raise click.ClickException(f"daemon {op} failed: {e}") from e
    # Try the daemon for the other sync paths — it holds the Store open across many calls so we
    # skip DuckDB lock acquisition. Falls back to in-process when no daemon is running.
    elif ((files and not since and not invalidate)
            or (since and not invalidate)):
        from refmatrix import daemon as daemon_mod
        if daemon_mod.ping(root):
            proot = (project_root or _cli._cwd()).resolve()
            args: dict = {"project_root": str(proot), "semantic": semantic}
            if since:
                op = "sync_since"
                args["git_ref"] = since
            else:
                op = "sync_files"
                args["files"] = [str(p) for p in files]
            # `--since` over a big diff can take real time; bump the client
            # socket timeout to match.
            resp = daemon_mod.call(root, op, args, timeout=600.0)
            if not resp.get("ok"):
                raise click.ClickException(
                    f"daemon {op} failed: {resp.get('error')}"
                )
            r = resp["result"]
            daemon_answered = True
    if daemon_answered:
        if flush_queue and async_flag:
            tag = "queued" if r.get("queued") else "coalesced"
            _cli.console.print(f"[green]flush {tag}[/] [daemon]")
            # The async flush runs on a daemon thread with no terminal. Its
            # failure is recorded on the daemon and handed back on the NEXT
            # invocation's ACK, which the Stop / SubagentStop / SessionStart
            # hooks run: this flush is still queued (it retries the refused
            # paths), and the recorded error goes to stderr with exit 1
            # (task 26.2, ch-bsd r2 #b2-1, user requirement 2026-11-10: "if
            # the sync stops in an error, it needs to fail loudly on the
            # commandline or console, not just logs").
            errs = r.get("sync_errors") or []
            if errs:
                raise click.ClickException(" || ".join(
                    _cli.render_sync_error(e) for e in errs))
        else:
            _cli.console.print(
                f"[green]synced[/] +{r['added']} ~{r['updated']} "
                f"-{r['purged']} (touched={r['touched']}) [daemon]"
            )
            _cli._say_memory_anchors_kept(r)
            _cli._say_gmd_report(r)
            _cli._say_anchors_removed(r)
            _cli._say_vector_delete_failures(r, "sync")
        return
    if flush_queue or (files and not since and not invalidate) or (since and not invalidate):
        # Daemon-managed store but the daemon isn't reachable (down or
        # restarting). Do NOT open the catalog directly — a direct write
        # grabs the exclusive lock and can block the daemon from starting
        # (the deadlock where a post-commit `rmx sync` raced a daemon
        # restart and held catalog.duckdb, crash-looping the daemon).
        # Enqueue the work instead; the daemon drains dirty.queue on its
        # next start / refresh tick.
        from refmatrix import launchctl as _lc
        if _lc.is_installed(root):
            if flush_queue:
                _cli.console.print(
                    "[yellow]daemon down[/] — queued paths will flush when "
                    "the daemon restarts"
                )
                return
            proot = (project_root or _cli._cwd()).resolve()
            try:
                paths = ([str(p) for p in files] if files
                         else [str(p) for p in syncmod.changed_since(proot, since)])
            except RuntimeError as e:
                # `git` missing, or `syncmod.GitRefError` (a RuntimeError: the ref and
                # git's stderr, bug-212 2026-11-11) -- one clean `Error:` line, exit 1.
                raise click.ClickException(str(e))
            if paths:
                syncmod.enqueue(root, paths)
            _cli.console.print(
                f"[yellow]daemon down[/] — enqueued {len(paths)} paths for "
                f"the daemon (no direct catalog write)"
            )
            return
        if async_flag and flush_queue:
            # --async only buys you the daemon's fire-and-forget. Without a
            # daemon (and not a daemon-managed store), fall through to the
            # in-process synchronous flush — at least the work gets done.
            pass

    # With no daemon answering, `_store()` below opens the catalog in THIS process through
    # `_store_rw()`, which refuses a catalog git tracks before it opens (bug-212 r1/r2, lead
    # decisions a2 and 2026-11-13). `-i` reaches here with a daemon up too; `_store()` then
    # routes every write through it and nothing opens in-process.
    s = _cli._store()
    proot = (project_root or _cli._cwd()).resolve()

    from refmatrix.store import MemoryOwnershipError
    try:
        _sync_in_process(s, proot, files=files, since=since, flush_queue=flush_queue,
                         invalidate=invalidate, semantic=semantic)
    except (MemoryOwnershipError, syncmod.SyncRefusedError) as exc:
        # A CLEAN failure, the shape the daemon route already gives (`Error: daemon
        # sync_since failed: ...`): exit 1, one `Error:` line on stderr naming the
        # memory and the cause (task 26.2 r1, user requirement 2026-11-10: "if the
        # sync stops in an error, it needs to fail loudly on the commandline or
        # console, not just logs"). ONLY the named refusal classes: any other
        # exception keeps its traceback, so a real crash still reads as one.
        raise click.ClickException(f"sync failed: {exc}") from exc
    except (syncmod.GitRefError, syncmod.GitTimeoutError) as exc:
        # A `--since` ref git rejects (bug-212, 2026-11-11), or a `git diff` past its
        # bound (bug-212 r4, L82): `Error: sync --since <ref> failed: git diff exited N:
        # <git's stderr>` / `... timed out after 10s ...`, exit 1 -- the line the daemon
        # route and the daemon-down enqueue branch print for the same failure.
        raise click.ClickException(str(exc)) from exc


def _sync_in_process(s, proot: Path, *, files, since, flush_queue, invalidate,
                     semantic: bool) -> None:
    """The in-process body of `rmx sync` (no daemon answered), split out so the
    command can put a clean CLI boundary around it (task 26.2 r1, 2026-11-10)."""
    from refmatrix import sync as syncmod

    from refmatrix.store import MemoryOwnershipError
    kept0 = getattr(s, "memory_anchors_kept", 0)
    # `-i` refuses per path like `_sync_paths` (26.2 r2 #s2-1): one unreadable
    # memory row does not stop the other invalidations; it is named after them.
    refused_i: list = []
    for p in invalidate:
        ap = str(Path(p).resolve())
        try:
            s.purge_path(ap)
        except MemoryOwnershipError as exc:
            refused_i.append([ap, str(exc)])
    if invalidate:
        _cli.console.print(f"[yellow]purged[/] {len(invalidate) - len(refused_i)} paths")
        # `-i` purges directly; the bridge-owned anchors it declined are counted
        # on the store and reported like the sync's own (26.2 r1 #b-1).
        _cli._say_memory_anchors_kept(
            {"memory_anchors_kept": getattr(s, "memory_anchors_kept", 0) - kept0})

    if since:
        report = syncmod.sync_since(s, since, project_root=proot, semantic=semantic)
    elif flush_queue:
        # Single-flight: hook setups commonly fire `rmx sync --flush-queue`
        # from Stop, SubagentStop, SessionStart, etc. With the DuckDB
        # backend each invocation needs an exclusive write lock on
        # catalog.duckdb, so concurrent invocations pile up. The queue is
        # shared anyway — if another flush is already running it will drain
        # whatever this call would have. Skip the duplicate silently.
        import fcntl
        lock_path = s.root / "flush.lock"
        with lock_path.open("w") as lockf:
            try:
                fcntl.flock(lockf.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                _cli.console.print("[dim]flush already running — skipping[/]")
                return
            report = syncmod.flush_queue(
                s, project_root=proot, semantic=semantic,
            )
    elif files:
        report = syncmod.sync_files(s, [str(p) for p in files],
                                    project_root=proot, semantic=semantic)
    else:
        if not invalidate:
            raise click.ClickException(
                "give one of --files / --since / --flush-queue / --invalidate")
        report = {"added": 0, "updated": 0, "purged": len(invalidate) - len(refused_i),
                  "touched": 0}

    _cli.console.print(
        f"[green]synced[/] +{report['added']} ~{report['updated']} "
        f"-{report['purged']} (touched={report['touched']})"
    )
    _cli._say_memory_anchors_kept(report)
    _cli._say_gmd_report(report)
    _cli._say_anchors_removed(report)
    # After the batch: the healthy paths are synced, and every refused one is
    # named on stderr with exit 1 (the `sync` command's boundary turns this
    # into `Error: sync failed: ...`; 26.2 r2 #s2-1).
    # A GMD file refused per path (task 31.1 R2, `gmd_refused`) fails the command the same way.
    syncmod.raise_if_refused({"memory_ownership_errors":
                              refused_i + list(report.get("memory_ownership_errors") or []),
                              "gmd_refused": list(report.get("gmd_refused") or [])})


def _tail_ingest_progress(root: Path, job_id: str, files_total: int) -> None:
    """Poll `ingest_gmd_status` and print one line per file event until
    the job's status flips off `running`. Used by `ingest-gmd --progress`
    and `ingest-status --follow`.
    """
    from refmatrix import daemon as daemon_mod
    import time as _time
    cursor = 0
    poll_s = float(os.environ.get("RMX_INGEST_POLL_S", "0.25") or "0.25")
    last_status = "running"
    final_job: dict | None = None
    while True:
        resp = daemon_mod.call(
            root, "ingest_gmd_status",
            {"job_id": job_id, "since_seq": cursor, "limit": 500},
            timeout=30.0,
        )
        if not resp.get("ok"):
            raise click.ClickException(
                resp.get("error", "daemon error")
            )
        job = resp["result"]["job"]
        events = resp["result"].get("events") or []
        for ev in events:
            cursor = max(cursor, ev["seq"])
            n = ev.get("n") or files_total or 0
            click.echo(f"[{ev['phase']} {ev['i']}/{n}] {ev['path']}")
        last_status = job.get("status", "running")
        if last_status != "running":
            final_job = job
            break
        _time.sleep(poll_s)
    if final_job is None:
        return
    if last_status == "error":
        raise click.ClickException(
            f"ingest job {job_id} failed: {final_job.get('error')!r}"
        )
    result = final_job.get("result") or {}
    if "report" in result:
        _cli.console.print(result["report"])
    else:
        _cli.console.print(f"ingest job {job_id} completed")


@_cli.main.command("ingest-status")
@click.argument("job_id", required=False)
@click.option("--follow", "-f", is_flag=True,
              help="Tail per-file progress for a still-running job, "
                   "same as `ingest-gmd --progress`.")
def ingest_status(job_id: str | None, follow: bool):
    """Inspect ingest job state. With no JOB_ID, lists all known jobs.
    With a JOB_ID, prints the job summary; pass --follow to tail
    per-file events until the job finishes."""
    from refmatrix import verbs as _verbs
    root = _cli._root()
    if follow and not job_id:
        raise click.ClickException("--follow requires a JOB_ID")
    try:
        result = _verbs.ingest_status(root, job_id=job_id)
    except _verbs.VerbAbsentError:
        raise click.ClickException(
            "daemon not running — ingest jobs are daemon-resident")
    except _verbs.VerbError as e:
        raise click.ClickException(str(e))
    if follow:
        job = result["job"]
        _tail_ingest_progress(root, job_id, job.get("files_total", 0))
        return
    if "jobs" in result:
        jobs = result["jobs"]
        if not jobs:
            _cli.console.print("[yellow]no ingest jobs known[/]")
            return
        t = Table("job", "status", "progress", "started", "ended")
        for j in jobs:
            t.add_row(
                j["id"], j["status"],
                f"{j['files_done']}/{j['files_total']}",
                _ts_short(j.get("started_at")),
                _ts_short(j.get("ended_at")),
            )
        _cli.console.print(t)
        return
    job = result["job"]
    _cli.console.print(
        f"job {job['id']}  status={job['status']}  "
        f"progress={job['files_done']}/{job['files_total']}"
    )
    if job.get("current_file"):
        _cli.console.print(f"  current: {job['current_file']}")
    if job.get("error"):
        _cli.console.print(f"  error:   {job['error']}")
    # a running job carries `result: None` (the key is set at registration), so `.get(k, {})`
    # returned None and the line crashed on every running job (bug-619's route, 2026-12-07)
    report = (job.get("result") or {}).get("report")
    if report:
        _cli.console.print(report)


def _ts_short(ts: float | None) -> str:
    import datetime as _dt
    if not ts:
        return "-"
    return _dt.datetime.fromtimestamp(ts).strftime("%H:%M:%S")


@_cli.main.command("ingest-gmd")
@click.argument("targets", nargs=-1, required=True,
                type=click.Path(exists=True, path_type=Path))
@click.option("--verbose", "-v", is_flag=True, help="Print per-file progress.")
@click.option("--as-memory", "as_memory", is_flag=True,
              help="Register each doc-level entity as kind=memory with a "
                   "memory_content sidecar populated from the body + "
                   "frontmatter. Required for the doc to surface in "
                   "`rmx memory recall` (which filters on kind=memory). "
                   "Use this when ingesting curated `.md` memory files "
                   "rather than reference docs.")
@click.option("--memory-mtype", "memory_mtype", default="curated",
              show_default=True,
              help="Default mtype assigned when --as-memory is set and "
                   "the frontmatter does not carry an explicit "
                   "`metadata.type`.")
@click.option("--prestage", is_flag=True,
              help="Backfill gmd_content_hash on entities for files whose "
                   "content already matches the live DB. Bootstraps the "
                   "auto-resume fast path so the next ingest skips both "
                   "passes for unchanged files. Does NOT ingest — pairs "
                   "with a regular `ingest-gmd` invocation afterwards.")
@click.option("--detach", is_flag=True,
              help="Start the ingest as a background job and return the "
                   "job id immediately. Use `rmx ingest-status <job_id>` "
                   "to poll. Mutually exclusive with --progress.")
@click.option("--progress", is_flag=True,
              help="Run as a detached job but tail per-file progress in "
                   "the foreground (one line per file: `[i/n] path`). "
                   "Exits when the job finishes. Mutually exclusive with "
                   "--detach.")
@click.option("--dry-run", "dry_run", is_flag=True,
              help="With --as-memory: write nothing; report what the path-aware "
                   "resume gate would refresh (`refresh_pending` and its four "
                   "terms), evaluating the organised-dir rule for every file.")
@click.option("--store-snapshot", "store_snapshot", default=None,
              type=click.Path(exists=True, dir_okay=False, path_type=Path),
              help="With --dry-run: read this COPIED catalog file in-process and "
                   "read-only instead of the live store -- no daemon, no hub, no "
                   "store root resolved. Requires -p/--partition.")
@click.option("--path-map", "path_map", multiple=True, metavar="FROM=TO",
              help="With --dry-run: rewrite stored paths under FROM to TO before "
                   "comparing (a relocated copy of the memdir). Repeatable.")
@click.option("--global", "is_global", is_flag=True,
              help="With --as-memory: write to the shared global store (~/.refmatrix). "
                   "Without it, an --as-memory ingest from a directory with no project "
                   "store is refused, unless it is the home dir's own memory dir (bug-584).")
def ingest_gmd(targets: tuple[Path, ...], verbose: bool,
               as_memory: bool, memory_mtype: str, prestage: bool,
               detach: bool, progress: bool, dry_run: bool = False,
               store_snapshot: "Path | None" = None, path_map: tuple = (),
               is_global: bool = False):
    """Ingest Graph Markdown (GMD) docs. Walks dirs for *.gmd/*.md files
    that carry `gmd:` frontmatter; non-GMD files are skipped.

    Single-active-ingest: a second `ingest-gmd` against the same daemon
    while one is in flight errors out — the two would fight over the
    write lock and interleave their two-pass parse/resolve state.
    """
    if detach and progress:
        raise click.ClickException(
            "--detach and --progress are mutually exclusive"
        )
    if dry_run or store_snapshot or path_map:
        # Task 26.2 AC-3: the one-time refresh, measured. Branches BEFORE
        # `_root()` and any daemon import: a `--store-snapshot` run must never
        # resolve the live root, ping a daemon, or touch the hub.
        click.echo(_ingest_gmd_dry_run(
            [Path(t).resolve() for t in targets], as_memory=as_memory,
            dry_run=dry_run, prestage=prestage, detach=detach or progress,
            store_snapshot=store_snapshot, path_map=path_map))
        return
    from refmatrix import daemon as daemon_mod
    from refmatrix.ingest_gmd import (
        collect_gmd_files, ingest_gmd_paths, prestage_hashes,
        render_ignored_line, render_memory_skip_line,
    )

    resolved = [Path(t).resolve() for t in targets]
    # Task 26.5 AC-7 (bug-213): each target judged against ITS memdir, found from the as-given
    # form before anything resolves it. Refused, one `Error:` line, before a store is touched.
    marker_roots = _memdirs_of_targets(targets) if as_memory else None
    if is_global and not as_memory:
        raise click.UsageError("--global goes with --as-memory: the global store takes memory "
                               "only")
    # bug-584 (L516): a memory ingest resolves its store through the one memory-write check; a
    # store-less dir is refused here, before a daemon is dialled or a row written.
    root = (_cli._memory_write_root(to_global=is_global, sources=resolved) if as_memory
            else _cli._root())
    # Pin partition so --as-memory rows land where `rmx memory list/recall`
    # will see them. The daemon's bound partition is the code-sync target
    # and typically is NOT the caller's memory-<project> partition; without
    # this, ingested memories are orphaned. With --as-memory we mirror
    # `_apply_memory_partition_default`: explicit -p / RMX_PARTITION wins,
    # otherwise default to `memory-<project>`.
    def _ingest_partition(timeout=10.0) -> str:
        if as_memory and not _cli._partition_override \
                and not os.environ.get("RMX_PARTITION"):
            return _cli._memory_partition_default(timeout=timeout)
        return _cli._resolve_partition()
    # --prestage: walk files and stamp gmd_content_hash on existing
    # entities. Does not ingest. Useful to bootstrap auto-resume on a
    # store that was populated by older rmx versions (no hashes
    # recorded).
    if prestage:
        ingest_partition = _ingest_partition()
        if daemon_mod.ping(root):
            resp = daemon_mod.call(root, "prestage_hashes", {
                "targets": [str(p) for p in resolved],
                "partition": ingest_partition,
                # the op walks a memdir with the memory walk (task 26.1 AC-2)
                "as_memory": as_memory,
            }, timeout=600.0)
            if not resp.get("ok"):
                raise click.ClickException(
                    resp.get("error", "daemon error")
                )
            report = resp["result"]
            walk_skipped = list((report.get("walk_skipped") or {}).get("skipped_paths") or [])
            walk_ignored = list(report.get("ignored_paths") or [])
        else:
            s = _cli._store()
            # the no-daemon twin of the `prestage_hashes` op: same walk (r3 m7)
            walk_skipped = []
            walk_ignored = []
            files = collect_gmd_files(resolved, as_memory=as_memory, skipped=walk_skipped,
                                      ignored=walk_ignored)
            with s.with_partition(ingest_partition):
                report = prestage_hashes(s, files)
        # what the memory walk did not take, counted and named (ch-bsd 26.1 #s-3),
        # and what the doc walk's ignore rules excluded (bug-216 R6b)
        skip_line = render_memory_skip_line(walk_skipped)
        if skip_line:
            click.echo(skip_line)
        ign_line = render_ignored_line(walk_ignored)
        if ign_line:
            click.echo(ign_line)
        _cli.console.print(
            f"prestaged: considered={report['considered']} "
            f"written={report['written']} skipped={report['skipped']} "
            f"missing={report['missing']}"
        )
        return
    if detach or progress:
        # A detached job is a DAEMON job (task 1k D1: ONE start, shared with PreCompact's
        # bridge, `start_bridge_job`). Its refusal is the command's one `Error:` line.
        budget = float(os.environ.get("RMX_DETACH_WAIT_S", "10") or "10")
        try:
            job = start_bridge_job(root, resolved, budget_s=budget, verbose=verbose,
                                   as_memory=as_memory, memory_mtype=memory_mtype,
                                   partition_of=_ingest_partition,
                                   marker_roots=marker_roots)
        except BridgeStartRefused as e:
            raise click.ClickException(f"{e} — catch-up skipped; retry shortly, or run "
                                       f"without --detach") from e
        # The start reply names what the memory walk skipped; print it
        # here, the only place a `--detach` caller looks (ch-bsd 26.1 #s-3).
        skip_line = render_memory_skip_line(job.get("skipped_paths") or [])
        if skip_line:
            click.echo(skip_line)
        if "job_id" not in job:
            # nothing to ingest: the op returned without starting a job
            click.echo(str(job.get("report") or "no candidate files found"))
            return
        job_id = job["job_id"]
        files_total = job.get("files_total", 0)
        if detach:
            _cli.console.print(
                f"ingest job {job_id} started "
                f"({files_total} files). "
                f"poll with: rmx ingest-status {job_id}"
            )
            return
        # --progress: foreground poll loop. Tail events + print one
        # line per file. Exit when job status flips off "running".
        _tail_ingest_progress(root, job_id, files_total)
        return
    ingest_partition = _ingest_partition()
    # Synchronous path (default), daemon-up or in-process. Daemon errors
    # immediately if another ingest is already active. The report quotes
    # unresolved `[[wikilinks]]` verbatim — Rich would eat them as markup
    # (`[[foo]]` rendered as `[]`), so it goes out via click.echo.
    rep, st = _cli._ingest_gmd_sync(
        resolved, as_memory=as_memory, memory_mtype=memory_mtype,
        verbose=verbose, partition=ingest_partition, with_stats=True,
        marker_roots=marker_roots,
    )
    click.echo(rep)
    # A non-memory file the removal step refused per path (ruling L322; L325
    # (4) M3): named on an `Error:` line with exit 1, as `rmx sync` does, after
    # the rest of the batch committed (the report above names it too).
    refused = list(st.get("memory_ownership_refused") or [])
    if refused:
        from refmatrix.sync import refusal_summary
        raise click.ClickException(f"ingest-gmd failed: {refusal_summary(refused)}")


def _memdirs_of_targets(targets) -> "list[Path]":
    """The memdir each `--as-memory` target belongs to (task 26.5 AC-7, bug-213), resolved,
    for the bridge's `marker_roots`: `memory_layout.memdir_of` on the target as given.

    A FILE target that no memdir holds is refused with one `Error:` line naming it: judged
    against its own folder, a `savestate_*` file anywhere would be stored as a save-state. A
    DIR target that no memdir holds is its own memdir, as before the fix: an ad-hoc dir
    bridged by hand names its memdir by being the target. A malformed marker met on the way
    places the target at the marker's dir, never read as "not a memdir": the bridge's own marker
    read (`ingest_gmd._OrganisedDirs`) names it in `marker_errors` and takes the path-aware gate,
    and the memories are saved (26.2/26.6; bug-733: refusing here failed the whole bridge)."""
    from refmatrix import memory_layout as _ml
    out: list[Path] = []
    for t in targets:
        given = Path(t)
        try:
            ref = _ml.memdir_of(given)
        except _ml.MemoryLayoutError as exc:
            if exc.memdir is None:
                raise click.ClickException(f"{t}: {exc}") from exc
            out.append(Path(exc.memdir).resolve())
            continue
        if ref is not None:
            out.append(ref.memdir.resolve())
        elif given.is_dir():
            out.append(given.resolve())
        else:
            raise click.ClickException(
                f"{t}: no memory dir holds this file (no ~/.claude/projects/<slug>/memory "
                f"path, no .memory-layout above it, no projects symlink to it); target its "
                f"memory dir instead")
    return out


class BridgeStartRefused(Exception):
    """A detached ingest job that was not started: no daemon, a daemon busy past the budget, an
    ingest already active, or a start op that failed. The message is the one cause line."""


def start_bridge_job(root: Path, targets: "list[Path]", *, budget_s: float,
                     verbose: bool = False, as_memory: bool = True,
                     memory_mtype: str = "curated",
                     partition_of: "Callable[..., str] | None" = None,
                     marker_roots: "list[Path] | None" = None) -> dict:
    """THE start of a detached ingest job on the store's daemon: `ingest-gmd --detach` /
    `--progress` and PreCompact's memory bridge (task 1k D1, L396 (3)) call this one function.
    Returns the start op's reply (`job_id`, `files_total`, `skipped_paths`; or `report` when
    there was nothing to ingest). Raises `BridgeStartRefused` with one line naming why.

    ONE deadline, `budget_s` from the first probe, covers the probe, a busy daemon's wait, the
    memory-partition probe and the start op (bsd-plan2-r4 #s-1, r5 #m-3: separate budgets
    summed to 20 s). A detached job is a DAEMON job: with no daemon it is refused, never run in
    process (the SessionStart bridge would become a 25 s+ foreground ingest). Busy is not absent
    (bsd-plan2 #s-11): a daemon mid-startup or mid-write gets the budget's retries and a
    busy-specific message. PreCompact passes the remainder of its save's deadline with a 2 s
    floor (D1); `ingest-gmd` passes `RMX_DETACH_WAIT_S` (default 10)."""
    import socket as _socket
    import time as _time
    from refmatrix import daemon as daemon_mod, discovery as _disc
    t0 = _time.monotonic()
    deadline = t0 + float(budget_s)

    def left(default: float) -> float:
        return max(0.5, min(default, deadline - _time.monotonic()))

    st = _disc.daemon_status(root, retries=0)
    up = bool(st.get("up"))
    if not up and st.get("busy"):
        # wall-clock budget: each ping already costs its own timeout
        while _time.monotonic() < deadline:
            if daemon_mod.ping(root, timeout=0.5, retries=0):
                up = True
                break
            _time.sleep(0.25)
        if not up:
            raise BridgeStartRefused(
                f"daemon busy pid={st.get('pid')} for {root} (alive, not answering for "
                f"{_time.monotonic() - t0:.1f}s)")
    elif not up:
        raise BridgeStartRefused(f"no daemon running for {root}: a detached ingest job needs "
                                 f"the daemon (`rmx daemon start`)")
    if partition_of is not None:
        partition = partition_of(timeout=left(10.0))
    elif as_memory and not _cli._partition_override and not os.environ.get("RMX_PARTITION"):
        # The memory partition, or no job: PreCompact's bridge (no `partition_of`) never falls
        # back to the project partition on a failed probe the way the CLI's resolver does
        # (`_memory_partition_default`), since a job started there would file the memory rows
        # where recall does not look (and the fallback's warning read as a failure, 1k build).
        from refmatrix import verbs as _verbs
        try:
            partition = _verbs.memory_partition(root, timeout=left(10.0))
        except _verbs.VerbError as e:
            raise BridgeStartRefused(f"the memory partition could not be resolved ({e})") from e
    else:
        partition = _cli._resolve_partition()
    op_args = {"targets": [str(p) for p in targets], "verbose": verbose,
               "as_memory": as_memory, "memory_mtype": memory_mtype, "partition": partition}
    if marker_roots:
        op_args["marker_roots"] = [str(p) for p in marker_roots]
    # The start op runs on the bg pool; a saturated pool or a held writer used to stall it
    # 60 s x 3 behind the "one cheap probe" and end in a blank traceback (bsd-plan2-r4 #s-1).
    try:
        resp = daemon_mod.call(root, "ingest_gmd_start", op_args, timeout=left(budget_s),
                               retries=0)
    except (TimeoutError, _socket.timeout, OSError) as e:
        # Typed and worded by THE classifier (task 3.6 #2, ch-bsd plan-3 r9 #s-1): every
        # OSError here used to read "daemon busy", including a refused or missing socket.
        from refmatrix import verbs as _verbs
        c = _verbs.classify_transport_error(e, op="ingest_gmd_start", root=root,
                                            timeout=left(budget_s))
        raise BridgeStartRefused(
            f"{c} (pid={daemon_mod.read_pid(root) or '?'}; the ingest job was not accepted; "
            f"waited {_time.monotonic() - t0:.1f}s of a {budget_s:g}s budget)") from e
    if not resp.get("ok"):
        raise BridgeStartRefused(str(resp.get("error") or "daemon error"))
    return resp["result"]


def _ingest_gmd_dry_run(resolved: list[Path], *, as_memory: bool, dry_run: bool,
                        prestage: bool, detach: bool, store_snapshot: "Path | None",
                        path_map: tuple) -> str:
    """`rmx ingest-gmd --as-memory --dry-run [--store-snapshot F -p P] [--path-map A=B]`
    (task 26.2 AC-3, ch-bsd plan-26 r3 s2 / r4 s2, 2026-11-10): the bridge's
    one-time path refresh, measured and written nowhere.

    Runs `ingest_gmd.plan_memory_refresh` -- the SAME classifier the bridge's
    gate runs -- with the organised-dir rule on for every file. The live
    memdir is walked read-only; the store side is either the live store's
    lock-free reader (`_read_store`) or, with `--store-snapshot`, a COPIED
    catalog opened in-process read-only: no `daemon_mod`, no hub, no `_root()`.
    Every misuse is refused, never guessed: the flags need `--dry-run` and
    `--as-memory`; a snapshot needs `-p` (it has no root to derive the memory
    partition from, #rd-snapshot-partition) and must hold that partition."""
    from refmatrix.ingest_gmd import collect_gmd_files, parse_path_map, \
        plan_memory_refresh, render_memory_skip_line
    if not dry_run:
        raise click.ClickException("--store-snapshot and --path-map only apply to --dry-run "
                                   "(they never write)")
    if not as_memory:
        raise click.ClickException("--dry-run measures the memory bridge's refresh; "
                                   "pass --as-memory")
    if prestage or detach:
        raise click.ClickException("--dry-run cannot be combined with --prestage, "
                                   "--detach or --progress")
    try:
        pmap = parse_path_map(path_map)
    except ValueError as e:
        raise click.ClickException(str(e)) from e
    skipped: list = []
    files = collect_gmd_files(resolved, as_memory=True, skipped=skipped)

    def _bound(s: Store, partition: str):
        row = s._connect().execute("SELECT id FROM partitions WHERE name = ?",
                                   (partition,)).fetchone()
        if row is None:
            raise click.ClickException(
                f"partition {partition!r} is not in this catalog -- nothing has been "
                f"bridged there; name the memory partition with -p/--partition")
        return s.with_partition(partition)

    if store_snapshot is not None:
        partition = _cli._partition_override
        if not partition:
            raise click.ClickException(
                "--store-snapshot needs -p/--partition: a copied catalog has no store "
                "root to derive the memory partition from")
        snap = Path(store_snapshot).resolve()
        s = Store(snap.parent, partition=partition, read_only=True)
        s.db_path = snap
        try:
            with _bound(s, partition):
                stats = plan_memory_refresh(s, files, path_map=pmap)
        finally:
            s.close()
    else:
        if not _cli._partition_override and not os.environ.get("RMX_PARTITION"):
            partition = _cli._memory_partition_default()
        else:
            partition = _cli._resolve_partition()
        s = _cli._read_store()
        try:
            with _bound(s, partition):
                stats = plan_memory_refresh(s, files, path_map=pmap)
        finally:
            s.close()       # a reader left open blocks this process's next open (bug-112)
    lines = [f"dry-run: {len(files)} file(s) under {', '.join(map(str, resolved))} "
             f"against partition {partition!r} -- nothing written",
             *stats.refresh_lines(always=True),
             f"skipped_unchanged: {stats.skipped_unchanged}",
             *stats.duplicate_lines()]
    if stats.skipped_unparseable:
        lines.append(f"skipped_unparseable: {len(stats.skipped_unparseable)}")
        lines.extend(f"  {p}: {e}" for p, e in stats.skipped_unparseable)
    line = render_memory_skip_line(skipped)
    if line:
        lines.append(line)
    return "\n".join(lines)
