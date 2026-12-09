"""`learn` and `switch` (L423): `refmatrix.cli.learn_cmds`, a CLI package member (29.5, ADR 0006).

Moved out of `cli.py` by `tools/split_module.py` from `tools/split_maps/cli.json`; never
hand-edited in the move. A core name is read late as `_cli.<name>`, so a test's patch on
`refmatrix.cli` reaches this code (ADR 0006 #late-core-list)."""
from __future__ import annotations

import click

from refmatrix import cli as _cli


@_cli.main.group("learn", invoke_without_command=True)
@click.pass_context
def learn_cmd(ctx):
    """Turn the grep->graph learning loop off or on, and say what decided it.

    `rmx grep --no-learn` governs ONE invocation. This governs the machine: the
    daemon drains the learn queue on its own tick, and the PreToolUse rewrite
    hook spawns `rmx grep` itself, so neither ever sees a shell flag. The state
    is a marker file (`learn.off`) precisely so the hook can read it with a
    file test and a CLI with a dead daemon can read it at all.
    """
    if ctx.invoked_subcommand is None:
        ctx.invoke(learn_status)


@learn_cmd.command("status")
def learn_status():
    """Print the effective state AND which rule decided it."""
    from refmatrix import learn_switch as _ls
    root = _cli._root()
    d = _ls.decision(root)
    state = "[green]ON[/]" if d.enabled else "[red]OFF[/]"
    _cli.console.print(f"learning {state}  (rule: {d.rule})")
    if getattr(d, "marker_error", None):
        # #m-3: the fall-through lands on ON, so an unreadable marker must not
        # be the quiet half of this surface.
        _cli.console.print(f"[red]marker UNREADABLE[/] {d.marker_error} — learning "
                      f"is ON because the marker could not be read, not "
                      f"because it is absent")
    if d.rejected_env is not None:
        # The operator's typo, shown rather than absorbed: a value that is
        # neither on nor off must not read as either answer.
        _cli.console.print(
            f"[yellow]rejected[/] {_ls.ENV_VAR}={d.rejected_env!r} — not one of "
            f"on/off/1/0/true/false/yes/no; it was ignored")
    sm, gm = _ls.store_marker(root), _ls.global_marker()
    # `marker_state`, not `exists()` (bug-080): `exists()` says False for a
    # marker it could not read, which printed "-" one line below the
    # marker_error saying the opposite.
    for label, m in (("store ", sm), ("global", gm)):
        st = _ls.marker_state(m)
        shown = {"present": "present", "absent": "-"}.get(st, "[red]UNREADABLE[/]")
        _cli.console.print(f"  {label} marker: {m}  {shown}", soft_wrap=True)
    # The hook copies (rewriter, rmxgrep, rmxrg) cannot print — they report an
    # unreadable marker to this log instead. Shown here so it is read.
    log = _ls.switch_log()
    try:
        reports = log.read_text().splitlines() if log.exists() else []
    except OSError as e:
        reports = [f"0 (could not read {log}: {type(e).__name__})"]
    # The last 24 h only, with a readable time (ch-bsd r4 MEH): the log is
    # append-only, and a report from last month is not today's state.
    import time as _time
    recent = []
    malformed = 0
    for line in reports:
        head, _, rest = line.partition(" ")
        try:
            ts = float(head)
        except ValueError:
            malformed += 1          # counted and said, never skipped silently
            continue
        if ts == 0 or _time.time() - ts < 86400:
            recent.append((ts, rest))
    if malformed:
        _cli.console.print(f"[yellow]hook reports[/] {malformed} malformed line(s) "
                      f"in {log}", soft_wrap=True)
    if recent:
        ts, rest = recent[-1]
        when = _time.strftime("%Y-%m-%d %H:%M", _time.localtime(ts)) if ts else "?"
        _cli.console.print(f"[yellow]hook reports (24 h)[/] {len(recent)} in {log}; "
                      f"latest {when}: {rest}", soft_wrap=True)
    if not d.enabled:
        from refmatrix import learn_queue as _lq
        _cli.console.print(f"  queued teach records: {_lq.pending_lines(root)} "
                      f"(kept, not dropped — they apply when learning is on)")


def _set_learning(on: bool, is_global: bool) -> None:
    from refmatrix import learn_switch as _ls
    root = _cli._root()
    scope = "global" if is_global else "store"
    marker = _ls.set_enabled(root, on, scope=scope)
    word = "on" if on else "off"
    _cli.console.print(f"learning {word} for the {scope} scope ({marker})")
    # The scopes are independent, so turning it on here can leave it off
    # overall. Saying the effective state prevents "I turned it on and nothing
    # learned" (the shape of feedback_check_the_sibling_condition).
    d = _ls.decision(root)
    if d.enabled is not on:
        _cli.console.print(f"[yellow]note[/] effective state is still "
                      f"{'ON' if d.enabled else 'OFF'} (rule: {d.rule})")


@learn_cmd.command("off")
@click.option("--global", "is_global", is_flag=True,
              help="Write the user-level marker (~/.refmatrix/learn.off) "
                   "instead of this store's.")
def learn_off(is_global):
    """Stop every site from teaching the graph."""
    _set_learning(False, is_global)


@learn_cmd.command("on")
@click.option("--global", "is_global", is_flag=True,
              help="Clear the user-level marker instead of this store's.")
def learn_on(is_global):
    """Let the graph learn again."""
    _set_learning(True, is_global)


# ---- L423 (1): the injection-point switch --------------------------------------------------

def _switch_names() -> list:
    from refmatrix import switches as _sw
    return sorted(_sw.SWITCHES)


@_cli.main.command("switch")
@click.argument("name", type=click.Choice(_switch_names()))
@click.argument("action", type=click.Choice(["status", "on", "off"]), default="status",
                required=False)
@click.option("--global", "is_global", is_flag=True,
              help="on/off: write or clear the user-level marker (<rmx home>/switches/"
                   "NAME.off, rmx home = RMX_HOME, else ~/.refmatrix) instead of this store's.")
def switch_cmd(name, action, is_global):
    """Pause or resume an injection point; bare `rmx switch NAME` is its status.

    L423 (1), 2026-12-01: `scan-prompt` pauses the generated UserPromptSubmit entry's context
    block (a hook or mod push; an explicit `rmx scan-prompt` still answers), so it can be
    compared with tool-keyed injection. L600 (2026-12-08): `prompt-recall` pauses the
    UserPromptSubmit memory pack and `curator` the hooks' curator line (each a hook or mod push;
    an explicit `rmx memory recall` / `rmx curator status` still answers). A store marker and a
    user-level marker; either one turns the point off. Every flip is a dated line, shown by
    status.
    """
    from refmatrix import switches as _sw
    root = _cli._root()
    if action == "status":
        if is_global:
            raise click.UsageError("--global goes with on or off; status reads both scopes")
        _switch_status(root, name)
        return
    on = action == "on"
    scope = "global" if is_global else "store"
    try:
        marker = _sw.set_on(root, name, on, scope=scope)
    except OSError as e:
        raise click.ClickException(_sw.switch_line(
            "flip-unrecorded", name=name, action=action, scope=scope,
            error=f"{type(e).__name__}: {e}")) from e
    _cli.console.print(f"{name} {action} for the {scope} scope ({marker})", soft_wrap=True)
    st = _sw.state(root, name)
    if st.marker_error:
        click.echo(f"rmx: switch {name}: marker UNREADABLE: {st.marker_error}", err=True)
    if st.on is not on:
        # The scopes are independent: on here can leave it off overall (as `rmx learn on`).
        _cli.console.print(f"[yellow]note[/] effective state is still "
                           f"{'ON' if st.on else 'OFF'} (rule: {st.rule})")


def _switch_status(root, name: str) -> None:
    from refmatrix import learn_switch as _ls, switches as _sw
    st = _sw.state(root, name)
    word = "[green]ON[/]" if st.on else "[red]OFF[/]"
    _cli.console.print(f"{name} {word}  (rule: {st.rule})")
    _cli.console.print(f"  pauses: {_sw.SWITCHES[name]}", soft_wrap=True)
    if st.marker_error:
        # The walk falls through an unreadable marker, so the answer can read ON while the
        # operator's OFF marker is there: said here AND on stderr, never read as absent.
        _cli.console.print(f"[red]marker UNREADABLE[/] {st.marker_error} -- the switch reads "
                           f"{'ON' if st.on else 'OFF'} because that marker could not be read",
                           soft_wrap=True)
        click.echo(f"rmx: switch {name}: marker UNREADABLE: {st.marker_error}", err=True)
    for label, m in (("store ", _sw.store_marker(root, name)), ("global", _sw.global_marker(name))):
        ms = _ls.marker_state(m)
        shown = {"present": "present", "absent": "-"}.get(ms, "[red]UNREADABLE[/]")
        _cli.console.print(f"  {label} marker: {m}  {shown}", soft_wrap=True)
    # bsd-0904 B2 (L426): the hook path cannot print (its stderr is discarded), so its reports
    # are kept in `<rmx home>/switch-hook-reports.log` and shown here, the last day's.
    from rich.markup import escape as _esc
    import time as _time
    reports, rproblems = _sw.recent_hook_reports(name)
    for p in rproblems:
        _cli.console.print(f"[yellow]hook reports[/] {_esc(p)}", soft_wrap=True)
        click.echo(f"rmx: switch {name}: hook reports: {p}", err=True)
    if reports:
        ts, rest = reports[-1]
        when = _time.strftime("%Y-%m-%d %H:%M", _time.localtime(ts))
        _cli.console.print(f"[yellow]hook reports (24 h)[/] {len(reports)} in "
                           f"{_esc(str(_sw.hook_reports_log()))}; latest {when}: {_esc(rest)}",
                           soft_wrap=True)
    flip, problems = _sw.last_flip(root, name)
    for p in problems:
        _cli.console.print(f"[yellow]flip log[/] {p}", soft_wrap=True)
        click.echo(f"rmx: switch {name}: flip log: {p}", err=True)
    if flip is None:
        _cli.console.print("  last flip: none")
    else:
        _cli.console.print(f"  last flip: {flip['at']} {flip.get('state', '?')} "
                           f"({flip.get('scope', '?')})", soft_wrap=True)
