"""`daemon`, `queue`, `watch`, `log`, `cli-log`, `telemetry`, `fingerprint`: `refmatrix.cli.daemon_cmds`, a member of the CLI package (task 29.5, ADR 0006).

Moved out of `cli.py` by `tools/split_module.py` from `tools/split_maps/cli.json`; never
hand-edited in the move. A core name is read late as `_cli.<name>`, so a test's patch on
`refmatrix.cli` reaches this code (ADR 0006 #late-core-list)."""
from __future__ import annotations

from typing import Any
import json
import os
from pathlib import Path
import click
from rich.markup import escape as rich_escape
from rich.table import Table

from refmatrix import cli as _cli


@_cli.main.group()
def daemon():
    """Per-store background process that holds the catalog open and
    serializes writes — bypasses DuckDB's single-writer lock contention
    when many hooks fire concurrently."""


@daemon.command("start")
@click.option(
    "--watch/--no-watch", default=True,
    help="Spawn a watchdog thread that debounces fs events and syncs "
         "changed files automatically. Default on when watchdog is installed.",
)
@click.option(
    "--watch-root", "watch_roots",
    type=click.Path(path_type=Path), default=(), multiple=True,
    help="Directory to watch. Repeat for multiple paths (e.g. project "
         "tree plus the auto-memory dir). Defaults to the parent of the "
         "active `.refmatrix/` (the project root) when omitted.",
)
@click.option(
    "--debounce-ms", type=int, default=500,
    help="Quiet period before flushing a batch of fs events (ms).",
)
@click.option(
    "--semantic/--no-semantic", default=True, show_default=True,
    help="Extract Python imports + docstring keywords. ON by default: without it code entities carry NO searchable terms, and measured across the live fleet 44-83% of code entities had none because no daemon ran with the old opt-in flag. The 0.7.5 bulk-gate made it cheap -- measured warm no-op delta 0.0-0.6s, single-file watcher sync +0.8s.",
)
@click.option(
    "--no-detach", is_flag=True,
    help="Run the daemon in the foreground (do not fork). Use this when "
         "launching under a supervisor like launchd / systemd that owns "
         "the process lifecycle. Required by `rmx daemon launchctl install`.",
)
@click.option(
    "--standalone", is_flag=True,
    help="Always fork a standalone daemon, even if a launchd LaunchAgent "
         "supervises this store. By default a supervised store defers to "
         "launchd (kickstart) so it doesn't spawn an unsupervised orphan.",
)
def daemon_start(watch: bool, watch_roots: tuple[Path, ...], debounce_ms: int,
                 semantic: bool, no_detach: bool, standalone: bool):
    """Start the rmx daemon for the active store. Idempotent: re-running
    while a daemon is already up is a fast no-op (returns its pid).

    Supervision-aware: if a launchd LaunchAgent is loaded for this store,
    a detached start defers to launchd (`launchctl kickstart`) instead of
    forking a standalone daemon, so it never spawns an unsupervised orphan
    that races the supervisor during a crash window. Pass --standalone to
    force a standalone fork anyway, or --no-detach for the foreground
    entrypoint launchd itself invokes."""
    import sys as _sys
    from refmatrix import daemon as daemon_mod
    from refmatrix import launchctl as _lc
    # FIRST: the daemon's children inherit the binary it runs (r6 #b-1).
    _lc.export_service_binary(log=lambda m: click.echo(m, err=True))
    root = _cli._root()
    if not root.is_dir():
        raise click.ClickException(
            f"no refmatrix at {root}. Run `rmx init` first."
        )
    resolved_watch_roots: list[Path] = []
    if watch:
        if watch_roots:
            resolved_watch_roots = [Path(r).resolve() for r in watch_roots]
        else:
            resolved_watch_roots = [root.parent.resolve()]
    if no_detach:
        # Foreground mode for launchd / systemd. Blocks until SIGTERM.
        try:
            from refmatrix import verbs_host  # noqa: F401 -- the verb host registers (ADR 0008)
            daemon_mod.serve_foreground(
                root,
                partition=_cli._resolve_partition(),
                watch_root=resolved_watch_roots or None,
                watch_debounce_ms=debounce_ms,
                watch_semantic=semantic,
            )
        except RuntimeError as e:
            raise click.ClickException(str(e))
        return

    # Detached start. If launchd actively supervises this store, hand the
    # lifecycle to it rather than forking an orphan it doesn't own. macOS
    # only; --standalone forces the fork regardless.
    if not standalone and _sys.platform == "darwin":
        from refmatrix import launchctl as lc
        try:
            loaded = lc.is_loaded(root)
            installed = lc.is_installed(root)
        except Exception:  # noqa: BLE001 — supervision probe is best-effort
            loaded = installed = False
        if loaded:
            # A supervised daemon's watch config lives in the plist; flag
            # start-time watch options that would be silently ignored.
            if watch_roots or semantic or debounce_ms != 500 or not watch:
                _cli.console.print(
                    "[yellow]note:[/] store is launchd-supervised; "
                    "--watch/--watch-root/--debounce-ms/--semantic here are "
                    "ignored (the plist governs). Use `rmx daemon launchctl "
                    "install --force ...` to change supervised watch config."
                )
            try:
                label = lc.kickstart(root)
            except Exception as e:  # noqa: BLE001 — fall back to a fork
                _cli.console.print(
                    f"[yellow]kickstart failed ({e}); starting standalone[/]"
                )
            else:
                pid = daemon_mod.read_pid(root)
                pid_part = f" pid={pid}" if pid else ""
                _cli.console.print(
                    f"[green]daemon supervised[/] (launchd kickstart "
                    f"label={label}){pid_part} root={root}"
                )
                return
        elif installed:
            # Plist present but not loaded → half-configured supervision.
            # Fork standalone this run, but surface the gap.
            _cli.console.print(
                "[yellow]note:[/] a LaunchAgent plist exists for this store "
                "but isn't loaded; forking standalone. Run `rmx daemon "
                "launchctl install --force` to supervise it."
            )

    from refmatrix import verbs_host  # noqa: F401 -- the verb host registers (ADR 0008)
    pid = daemon_mod.spawn_daemon(
        root,
        partition=_cli._resolve_partition(),
        watch_root=resolved_watch_roots or None,
        watch_debounce_ms=debounce_ms,
        watch_semantic=semantic,
    )
    if resolved_watch_roots:
        roots_repr = (
            str(resolved_watch_roots[0])
            if len(resolved_watch_roots) == 1
            else "[" + ", ".join(str(r) for r in resolved_watch_roots) + "]"
        )
        extra = f" watching={roots_repr} (debounce={debounce_ms}ms)"
    else:
        extra = ""
    _cli.console.print(f"[green]daemon running[/] pid={pid} root={root}{extra}")


@daemon.command("stop")
def daemon_stop():
    """Stop the daemon for the active store, if any. Idempotent."""
    from refmatrix import daemon as daemon_mod
    root = _cli._root()
    if daemon_mod.stop_daemon(root):
        _cli.console.print("[green]daemon stopped[/]")
    else:
        raise click.ClickException("daemon did not stop within timeout")


@daemon.command("restart")
@click.option(
    "--watch/--no-watch", "watch", default=True,
    help="Watch the filesystem and auto-sync on change (standalone "
         "respawn only; ignored when launchd-supervised).",
)
@click.option(
    "--watch-root", "watch_roots",
    type=click.Path(path_type=Path), default=(), multiple=True,
    help="Directory to watch on the standalone respawn. Repeat for "
         "multiple. Defaults to the parent of the active `.refmatrix/`.",
)
@click.option(
    "--debounce-ms", type=int, default=500,
    help="Quiet period before flushing a batch of fs events (ms).",
)
@click.option(
    "--semantic/--no-semantic", default=True, show_default=True,
    help="Extract Python imports + docstring keywords. ON by default: without it code entities carry NO searchable terms, and measured across the live fleet 44-83% of code entities had none because no daemon ran with the old opt-in flag. The 0.7.5 bulk-gate made it cheap -- measured warm no-op delta 0.0-0.6s, single-file watcher sync +0.8s.",
)
@click.option(
    "--standalone", is_flag=True,
    help="Force a standalone stop+respawn even if a launchd LaunchAgent "
         "supervises this store (by default a supervised store is "
         "force-restarted via `launchctl kickstart -k`).",
)
@click.option(
    "--relaunch", is_flag=True,
    help="Verify the restart actually swapped the process: poll the new "
         "daemon until it reports a DIFFERENT pid AND the installed version, "
         "SIGKILLing a lingering predecessor and re-kickstarting once if it "
         "clings to the socket. `kickstart -k` only SCHEDULES a spawn -- a "
         "daemon busy in a lock-holding op keeps serving OLD code (and old "
         "op registry) meanwhile, so a plain restart after a deploy can leave "
         "`unknown op` errors. Use this after an upgrade to guarantee the new "
         "code is live before you depend on it.",
)
def daemon_restart(watch: bool, watch_roots: tuple[Path, ...],
                   debounce_ms: int, semantic: bool, standalone: bool,
                   relaunch: bool):
    """Restart the daemon for the active store.

    Supervision-aware: if a launchd LaunchAgent is loaded for this store,
    the running instance is force-restarted in place via
    `launchctl kickstart -k` (launchd keeps owning the lifecycle). Otherwise
    the standalone daemon is stopped and a fresh one is forked. Pass
    --standalone to force the stop+respawn path even under launchd."""
    import sys as _sys
    from refmatrix import daemon as daemon_mod
    root = _cli._root()
    if not root.is_dir():
        raise click.ClickException(
            f"no refmatrix at {root}. Run `rmx init` first."
        )

    import time as _time
    from refmatrix import __version__ as _installed_version
    _old = daemon_mod.served_identity(root, timeout=1.0)
    _old_pid = _old[0] if _old else None

    def _verify_relaunch(kick) -> None:
        """Block until the daemon reports a NEW pid on the installed version.

        `kick` re-issues the restart (used once to clear a clinging
        predecessor). Raises ClickException if it cannot converge -- a loud
        failure is the point: the caller ran --relaunch precisely because a
        silent stale daemon is the hazard."""
        deadline = 40.0
        killed_once = False
        waited = 0.0
        while waited < deadline:
            cur = daemon_mod.served_identity(root, timeout=1.5)
            if cur is not None:
                pid, ver = cur
                new_pid = _old_pid is None or pid != _old_pid
                if new_pid and ver == _installed_version:
                    # ff + relaunch IS the documented deploy path and never
                    # enters `rmx upgrade`, so the code-path check lives
                    # here: the new daemon must import the same tree this
                    # CLI does (bsd-plan1 #b-2).
                    from refmatrix import upgrade as _up
                    mine_ident = _up.runtime_identity()
                    mine = str(mine_ident["import_path"])
                    # Three checks, because in the incident state the CLI and
                    # the daemon share the venv (every plist runs ~/bin/rmx)
                    # and BOTH import the dev tree — the paths MATCH
                    # (bsd-plan1-r2 #b-1): (1) neither side may be a dev tree,
                    # (2) the daemon's code path must be readable, (3) it must
                    # equal this CLI's.
                    try:
                        r = daemon_mod.call(root, "ping", {}, timeout=2.0, retries=1)
                    except Exception as e:  # noqa: BLE001 — reported, not skipped
                        raise click.ClickException(
                            f"relaunched daemon pid={pid} answered version={ver} "
                            f"but its code path cannot be read ({e}); not verified")
                    res = ((r or {}).get("result") or {}) if (r or {}).get("ok") else {}
                    theirs = res.get("code_path")
                    if not theirs:
                        raise click.ClickException(
                            f"relaunched daemon pid={pid} answered version={ver} "
                            f"but reports no code path (pre-0.66.3 daemon?); "
                            f"not verified — `rmx daemon status`")
                    if res.get("identity_error"):
                        raise click.ClickException(
                            f"relaunched daemon pid={pid} answered version={ver} "
                            f"but could not compute its identity "
                            f"({res['identity_error']}); its code_path {theirs} is a "
                            f"fallback guess, not verified — `rmx version -v` inside "
                            f"the daemon's venv")
                    if mine_ident.get("dev_tree") or res.get("dev_tree"):
                        # The ONE wording of the dev-tree rule, per side
                        # (ch-bsd plan-4 r6 #m-2; task 4.6 R6-4).
                        why = []
                        if res.get("dev_tree"):
                            why.append("the daemon: " + _up.dev_tree_message(
                                {"import_path": theirs,
                                 "dev_reason": res.get("dev_reason")}))
                        if mine_ident.get("dev_tree"):
                            why.append("this CLI: " + _up.dev_tree_message(mine_ident))
                        raise click.ClickException(
                            f"[DEV TREE] relaunched daemon pid={pid} imports {theirs} "
                            f"(dev_tree={bool(res.get('dev_tree'))}); this CLI imports "
                            f"{mine} (dev_tree={bool(mine_ident.get('dev_tree'))}) — "
                            + "; ".join(why))
                    if str(theirs) != mine:
                        raise click.ClickException(
                            f"relaunched daemon pid={pid} imports {theirs} but "
                            f"this CLI imports {mine} — code path mismatch; "
                            f"the deploy venv and the daemon must run the "
                            f"same tree (`rmx version -v`)")
                    _cli.console.print(
                        f"[green]relaunch verified[/] pid "
                        f"{_old_pid or '-'}→{pid} version={ver} code={theirs}")
                    return
                # A predecessor still answering on the OLD pid past a short
                # grace is the kickstart-scheduled-but-not-swapped case: kill
                # it once and re-issue the restart so launchd rebinds clean.
                if (not new_pid and _old_pid and waited > 5.0
                        and not killed_once):
                    # A predecessor that still ANSWERS is working; SIGKILL is
                    # for a wedge (stale heartbeat) only — constitution XII;
                    # this `kill -9` had no gate (ch-bsd plan-4 r3 #b-1).
                    hb_age = daemon_mod.heartbeat_age(root)
                    if hb_age <= daemon_mod.HEARTBEAT_STALE_S:
                        raise click.ClickException(
                            f"predecessor pid={_old_pid} still serving v{ver} with a fresh "
                            f"heartbeat ({hb_age:.0f}s): it is working, not wedged, so it is "
                            f"not SIGKILLed. The kick did not take (launchd ThrottleInterval, "
                            f"or a drain still running) — retry `rmx daemon restart "
                            f"--relaunch` in a minute, or `rmx daemon status`")
                    _cli.console.print(
                        f"[yellow]predecessor pid={_old_pid} still serving "
                        f"(v{ver}) with a stale heartbeat ({hb_age:.0f}s); killing and "
                        f"re-issuing restart[/]")
                    try:
                        os.kill(_old_pid, 9)
                    except (ProcessLookupError, PermissionError):
                        pass
                    killed_once = True
                    _time.sleep(1.0)
                    kick()
            _time.sleep(1.5)
            waited += 1.5
        got = daemon_mod.served_identity(root, timeout=1.5)
        raise click.ClickException(
            f"relaunch did not converge in {deadline:.0f}s: installed "
            f"{_installed_version}, daemon now {got} (old pid {_old_pid}). "
            f"The process did not swap — check `rmx daemon status` and the "
            f"launchd job.")

    # launchd-supervised store → force-restart in place, unless overridden.
    if not standalone and _sys.platform == "darwin":
        from refmatrix import launchctl as lc
        try:
            loaded = lc.is_loaded(root)
        except Exception as e:  # noqa: BLE001 — reported; never guessed unsupervised
            # Guessing "unsupervised" here stopped a supervised daemon (exit
            # 0, no KeepAlive respawn) and spawned one beside the label —
            # bug-013, the shape r5 #b-1 found in `upgrade` (task 4.6).
            raise click.ClickException(
                f"could not probe launchd for {root} ({type(e).__name__}: {e}); not "
                f"restarting a daemon that may be supervised. `rmx daemon restart "
                f"--standalone` restarts it outside launchd deliberately")
        if not loaded and lc.is_installed(root):
            # A plist on disk with no loaded label is the bug-013 state (a
            # forced reinstall whose bootstrap failed): the store IS
            # supervised, so bootstrap it — a standalone spawn here would
            # run an unsupervised daemon that launchd will later fight.
            # Through `reinstall` with THE resolver's binary: `install(root)`
            # re-rendered default flags (dropping --no-watch, --debounce-ms,
            # --watch-root, RMX_PARTITION) against `which rmx` (r5 #s-1).
            try:
                lc.reinstall(root, rmx=_cli._plist_rmx())
            except (RuntimeError, FileNotFoundError) as e:
                raise click.ClickException(
                    f"plist installed but label not loaded, and bootstrap failed: {e}")
            _cli.console.print(f"[green]bootstrapped[/] {lc.label_for_root(root)} "
                          f"(plist was installed but not loaded) root={root}")
            if relaunch:
                _verify_relaunch(lambda: lc.kickstart(root, restart=True))
            return
        if loaded:
            if watch_roots or semantic or debounce_ms != 500 or not watch:
                _cli.console.print(
                    "[yellow]note:[/] store is launchd-supervised; "
                    "--watch/--watch-root/--debounce-ms/--semantic here are "
                    "ignored (the plist governs). Use `rmx daemon launchctl "
                    "install --force ...` to change supervised watch config."
                )
            # launchd is a supervisor too (ch-bsd plan-4 r3 #b-1): ONE helper
            # owns the sequence (watchdog pause, graceful stop with the grace,
            # kick without -k when it stopped, resume) — `rmx upgrade` uses it
            # too (r5 #b-1). A kick that fails is an error, never a fallback
            # to the standalone stop+spawn: that stops the already stopped
            # supervised daemon and forks an unsupervised one beside the
            # loaded label — bug-013 (task 4.6 B1.3, 2026-10-19).
            # --relaunch verifies INSIDE the watchdog pause (r6 #s-1): the
            # verify and its clinging-predecessor kick are the relaunch window.
            kw: dict = {}
            if relaunch:
                kw["after_kick"] = lambda: _verify_relaunch(
                    lambda: lc.kickstart(root, restart=True))
            try:
                label, stopped = lc.supervised_restart(root, log=_cli.console.print, **kw)
            except click.ClickException:
                raise                      # the verify's own, already worded
            except Exception as e:  # noqa: BLE001 — reported, exit != 0
                raise click.ClickException(
                    f"launchd restart of {root} failed ({type(e).__name__}: {e}); "
                    f"nothing was spawned beside the label. Check `launchctl print "
                    f"{lc._domain()}/{lc.label_for_root(root)}`, or pass --standalone "
                    f"to restart it outside launchd deliberately")
            pid = daemon_mod.read_pid(root)
            pid_part = f" pid={pid}" if pid else ""
            _cli.console.print(
                f"[green]daemon restarted[/] (launchd kickstart"
                f"{'' if stopped else ' -k'} label={label}){pid_part} root={root}")
            return

    # Standalone path: stop the current daemon with the grace every
    # supervisor uses, and REFUSE to spawn beside one that is still alive —
    # the old 5 s stop withheld its SIGKILL on a fresh heartbeat (right),
    # ignored the False and forked a second daemon onto the same store
    # (ch-bsd plan-4 r3 #b-1).
    _grace = daemon_mod.stop_grace_s()
    _rep: dict = {}
    if not daemon_mod.stop_daemon(root, timeout=_grace, report=_rep):
        raise click.ClickException(
            f"predecessor pid={_rep.get('pid') or daemon_mod.read_pid(root)} still alive "
            f"after the {_grace:g}s grace ({_rep.get('kill') or _rep.get('signal') or 'no signal delivered'}); "
            f"not spawning a second daemon beside it — `rmx daemon status`")
    resolved_watch_roots: list[Path] = []
    if watch:
        if watch_roots:
            resolved_watch_roots = [Path(r).resolve() for r in watch_roots]
        else:
            resolved_watch_roots = [root.parent.resolve()]
    from refmatrix import verbs_host  # noqa: F401 -- the verb host registers (ADR 0008)
    pid = daemon_mod.spawn_daemon(
        root,
        partition=_cli._resolve_partition(),
        watch_root=resolved_watch_roots or None,
        watch_debounce_ms=debounce_ms,
        watch_semantic=semantic,
    )
    if resolved_watch_roots:
        roots_repr = (
            str(resolved_watch_roots[0])
            if len(resolved_watch_roots) == 1
            else "[" + ", ".join(str(r) for r in resolved_watch_roots) + "]"
        )
        extra = f" watching={roots_repr} (debounce={debounce_ms}ms)"
    else:
        extra = ""
    _cli.console.print(f"[green]daemon restarted[/] pid={pid} root={root}{extra}")
    if relaunch:
        def _respawn():
            # The kick stops with the same grace and the same refusal as the
            # standalone stop above: it used `stop_daemon(root)` (the old 5 s),
            # discarded the False and spawned a second daemon beside a live
            # predecessor (ch-bsd plan-4 r4 #s-3; task 4.5 R2, 2026-10-19).
            _kgrace = daemon_mod.stop_grace_s()
            _krep: dict = {}
            if not daemon_mod.stop_daemon(root, timeout=_kgrace, report=_krep):
                raise click.ClickException(
                    f"predecessor pid={_krep.get('pid') or daemon_mod.read_pid(root)} "
                    f"still alive after the {_kgrace:g}s grace "
                    f"({_krep.get('kill') or _krep.get('signal') or 'no signal delivered'}); "
                    f"the relaunch kick is not spawning a second daemon beside it — "
                    f"`rmx daemon status`")
            from refmatrix import verbs_host  # noqa: F401 -- the verb host registers (ADR 0008)
            daemon_mod.spawn_daemon(
                root, partition=_cli._resolve_partition(),
                watch_root=resolved_watch_roots or None,
                watch_debounce_ms=debounce_ms, watch_semantic=semantic)
        _verify_relaunch(_respawn)


def render_derive_warning(status: "dict | None", *,
                          partition: "str | None" = None) -> str:
    """One line when a store's graph was derived by code that is not running,
    and NOTHING when it was (bug-039).

    A green surface stays quiet on purpose. The incident this closes hid in a
    status screen where every line already read fine — adding a cheerful
    `derive: current` line to that screen would bury the one case worth seeing
    among seven that are not.
    """
    if not status:
        return ""
    label = f"derive[{partition}]" if partition else "derive"
    running = status.get("running_version") or "?"
    reason = status.get("reason") or ""
    # ATTRIBUTED (task 15.3). The old line led with the version comparison,
    # which moves on every bump — 34 in ten days — named no pass, and did not
    # say whether the deriving CODE had changed. It read as noise, which is how
    # bug-039's condition hid in a screen where every line already looked fine.
    # Three axes now, in descending order of what a reader should do about it.
    passes = status.get("passes") or []
    behind = sorted(r["pass_name"] for r in passes if r.get("behind_code"))
    if behind:
        return (f"{label}: {', '.join(behind)} derived by code that has since "
                f"CHANGED — re-derive with `rmx reingest --force`"
                + (f"\n  {reason}" if reason else ""))
    if status.get("never_stamped"):
        return (f"{label}: never stamped — whether the graph matches the "
                f"running code is UNKNOWN; `rmx reingest --force` to know"
                + (f"\n  {reason}" if reason else ""))
    if status.get("code_unknown"):
        unknown = sorted(r["pass_name"] for r in passes if r.get("code_unknown"))
        return (f"{label}: {', '.join(unknown)} stamped under an older identity "
                f"scheme — code drift UNKNOWN; `rmx derive status` for detail")
    if status.get("stale"):
        oldest = status.get("oldest_version") or "?"
        # "Version drift only, code unchanged" is a CLAIM, and it needs the
        # per-pass evidence to make it. A status dict with no `passes` is
        # pre-15.1 shaped (or came from a daemon that is), so the only axis
        # available is the version — and the honest line there is the old one.
        # Saying "no re-derive needed" without having compared any code would
        # be the reassuring half of a verdict we did not reach.
        comparable = [r for r in passes if not r.get("code_unknown")]
        if comparable and len(comparable) == len(passes):
            return (f"{label}: derived at {oldest}, running {running} — "
                    f"version drift only, deriving code unchanged "
                    f"(no re-derive needed)")
        return (f"{label}: {oldest} (running {running}) — stale; "
                f"re-derive with `rmx reingest --force`"
                + (f"\n  {reason}" if reason else ""))
    return ""


def render_memory_compile_warning(status: "dict | None", *,
                                  partition: "str | None" = None) -> str:
    """One line PER compile scope whose compiled subjects were derived by an
    older consolidate.py, or exist with NO stamp for that scope; NOTHING when
    every scope is current (task 26.6 R-C, 2026-11-09).

    Separate from `render_derive_warning` on purpose: the compile is excluded
    from the partition verdict (`store._DERIVE_VERDICT_EXCLUDED`), and its
    remedy is `rmx memory compile --apply`, not `rmx reingest --force`. The
    live junk labels were compiled on 2026-07-31, before any stamp existed, and
    no surface said so — hence the unstamped case prints too.

    Per scope (26.6 r1 remedy #rm-stamp-per-scope, ch-bsd r1 #s-1,
    2026-11-10): one shared line let a pattern apply silence a stale memory
    scope. Each stale scope prints its own line naming its own remedy."""
    mc = (status or {}).get("memory_compile") or {}
    scopes = mc.get("scopes")
    if not isinstance(scopes, dict):
        # A daemon from before per-scope stamps answers the memory scope only.
        scopes = {"memory": mc} if mc else {}
    where = f" (partition {partition})" if partition else ""
    lines = []
    for scope in sorted(scopes, key=lambda sc: (sc != "memory", sc)):
        st = scopes[scope] or {}
        if not st.get("needs_compile"):
            continue
        if st.get("unknown"):
            # bug-197 (2026-11-10): a `compiled_scope` this rmx has no pass for
            # — a rollback from a release that writes a new scope, or a
            # hand-edited row. It cannot be judged, so it is said, by name;
            # there is no `--scope <name>` remedy to print for it here.
            lines.append(
                f"memory-compile: scope {scope}: unknown to this rmx{where}; "
                f"{st.get('compiled_subjects', 0)} compiled subject(s) carry it — "
                f"run the rmx that wrote them, or recompile")
            continue
        fix = ("rmx memory compile --apply" if scope == "memory"
               else f"rmx memory compile --apply --scope {scope}")
        if st.get("behind_code"):
            why = "consolidate.py changed since the last compile"
        else:
            why = (f"{st.get('compiled_subjects', 0)} compiled subject(s) and no "
                   f"compile stamp")
        lines.append(f"memory-compile: behind code — {fix}{where}; scope {scope}: {why}")
    return "\n".join(lines)


@daemon.command("status")
@click.option("--json", "as_json", is_flag=True,
              help="One JSON object: root, pid, running, retention per telemetry class.")
def daemon_status(as_json):
    """Report whether the daemon is running for the active store, plus its
    launchd supervision state (one view over both the process and
    supervision layers)."""
    import sys as _sys
    from refmatrix import daemon as daemon_mod
    from refmatrix import retention as _retention
    root = _cli._root()
    if as_json:
        # Task 33.2 D3 (red-332 A1): `retention[<class>]` = {last_tick (null before any run),
        # last_close, offered {count, bytes}, subscriber_failures, last_error}; file reads and
        # one ping, so it answers with the daemon up, busy or down
        pid = daemon_mod.read_pid(root)
        click.echo(json.dumps({"root": str(root), "pid": pid,
                               "running": bool(pid and daemon_mod.ping(root)),
                               "retention": _retention.status(root)}, indent=1,
                              sort_keys=True))
        return
    pending = daemon_mod.read_repair_marker(root)
    if pending:
        # Written by a read surface that hit index drift (plan-4 4.1); boot
        # repairs it, or `rmx repair-index --entities` does it in-band.
        _cli.console.print(
            f"[yellow]repair pending: {pending.get('table')}[/] "
            f"(queued by {pending.get('op', '?')}; a daemon restart runs it, "
            f"or `rmx repair-index --entities`)")
    # A transaction's event spool a writer's open refused (task 33.1 D4): its events are not
    # in facts.log; the catalog holds its rows. Named until the lead removes it.
    from refmatrix.store import refused_log_spools
    for name in refused_log_spools(root):
        _cli.console.print(
            f"[yellow]facts.log spool refused:[/] {name} (its events are not in facts.log; "
            f"the catalog holds the rows; the next compact-log writes their events)",
            soft_wrap=True)
    pid = daemon_mod.read_pid(root)
    healthy = daemon_mod.ping(root) if pid else False
    if pid and healthy:
        _cli.console.print(f"[green]running[/] pid={pid} root={root}")
        # What the DAEMON imported (its ping), not what this CLI imported —
        # separate processes, separate venvs, and on 2026-09-14 separate trees.
        try:
            resp = daemon_mod.call(root, "ping", {}, timeout=2.0, retries=1)
            r = (resp or {}).get("result") or {}
            if r.get("identity_error"):
                # fallback guess from the daemon, not a verification
                _cli.console.print(
                    f"code: {r.get('code_path')}  [yellow][UNVERIFIED][/] — "
                    f"daemon could not compute its identity: {r['identity_error']}")
            elif r.get("code_path"):
                _cli._print_code_identity(r["code_path"], bool(r.get("dev_tree")), r)
            else:
                _cli.console.print("code: [yellow]unknown[/] (ping carries no code path; "
                              "pre-0.66.3 daemon?)  [yellow][UNVERIFIED][/]")
            for err in r.get("sync_errors") or []:
                _cli.console.print(f"[red]{rich_escape(_cli.render_sync_error(err))}[/]",
                              soft_wrap=True)
        except Exception as e:  # noqa: BLE001 — diagnostic line, must not raise
            _cli.console.print(f"code: [dim]unknown ({e})[/]  [yellow][UNVERIFIED][/]")
        # Is the GRAPH as current as the code? `stale_files` cannot answer that
        # (bug-039), and a store whose derive predates the running version is
        # the failure that hid behind ten days of green surfaces.
        try:
            resp = daemon_mod.call(root, "derive_status", {"all": True},
                                   timeout=5.0, retries=1)
            if not (resp or {}).get("ok"):
                # The op ANSWERED with an error. Before bug-197's fix this
                # fell through to an empty result and printed nothing at all —
                # a status screen silent about the one thing it was asked
                # (found by the bug-197 RED author, 2026-11-10).
                err = (resp or {}).get("error") or "derive_status returned no result"
                _cli.console.print(
                    f"derive: [red]error[/] — {rich_escape(str(err))}  "
                    f"[yellow][UNVERIFIED][/]", soft_wrap=True)
                resp = None
            result = (resp or {}).get("result") or {}
            _cli._say_busy(result)
            parts = result.get("partitions")
            if parts:
                # Per partition: the memory partition is the product, and it
                # carries its own `gmd` stamp (ch-bsd plan-12 #m-3).
                for name in sorted(parts):
                    warn = render_derive_warning(parts[name], partition=name)
                    if warn:
                        # ESCAPED: rich parses `[memory-p]` as markup and ate
                        # the partition name outright — the same renderer class
                        # that deleted every wikilink from `--gmd` output
                        # (bsd-plan7-10 r3). Caught here by a test, not live.
                        _cli.console.print(f"[yellow]{rich_escape(warn)}[/]")
                    # Task 26.6 R-C: the compile's own line, never folded
                    # into the partition's derive verdict above.
                    mwarn = render_memory_compile_warning(parts[name], partition=name)
                    if mwarn:
                        _cli.console.print(f"[yellow]{rich_escape(mwarn)}[/]", soft_wrap=True)
            else:
                warn = render_derive_warning(result)
                if warn:
                    _cli.console.print(f"[yellow]{rich_escape(warn)}[/]")
                mwarn = render_memory_compile_warning(result)
                if mwarn:
                    _cli.console.print(f"[yellow]{rich_escape(mwarn)}[/]", soft_wrap=True)
        except Exception as e:  # noqa: BLE001 — diagnostic line, must not raise
            # Unknown is NOT clean on this screen (bsd-plan1 #s-3): the
            # condition that makes a store stale — an ingest under new code —
            # is the condition that makes this probe time out (plan-12 #s-2).
            _cli.console.print(
                f"derive: [dim]unknown ({e})[/]  [yellow][UNVERIFIED][/]")
    elif pid:
        # A live rmx process is BUSY, not stale — socket or no socket: booting
        # (pid written, socket not bound yet), rebuilding an index, or holding
        # the store lock for a write. Saying "stale" invites a kill, which is
        # the wrong move (bsd-plan5-r2 #b-1-r2: the boot window was "stale").
        from refmatrix import discovery as _disc
        if _disc.pid_is_rmx(pid):
            phase = ("starting — socket not bound yet"
                     if not daemon_mod.socket_path(root).exists()
                     else "startup or a long write")
            _cli.console.print(
                f"[yellow]busy[/] pid={pid} root={root} "
                f"(alive, not answering yet — {phase})")
        else:
            _cli.console.print(f"[yellow]stale pid[/] {pid} (process gone or reused)")
    else:
        _cli.console.print("[dim]not running[/]")

    # The hook-writes spool (task-hook-writes-queue D4, 2026-11-24): read from the store
    # directory with the same `hook_writes.counts` `_store_health` reports, so the line
    # shows whether the daemon is up, busy or down -- a spool that is not draining matters
    # most when it is not. Printed only when something waits or was set aside.
    try:
        from refmatrix import hook_writes as _hw
        hwc = _hw.counts(root)
        if hwc["pending"] or hwc["bad"]:
            _cli.console.print(
                f"[yellow]hook_writes:[/] {hwc['pending']} pending, {hwc['bad']} bad "
                f"(unreadable, moved to {rich_escape(str(_hw.bad_dir(root)))})",
                soft_wrap=True)
    except Exception as e:  # noqa: BLE001 — diagnostic line, must not raise
        _cli.console.print(f"hook_writes: [dim]unknown ({rich_escape(str(e))})[/]  "
                      f"[yellow][UNVERIFIED][/]")

    # Task 33.2 D3: one line per telemetry class (last tick, last close, offers, failures)
    for line in _retention.status_lines(root):
        _cli.console.print(rich_escape(line), soft_wrap=True)

    # Supervision layer — best-effort; never let it break process status.
    if _sys.platform != "darwin":
        _cli.console.print("supervised: [dim]n/a (macOS only)[/]")
        return
    try:
        from refmatrix import launchctl as lc
        st = lc.status(root)
    except Exception as e:  # noqa: BLE001 — diagnostic line, must not raise
        _cli.console.print(f"supervised: [dim]unknown ({e})[/]")
        return
    if not st["installed"]:
        _cli.console.print("supervised: [dim]no[/]")
    elif st["loaded"]:
        _cli.console.print(f"supervised: [green]yes[/] (loaded, label={st['label']})")
    else:
        _cli.console.print(
            f"supervised: [yellow]installed, not loaded[/] (label={st['label']})"
        )


@daemon.command("identity")
@click.option("--json", "as_json", is_flag=True, help="Print the verb's result as JSON.")
def daemon_identity(as_json):
    """Show the store's recorded runtime identity (task 24.1 R5): the rmx binary and version
    its daemon runs, the verb-schema hash, its sockets, started_at / stopped_at, and whether
    the record names the live daemon. Reads `<store>/.refmatrix/identity.json`; the twin of
    the `rmx_store_identity` verb. Exit 1 when the store has never recorded one or the
    daemon is up without one."""
    from refmatrix import verbs as _verbs
    try:
        res = _verbs.store_identity(_cli._root())
    except _verbs.VerbError as e:
        raise click.ClickException(" ".join(str(e).split())) from None
    if as_json:
        click.echo(json.dumps(res, indent=2, sort_keys=True))
        return
    live = res["live"]
    state = ("up" if live["up"] else "busy" if live["busy"] else "down")
    click.echo(f"store    {res.get('store_name')}  ({res.get('store_root')})")
    click.echo(f"daemon   {state}  pid={live['pid']}  recorded pid={res.get('pid')}  "
               f"consistent={res['consistent']}")
    click.echo(f"version  {res.get('version')}  started {res.get('started_at')}"
               + (f"  stopped {res['stopped_at']}" if res.get("stopped_at") else ""))
    click.echo(f"rmx      {res.get('rmx_bin') or '(none: ' + str(res.get('rmx_bin_error')) + ')'}")
    click.echo(f"code     {res.get('code_path')}  dev_tree={res.get('dev_tree')}")
    click.echo(f"verbs    {res.get('verb_count')}  schema {res.get('verb_schema_hash')}")
    click.echo(f"socket   {res.get('socket')}")


@daemon.group("launchctl")
def daemon_launchctl():
    """Generate + manage a macOS launchd LaunchAgent for the active store.

    Installs a per-store plist in `~/Library/LaunchAgents/` that runs
    `rmx daemon start --no-detach` at login and restarts on crash.
    User-domain only — no sudo required.
    """


@daemon_launchctl.command("install")
@click.option("--watch/--no-watch", default=True,
              help="Embed --no-watch in the plist's ProgramArguments. "
                   "Default on.")
@click.option("--watch-root", "watch_roots",
              type=click.Path(path_type=Path), default=(), multiple=True,
              help="Directory the supervised daemon should watch. "
                   "Repeat for multiple. Defaults to the parent of the "
                   "active `.refmatrix/`.")
@click.option("--debounce-ms", type=int, default=500,
              help="Watcher debounce window passed to `daemon start`.")
@click.option("--semantic", is_flag=True,
              help="Pass --semantic to `daemon start` for Python "
                   "semantic extraction on watcher syncs.")
@click.option("--force", is_flag=True,
              help="Rewrite the plist and reload even if already "
                   "installed and loaded.")
@click.option("--check", "check_only", is_flag=True,
              help="Compare the installed plist with its render (exit 1 on "
                   "drift); write nothing. Run with the deployed rmx.")
@click.option("--allow-dev", is_flag=True,
              help="Install against a dev-tree binary anyway (deliberate, "
                   "and said out loud).")
def daemon_launchctl_install(watch: bool, watch_roots: tuple[Path, ...],
                             debounce_ms: int, semantic: bool, force: bool,
                             check_only: bool, allow_dev: bool):
    """Install + bootstrap the LaunchAgent plist for the active store.

    `--allow-dev` is the daemon twin of `rmx hub launchctl install
    --allow-dev` (bug-028): the dev-tree refusal has told operators to use
    the override since plan-4 r3, and until task 4.5 (r4 #m-5, 2026-10-19)
    no command exposed it."""
    from refmatrix import launchctl as lc
    root = _cli._root()
    if not root.is_dir():
        raise click.ClickException(
            f"no refmatrix at {root}. Run `rmx init` first."
        )
    # THE resolver: the binary this invocation ran (or $RMX_BIN), never
    # `which rmx` — from a dev shell that refused the deployed binary the
    # operator typed (r5 #s-1, probe P1).
    rmx = _cli._plist_rmx()
    if check_only:
        # The plist carries settings the daemon needs (RMX_SUPERVISED, the
        # rmx path, watch roots); nothing re-rendered it on deploy until
        # ch-bsd plan-4 r2 #b-1. Same shape as `install-hooks --check`.
        ok, why = lc.check(root, rmx=rmx)
        if ok:
            _cli.console.print(f"[green]plist in sync[/] {lc.plist_path(root)}")
            return
        if lc.reason_kind(why) == "identity":
            # Not drift: both drift fixes refuse this binary (r5 #m-1).
            _cli.console.print(f"[red]binary not verified[/] — {why}")
            raise SystemExit(1)
        _cli.console.print(f"[red]plist DRIFT[/] {why}")
        _cli.console.print("fix: `rmx daemon launchctl install --force` (or `rmx hub relaunch-fleet`)")
        raise SystemExit(1)
    roots_list = [Path(r).resolve() for r in watch_roots] or None
    try:
        p = lc.install(
            root, partition=_cli._resolve_partition(),
            watch=watch, debounce_ms=debounce_ms,
            semantic=semantic, force=force,
            watch_roots=roots_list, rmx=rmx, allow_dev=allow_dev,
        )
    except (RuntimeError, FileNotFoundError) as e:
        raise click.ClickException(str(e))
    _cli.console.print(f"[green]installed[/] {p}")
    _cli.console.print(f"label: {lc.label_for_root(root)}")
    _cli.console.print(
        "logs:  "
        f"{root / 'daemon.stdout.log'} / {root / 'daemon.stderr.log'}"
    )


@daemon_launchctl.command("kickstart")
@click.option("-k", "--restart", is_flag=True,
              help="Force-restart the daemon if already running "
                   "(launchctl kickstart -k).")
def daemon_launchctl_kickstart(restart: bool):
    """Ensure the supervised daemon for the active store is running.

    Resolves the store's LaunchAgent label and `launchctl kickstart`s it —
    starts it if down, no-ops if already up, or restarts with -k. Intended
    for SessionStart hooks so a session always begins with a live,
    supervised daemon under the current label naming."""
    from refmatrix import launchctl as lc
    root = _cli._root()
    try:
        label = lc.kickstart(root, restart=restart)
    except (RuntimeError, FileNotFoundError) as e:
        raise click.ClickException(str(e))
    _cli.console.print(f"[green]kickstarted[/] {label}")


@daemon_launchctl.command("uninstall")
def daemon_launchctl_uninstall():
    """Bootout the LaunchAgent and remove its plist file."""
    from refmatrix import launchctl as lc
    root = _cli._root()
    try:
        removed = lc.uninstall(root)
    except RuntimeError as e:
        raise click.ClickException(str(e))
    if removed:
        _cli.console.print(f"[green]uninstalled[/] {lc.plist_path(root)}")
    else:
        _cli.console.print("[dim]no plist to remove[/]")


@daemon_launchctl.command("status")
def daemon_launchctl_status():
    """Show plist path, label, and whether it is installed + loaded."""
    from refmatrix import launchctl as lc
    root = _cli._root()
    st = lc.status(root)
    _cli.console.print(f"label:     {st['label']}")
    _cli.console.print(f"plist:     {st['plist_path']}")
    _cli.console.print(
        "installed: "
        f"{'[green]yes[/]' if st['installed'] else '[dim]no[/]'}"
    )
    _cli.console.print(
        "loaded:    "
        f"{'[green]yes[/]' if st['loaded'] else '[dim]no[/]'}"
    )


@daemon_launchctl.command("print")
@click.option("--watch/--no-watch", default=True)
@click.option("--watch-root", "watch_roots",
              type=click.Path(path_type=Path), default=(), multiple=True)
@click.option("--debounce-ms", type=int, default=500)
@click.option("--semantic", is_flag=True)
def daemon_launchctl_print(watch: bool, watch_roots: tuple[Path, ...],
                           debounce_ms: int, semantic: bool):
    """Render the plist to stdout without installing. Useful for review
    or piping into a different LaunchAgents directory."""
    from refmatrix import launchctl as lc
    root = _cli._root()
    roots_list = [Path(r).resolve() for r in watch_roots] or None
    try:
        data = lc.render_plist(
            root, partition=_cli._resolve_partition(),
            watch=watch, debounce_ms=debounce_ms,
            semantic=semantic, watch_roots=roots_list,
        )
    except FileNotFoundError as e:
        raise click.ClickException(str(e))
    click.echo(data.decode())


@_cli.main.command("fingerprint")
@click.option("--json", "as_json", is_flag=True, help="Machine-readable.")
@click.option("--corpus-encoding", default="project", show_default=True,
              help="How this store's corpus is encoded — an axis of comparability.")
def fingerprint_cmd(as_json: bool, corpus_encoding: str):
    """The conditions a measurement here would be taken under (READ-ONLY).

    A number without a fingerprint is not comparable to another number. On
    2026-09-20 a stale [UNVERIFIED] daemon moved a benchmark 0.433 -> 0.444 with
    no code change (bug-055), and a recorded 0.511 turned out to be a different
    question set. `key` is the comparability key: two runs may share a table
    only if their keys match.

    Exits 1 when the conditions are not trustworthy, so an eval can gate on it.
    """
    import json as _json

    from refmatrix import fingerprint as fp_mod

    out = fp_mod.gather(_cli._root(), corpus_encoding=corpus_encoding)
    if as_json:
        click.echo(_json.dumps(out, indent=2))
    else:
        mark = "[green]trustworthy[/]" if out["trustworthy"] else "[red]NOT trustworthy[/]"
        _cli.console.print(f"[bold]fingerprint[/] {out['key']}  {mark}")
        _cli.console.print(f"  store:    {out['store_root']}")
        _cli.console.print(f"  cli:      {out['cli_version']}   "
                      f"daemon:   {out['daemon_version'] or '[red]UNVERIFIED[/]'}")
        _cli.console.print(f"  code:     {out['daemon_code'] or '[red]unknown[/]'}")
        _cli.console.print(f"  shape:    {out['partition_shape']}   "
                      f"vectors: {', '.join(out['vector_partitions']) or '[red]none[/]'}")
        _cli.console.print(f"  derive:   {'[yellow]stale[/]' if out['derive_stale'] else 'current'}"
                      f"   workers: {out['worker_topology']}"
                      f"   corpus: {out['corpus_encoding']}")
        for reason in out["reasons"]:
            _cli.console.print(f"  [red]![/] {reason}")
    if not out["trustworthy"]:
        raise SystemExit(1)


@_cli.main.group(invoke_without_command=True)
@click.option("--since", default=None, help="Filter to records on or after ISO timestamp prefix.")
@click.option("--top-queried", is_flag=True, help="Just show top-queried concept names.")
@click.option("--zero-results", is_flag=True, help="Just show queries that returned 0.")
@click.option("--context", "as_context", is_flag=True,
              help="What rmx SPENT of the model's context window: bytes "
                   "written to stdout per command, and the per-prompt hook "
                   "budget. Reads cli.log.")
@click.option("--window", type=int, default=5, show_default=True,
              help="With --context: seconds of hook rows treated as one "
                   "prompt's fan-out.")
@click.option("--agent-usage", "agent_usage", is_flag=True,
              help="How the agent used rmx: context (per route), grep (per source / "
                   "answered_by) and recall (per channel, with each outcome) counts and "
                   "p50/p95 latency per invocation, from this store's query.log, cli.log "
                   "and recall-events.jsonl. Rows are classified by "
                   "telemetry.row_provenance: test-artifact and legacy-fixture rows are "
                   "excluded and every exclusion count is printed.")
@click.option("--until", default=None,
              help="With --agent-usage: exclusive ISO-timestamp-prefix upper bound "
                   "(--since is the inclusive lower bound).")
@click.option("--by-session", is_flag=True,
              help="With --agent-usage: also print calls per session.")
@click.option("--include-internal", is_flag=True,
              help="With --agent-usage: keep invocation=internal rows (eval harnesses), "
                   "excluded by default.")
@click.option("--use", "use_report", is_flag=True,
              help="Task U1: each delivered and held-out item of recall-events.jsonl classed "
                   "already-held / caused / informed / ignored from the session's own events "
                   "(used events, STM ring, compaction marker), with its evidence; counts per "
                   "channel, kind and arm, the log's bytes and 7-day growth, and the instruction "
                   "units' deliveries. Read-only: writes nothing.")
@click.option("--format", "fmt", type=click.Choice(["text", "json"]), default="text")
@click.pass_context
def telemetry(ctx, since, top_queried, zero_results, as_context, window, agent_usage, until,
              by_session, include_internal, use_report, fmt):
    """Summarize the query telemetry log.

    A click group since task 33.2 D3 (`invoke_without_command`, so every `rmx telemetry
    [options]` call runs as before); `rmx telemetry retention` answers the archive offer."""
    if ctx.invoked_subcommand is not None:
        return
    from refmatrix.telemetry import (
        summarize, summarize_context, top_queried_concepts,
        zero_result_queries,
    )

    if use_report:
        # Task U1 D8/D9: the report is `use_observations.report`; this command only prints.
        from refmatrix import use_observations as _uo
        rep = _uo.report(_cli._root())
        if fmt == "json":
            click.echo(json.dumps(rep, indent=2, default=str))
        else:
            for line in _uo.report_lines(rep):
                click.echo(line)
        return

    if agent_usage:
        # Task 21.1 R7. The report lives in telemetry (it classifies every row through
        # telemetry.row_provenance, the ONE classifier); this command only fetches the
        # daemon's dropped-read count and prints.
        from refmatrix import telemetry as _tel
        root = _cli._root()
        for line in _tel.agent_usage_report(
                root, since=since, until=until, include_internal=include_internal,
                by_session=by_session, expired_reads=_expired_reads(root)):
            click.echo(line)
        from refmatrix.telemetry import CLI_LOG_NAME, EVENTS_NAME, LOG_NAME
        _say_lifetime(root, (LOG_NAME, CLI_LOG_NAME, EVENTS_NAME), since)
        return

    if as_context:
        # cli.log lives on the root, not in the catalog — no replica read.
        try:
            data = summarize_context(_cli._root(), since=since, window_s=window)
        except ValueError as e:      # a non-integer RMX_HOOK_BUDGET_BYTES, named
            raise click.ClickException(str(e)) from e
        if fmt == "json":
            click.echo(json.dumps(data, indent=2))
            return
        hb = data["hook_budget"]
        _cli.console.print(
            f"[bold]{data['total_bytes']:,} bytes[/] "
            f"(~{data['total_tokens_est']:,} tokens est) over "
            f"{data['counted']:,} counted invocation(s)")
        if data["uncounted"]:
            # Loud: a pre-plan-9 row is UNKNOWN, not free. A small mean beside a
            # large uncounted total is not a cheap surface.
            _cli.console.print(
                f"[yellow]{data['uncounted']:,} invocation(s) predate byte "
                f"accounting[/] — excluded, NOT averaged in as zero")
        t = Table("command", "n", "total", "mean", "p50", "p95", "max")
        for name, m in sorted(data["by_command"].items(),
                              key=lambda kv: -kv[1]["total_bytes"]):
            t.add_row(name, str(m["n"]), f"{m['total_bytes']:,}",
                      f"{m['mean_bytes']:,}", f"{m['p50_bytes']:,}",
                      f"{m['p95_bytes']:,}", f"{m['max_bytes']:,}")
        _cli.console.print(t)
        # Task 25.1 R11 / rev 7 F2: each HOOK producer's bytes against its hook_budget entry.
        pt = Table("producer (hook runs)", "n", "total", "max", "budget", "over")
        for name, m in data["by_producer"].items():
            pt.add_row(name, str(m["n"]), f"{m['total_bytes']:,}", f"{m['max_bytes']:,}",
                       f"{m['budget']:,}", str(m["over_budget"]))
        _cli.console.print(pt)
        _cli.console.print(
            f"\n[bold]per-prompt hook budget[/] over {hb['windows']:,} window(s): "
            f"p50 {hb['p50_bytes']:,} B (~{hb['p50_tokens_est']:,} tok), "
            f"p95 {hb['p95_bytes']:,} B, max {hb['max_bytes']:,} B")
        _cli.console.print(f"[dim]grouping: {hb['grouping']}[/]")
        # task-compaction-as-handoff R3b: handoffs written / pulled / stood down.
        ho = data["handoff"]
        secs = [p_["seconds"] for p_ in ho["pulls"] if isinstance(p_.get("seconds"), (int, float))]
        pc = ho["precompact"]
        click.echo(f"handoff: {len(ho['written'])} written, {len(ho['pulls'])} pulled"
                   + (f" (p50 {sorted(secs)[len(secs) // 2]:.1f} s to the Read)" if secs else "")
                   + f", {len(ho['stand_downs'])} stood down"
                   + f"; PreCompact saves {pc['saves']} ({pc['save_failures']} failed), store "
                     f"commits deferred {pc['commits_deferred']} "
                     f"({pc['commits_deferred_by_bound']} by the bound)"
                   + (f", {ho['unreadable_lines']} unreadable line(s)"
                      if ho["unreadable_lines"] else "")
                   + (f"; {ho['error']}" if ho.get("error") else ""))
        # Task 31.5 R0.6: ONE `capture:` line, plain (never wrapped or marked up), so a
        # capture that stopped is visible where the hook's discarded stderr is not.
        from refmatrix.telemetry import capture_line
        click.echo(capture_line(data["capture"]))
        # task-I1.b2 #d9: the instruction ledger, one plain line per unit and agent type.
        from refmatrix.telemetry import instructions_lines
        for line in instructions_lines(data["instructions"]):
            click.echo(line)
        return

    def _run(s) -> tuple[str, Any]:
        if top_queried:
            return ("top_queried", top_queried_concepts(s))
        if zero_results:
            return ("zero_results", zero_result_queries(s))
        return ("summary", summarize(s, since=since))
    kind, data = _cli._replica_read(_run)

    if kind == "top_queried":
        rows = data
        if fmt == "json":
            click.echo(json.dumps(rows, indent=2))
        else:
            t = Table("concept", "queries")
            for name, n in rows:
                t.add_row(name, str(n))
            _cli.console.print(t)
        return
    if kind == "zero_results":
        rows = data
        if fmt == "json":
            click.echo(json.dumps(rows, indent=2))
        else:
            t = Table("query", "count")
            for name, n in rows:
                t.add_row(name, str(n))
            _cli.console.print(t)
        return

    out = data
    if fmt == "json":
        click.echo(json.dumps(out, indent=2))
        return

    if out["total"] == 0:
        _cli.console.print("[yellow]no telemetry records[/]")
        return

    _cli.console.print(f"[bold]total queries:[/] {out['total']}")
    _say_lifetime(_cli._root(), ("query.log", "cli.log"), since)
    _cli.console.print(
        f"[bold]latency p50/p95/p99:[/] "
        f"{out['latency_p50_ms']}ms / {out['latency_p95_ms']}ms / {out['latency_p99_ms']}ms"
    )
    _cli.console.print(
        f"[bold]zero-result:[/] {out['zero_result_count']} | "
        f"[bold]errors:[/] {out['error_count']}"
    )
    # The outcome split is printed, not just counted: `errors` used to absorb
    # grep's no-match exit and a closed pipe, and the rows those became have
    # to be visible somewhere or the fix just hides them (bug-052).
    _oc = out.get("by_outcome") or {}
    if _oc:
        _cli.console.print("[bold]outcomes:[/] " + "  ".join(
            f"{k}={_oc[k]}" for k in ("ok", "empty", "consumer-closed", "error")
            if _oc.get(k)))
    t = Table("kind", "count", title="by kind")
    for k, n in sorted(out["by_kind"].items(), key=lambda kv: -kv[1]):
        t.add_row(k, str(n))
    _cli.console.print(t)
    t = Table("body", "count", title="top queries")
    for body, n in out["top_queries"]:
        t.add_row(body[:80], str(n))
    _cli.console.print(t)
    if out["zero_result_examples"]:
        _cli.console.print("\n[bold]recent zero-result queries:[/]")
        for body in out["zero_result_examples"]:
            _cli.console.print(f"  {body}")


def _expired_reads(root: Path) -> str:
    """The daemon's dropped-read count (`_op_stats`' `expired_reads`, bug-116), or why it
    is unavailable — a daemon that did not answer is never reported as 0 (task 21.1 R7)."""
    from refmatrix import daemon as daemon_mod
    if not daemon_mod.socket_path(root).exists():
        return "unavailable (daemon down)"
    try:
        resp = daemon_mod.call(root, "stats", {}, timeout=10.0, retries=0)
    except (OSError, ValueError) as e:
        # Worded by THE transport classifier (bug-137, 2026-10-19): this handler said "daemon
        # did not answer" for a refused socket too, and plan-3's transport guard flagged it at
        # the 0.80.1 merge. ValueError covers the empty-reply JSONDecodeError of a daemon
        # dying mid-request, which the classifier calls busy.
        from refmatrix import verbs as _verbs
        c = _verbs.classify_transport_error(e, op="stats", root=root, timeout=10.0)
        return f"unavailable ({c})"
    if not resp.get("ok"):
        return f"unavailable (stats refused: {resp.get('error')})"
    n = (resp.get("result") or {}).get("expired_reads")
    return str(int(n)) if isinstance(n, int) else "unavailable (daemon predates the counter)"




def _say_lifetime(root: Path, classes, since) -> None:
    """Task 33.2 D4: one line of lifetime totals from the rollup (plus the raw rows it does not
    cover), and one when the window starts before the oldest raw row on disk."""
    from refmatrix import retention
    try:
        for line in retention.lifetime_line(root, classes, since):
            click.echo(line)
    except (OSError, ValueError) as e:
        click.echo(f"lifetime rows: unreadable ({type(e).__name__}: {e})", err=True)


@telemetry.command("retention")
@click.option("--archive", "archive_dir", type=click.Path(file_okay=False, path_type=Path),
              default=None, help="Move each offered segment to DIR/<store-name>/<class>/, "
                                 "checked by size and sha256, then remove it from the store.")
@click.option("--delete", "do_delete", is_flag=True,
              help="Remove the offered segments after a yes (their rows stay in the rollup).")
@click.option("--yes", is_flag=True, help="With --delete: no prompt.")
@click.option("--class", "classes", multiple=True,
              help="Only this class (repeatable): cli.log, query.log, the recall event log, "
                   "hook_failures.jsonl.")
def telemetry_retention(archive_dir, do_delete, yes, classes):
    """List the telemetry segments offered for archiving, or answer the offer (task 33.2 D3).

    The store's daemon rolls each closed segment up (kept forever) and offers a segment past
    60 days or past its class's 128 MiB; nothing is deleted unasked. `--archive DIR` moves the
    offered segments out; `--delete` removes them after a yes. Both act only on offered segments
    (never the live file or an unoffered segment), roll a segment's rows up first, print one
    line per segment and exit 1 naming any segment left. A CLI admin command, not a verb: no
    agent deletes telemetry."""
    import sys as _sys
    from refmatrix import discovery, retention
    if archive_dir is not None and do_delete:
        raise click.UsageError("--archive and --delete are two answers; give one")
    root = _cli._root()
    bad = [c for c in classes if c not in retention.CLASSES]
    if bad:
        raise click.BadParameter(f"{', '.join(bad)}: not a telemetry class "
                                 f"({', '.join(retention.CLASSES)})", param_hint="--class")
    cls = tuple(classes) or retention.CLASSES
    try:
        for line in retention.listing(root, cls):
            click.echo(line)
        targets = retention.answer_targets(root, cls)
    except (OSError, ValueError) as e:
        raise click.ClickException(f"telemetry retention: {type(e).__name__}: {e}") from None
    if archive_dir is None and not do_delete:
        return
    if not targets:
        return
    if archive_dir is not None:
        lines, left = retention.archive(root, archive_dir, targets,
                                        discovery.store_name(root))
    else:
        if not yes:
            if not _sys.stdin.isatty():
                raise click.ClickException(
                    f"--delete with no terminal and no --yes reads no answer: kept "
                    f"{len(targets)} segment(s): {', '.join(o['segment'] for o in targets)}")
            if not click.confirm(f"remove {len(targets)} segment(s) listed above?",
                                 default=False):
                raise click.ClickException(
                    f"answered no: kept {len(targets)} segment(s): "
                    f"{', '.join(o['segment'] for o in targets)}")
        lines, left = retention.delete(root, targets)
    for line in lines:
        click.echo(line)
    if left:
        raise click.ClickException(f"{len(left)} segment(s) left in the store: "
                                   f"{', '.join(left)}")

@_cli.main.group("queue", invoke_without_command=True)
@click.pass_context
def queue_cmd(ctx):
    """Show or manage the dirty (change) queue.

    Bare `rmx queue` lists pending paths; `rmx queue clear` empties it."""
    if ctx.invoked_subcommand is not None:
        return
    from refmatrix import sync as syncmod
    q = _cli._root() / syncmod.QUEUE_FILE
    if not q.exists():
        _cli.console.print("[dim]queue is empty[/]")
        return
    for line in q.read_text().splitlines():
        if line.strip():
            _cli.console.print(line)


@queue_cmd.command("clear")
@click.option("--flush", is_flag=True,
              help="Drain AND process the queued paths (like `sync "
                   "--flush-queue`) instead of discarding them.")
@click.option("-y", "--yes", is_flag=True, help="Skip the confirmation prompt.")
def queue_clear(flush, yes):
    """Empty the dirty queue.

    Default DISCARDS the pending paths without ingesting them — just drops
    `dirty.queue`. Use this to abandon a stale backlog the daemon keeps
    re-attempting. `--flush` instead drains and syncs the paths (identical to
    `rmx sync --flush-queue`), so no pending work is lost.

    Note: this only touches the hook-populated change queue. It does NOT clear
    `stale_files` (tracked rows whose on-disk mtime drifted, or whose path
    vanished) — resolve those with `rmx sync` / `rmx vacuum`."""
    from refmatrix import sync as syncmod
    root = _cli._root()
    q = root / syncmod.QUEUE_FILE

    if flush:
        # Reuse the daemon-routed flush the `sync` command already implements.
        ctx = click.get_current_context()
        ctx.invoke(_cli.sync, flush_queue=True)
        return

    # Discard path: dirty.queue is a plain hook-appended text file, never the
    # catalog — safe to unlink directly whether the daemon is up or down. The
    # daemon's next drain simply finds no file. No lock needed.
    if not q.exists():
        _cli.console.print("[dim]queue is empty[/]")
        return
    pending = [ln for ln in q.read_text().splitlines() if ln.strip()]
    if not pending:
        q.unlink()
        _cli.console.print("[dim]queue is empty[/]")
        return
    if not yes:
        click.confirm(
            f"Discard {len(pending)} pending path(s) without ingesting?",
            abort=True,
        )
    q.unlink()
    _cli.console.print(f"[green]cleared[/] {len(pending)} pending path(s) (discarded)")


@_cli.main.command()
@click.argument("path", type=click.Path(exists=True, path_type=Path), default=".")
@click.option("--semantic", is_flag=True, help="Run Python semantic enrichment on each batch.")
@click.option("--debounce", default=500, type=int, help="Debounce window in ms (default 500).")
def watch(path, semantic, debounce):
    """Watch a directory and sync on debounced batches of changes. Ctrl-C to stop."""
    from refmatrix.watch import run_watcher

    s = _cli._store()
    project_root = Path(path).resolve()
    _cli.console.print(
        f"[green]watching[/] {project_root} "
        f"(debounce={debounce}ms, semantic={semantic})"
    )
    _cli.console.print("[dim]Ctrl-C to stop[/]")

    def on_batch(paths, report):
        _cli.console.print(
            f"[cyan]synced[/] {len(paths)} path(s) "
            f"+{report['added']} ~{report['updated']} -{report['purged']}"
        )
        _cli._say_memory_anchors_kept(report)
        _cli._say_gmd_report(report)             # bsd-350 B1: every counter, every route
        _cli._say_anchors_removed(report)        # L305 / L325 (3): every route
        # Paths refused per path (a memory's unreadable row, 26.2; a refused GMD file, task
        # 31.1 R2): named on the terminal through the one accessor. The foreground watcher
        # keeps running; the refused file is refused again on its next event.
        from refmatrix.sync import refusal_summary, sync_refusals
        refused = sync_refusals(report)
        if refused:
            click.echo(f"Error: watch flush failed: {refusal_summary(refused)}", err=True)

    try:
        run_watcher(s, project_root, semantic=semantic,
                    debounce_ms=debounce, on_batch=on_batch)
    except RuntimeError as e:
        raise click.ClickException(str(e))
    _cli.console.print("[yellow]watcher stopped[/]")


@_cli.main.command("cli-log")
@click.option("--tail", "-n", type=int, default=20,
              help="Show last N invocations (default 20). Ignored with --summary.")
@click.option("--grep", "-g", "pattern", default=None,
              help="Substring match against the joined argv.")
@click.option("--summary", "-s", is_flag=True,
              help="Print aggregate stats instead of records.")
@click.option("--since", default=None,
              help="ISO timestamp prefix filter, e.g. 2026-05-26 or 2026-05-26T10.")
@click.option("--errors", "errors_only", is_flag=True,
              help="Only show invocations with non-zero exit_code.")
@click.option("--json", "as_json", is_flag=True,
              help="Emit raw JSONL instead of formatted output.")
def cli_log(tail: int, pattern: str | None, summary: bool, since: str | None,
            errors_only: bool, as_json: bool):
    """Inspect the rmx CLI invocation log (.refmatrix/cli.log).

    Each line records: ts, argv, cwd, exit_code, latency_ms, error, pid.
    Disable logging with REFMATRIX_NO_TELEMETRY=1."""
    from refmatrix.telemetry import read_cli_log, summarize_cli_log

    root = _cli._root()

    if summary:
        stats = summarize_cli_log(root, since=since)
        if as_json:
            _cli.console.print(json.dumps(stats, indent=2))
            return
        if stats.get("total", 0) == 0:
            _cli.console.print("[yellow]no cli.log entries[/]")
            return
        _cli.console.print(f"[bold]total:[/] {stats['total']}  "
                      f"[bold]errors:[/] {stats['error_count']} "
                      f"({stats['error_rate']*100:.1f}%)  "
                      f"[bold]nonzero exits:[/] "
                      f"{stats.get('nonzero_exit_rate', 0.0)*100:.1f}%")
        _oc = stats.get("by_outcome") or {}
        if _oc:
            _cli.console.print("[bold]outcomes:[/] " + "  ".join(
                f"{k}={_oc[k]}"
                for k in ("ok", "empty", "consumer-closed", "error")
                if _oc.get(k)))
        _cli.console.print(f"[bold]latency ms:[/] p50={stats['latency_p50_ms']} "
                      f"p95={stats['latency_p95_ms']} "
                      f"p99={stats['latency_p99_ms']} "
                      f"max={stats['latency_max_ms']}")
        t = Table(title="by subcommand", show_header=True)
        t.add_column("subcommand"); t.add_column("count", justify="right")
        for sub, c in list(stats["by_subcommand"].items())[:20]:
            t.add_row(sub, str(c))
        _cli.console.print(t)
        t = Table(title="top invocations", show_header=True)
        t.add_column("argv"); t.add_column("count", justify="right")
        for argv_str, c in stats["top_invocations"]:
            t.add_row(argv_str, str(c))
        _cli.console.print(t)
        if stats["error_examples"]:
            t = Table(title="recent errors", show_header=True)
            t.add_column("ts"); t.add_column("argv"); t.add_column("error")
            for e in stats["error_examples"]:
                t.add_row(e.get("ts") or "", " ".join(e.get("argv") or []),
                          e.get("error") or "")
            _cli.console.print(t)
        return

    rows = read_cli_log(root, since=since)
    if pattern:
        rows = [r for r in rows if pattern in " ".join(r.get("argv") or [])]
    if errors_only:
        rows = [r for r in rows if r.get("exit_code", 0) != 0]
    rows = rows[-tail:] if tail > 0 else rows

    if as_json:
        for r in rows:
            _cli.console.print(json.dumps(r))
        return

    if not rows:
        _cli.console.print("[yellow]no matching entries[/]")
        return

    t = Table(show_header=True)
    t.add_column("ts"); t.add_column("argv"); t.add_column("exit", justify="right")
    t.add_column("ms", justify="right"); t.add_column("error")
    for r in rows:
        argv = " ".join(r.get("argv") or [])
        code = r.get("exit_code", 0)
        code_str = f"[red]{code}[/]" if code else str(code)
        t.add_row(
            r.get("ts") or "",
            argv,
            code_str,
            str(r.get("latency_ms") or 0),
            r.get("error") or "",
        )
    _cli.console.print(t)


# name -> (filename, one-line description). Order = display order.
_LOG_REGISTRY: "dict[str, tuple[str, str]]" = {
    "cli":         ("cli.log", "CLI invocations (argv, exit, latency)"),
    "query":       ("query.log", "query strings + result counts"),
    "facts":       ("facts.log", "every mutation (entities/links) — append log, can be huge"),
    "daemon":      ("daemon.stderr.log", "daemon stderr (crashes, tracebacks)"),
    "daemon-out":  ("daemon.stdout.log", "daemon stdout"),
    "rmxd":        ("rmxd.log", "daemon internal log (ingest progress, ops)"),
    "sync":        ("sync.log", "sync / watcher activity"),
    "session":     ("session-indexer.stderr.log", "session-indexer stderr"),
    "session-out": ("session-indexer.stdout.log", "session-indexer stdout"),
    "compact":     ("compact.log", "catalog compaction"),
}


def _fmt_bytes(n: int) -> str:
    f = float(n)
    for unit in ("B", "K", "M", "G"):
        if f < 1024 or unit == "G":
            return f"{f:.0f}{unit}" if unit == "B" else f"{f:.1f}{unit}"
        f /= 1024
    return f"{f:.1f}T"


def _read_log_tail(path: Path, n: int, pattern: str | None,
                   cap: int = 4_000_000) -> "list[str]":
    """Last `n` lines of `path`, optionally filtered by substring `pattern`,
    reading at most the trailing `cap` bytes so a multi-GB log is never loaded
    whole. The filter therefore applies to the recent window, not the whole
    file (use `--path` + your own tools for a full scan). Task 33.2 D5: a telemetry ledger's
    window is its class's (the newest segment continues it past a rotation); `rmxd.log`'s
    window does not include `rmxd.log.1`."""
    from refmatrix import jsonl_ledger
    raw, _capped = jsonl_ledger.tail_class_bytes(path, cap)
    lines = raw.decode("utf-8", "replace").splitlines()
    if pattern:
        lines = [ln for ln in lines if pattern in ln]
    return lines[-n:] if n > 0 else lines


@_cli.main.command("log")
@click.argument("name", required=False)
@click.argument("pattern", required=False)
@click.option("--tail", "-n", type=int, default=40,
              help="Show last N lines (default 40). 0 = whole read window.")
@click.option("--follow", "-f", is_flag=True, help="Follow the log (tail -f).")
@click.option("--path", "show_path", is_flag=True,
              help="Print the log's file path and exit.")
def log_cmd(name: "str | None", pattern: "str | None", tail: int,
            follow: bool, show_path: bool):
    """List or tail refmatrix's logs under .refmatrix/.

    \b
    rmx log                 list available logs with sizes
    rmx log daemon          tail the daemon stderr log
    rmx log cli foo         tail cli.log, only lines containing 'foo'
    rmx log facts -n 100    last 100 facts.log lines
    rmx log rmxd -f         follow the daemon log

    Tailing reads only the end of the file, so the (potentially multi-GB)
    facts.log is never loaded whole."""
    root = _cli._root()

    if not name:
        t = Table(title=f"logs under {root}", show_header=True)
        t.add_column("name", style="bold")
        t.add_column("file")
        t.add_column("size", justify="right")
        t.add_column("what")
        for lname, (fn, desc) in _LOG_REGISTRY.items():
            p = root / fn
            size = _fmt_bytes(p.stat().st_size) if p.exists() else "[dim]-[/]"
            t.add_row(lname, fn, size, desc)
        _cli.console.print(t)
        _cli.console.print("[dim]rmx log <name> [pattern] [-n N] [-f][/]")
        return

    if name not in _LOG_REGISTRY:
        raise click.ClickException(
            f"unknown log '{name}'. Known: {', '.join(_LOG_REGISTRY)}"
        )
    p = root / _LOG_REGISTRY[name][0]
    if show_path:
        _cli.console.print(str(p))
        return
    from refmatrix import jsonl_ledger
    if not jsonl_ledger.class_files(p):
        _cli.console.print(f"[yellow]{p} does not exist yet[/]")
        return

    if follow:
        import shlex
        import subprocess
        # -F, not -f: the file is reopened after a rotation (task 33.2 D2, D7)
        cmd = f"tail -n {max(tail, 0)} -F {shlex.quote(str(p))}"
        if pattern:
            cmd += f" | grep --line-buffered -F -- {shlex.quote(pattern)}"
        try:
            subprocess.run(cmd, shell=True)
        except KeyboardInterrupt:
            pass
        return

    lines = _read_log_tail(p, tail, pattern)
    if not lines:
        _cli.console.print("[yellow]no matching lines in the read window[/]")
        return
    for ln in lines:
        _cli.console.print(ln, markup=False, highlight=False)
