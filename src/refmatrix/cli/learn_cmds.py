"""`learn`: `refmatrix.cli.learn_cmds`, a member of the CLI package (task 29.5, ADR 0006).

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
