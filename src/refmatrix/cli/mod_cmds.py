"""`mod` (task 24.7 d9, q1, L500): `refmatrix.cli.mod_cmds`, a CLI package member (ADR 0006).

The operator command for the deploy tree's Claude Code mod: `rmx mod status | enable | disable`.
CLI-only (`verbs.INTERNAL_CLI`, as `switch` is, L423): it writes the user's Claude Code settings,
so only the operator runs it, in their own process. This member parses, calls down and prints;
the logic is `refmatrix.modctl` (ADR 0006 #consequence-new-code)."""
from __future__ import annotations

import json

import click

from refmatrix import cli as _cli


@_cli.main.group("mod")
def mod_cmd():
    """Load the deploy tree's Claude Code mod for this user, and show which copy served.

    `enable` adds <deploy tree>/mod to CLAUDE_CODE_PLUGIN_DIRS in the user settings' env block
    ($CLAUDE_CONFIG_DIR/settings.json, else ~/.claude/settings.json), so every session this user
    starts, in every project, loads it as rmx@inline. Each write is backed up, diffed and
    atomic; --dry-run shows the diff only.
    """


def _run(fn, dry_run: bool) -> None:
    from refmatrix import modctl
    try:
        result = fn(dry_run=dry_run)
    except modctl.ModCtlError as e:
        raise click.ClickException(str(e)) from e
    for line in result.lines:
        click.echo(line)


@mod_cmd.command("status")
@click.option("--json", "as_json", is_flag=True, help="One JSON object (the keys are modctl's).")
def mod_status(as_json):
    """The settings read, the deploy copy, installed copies, and the copy each session used."""
    from refmatrix import modctl
    s = modctl.status()
    if as_json:
        click.echo(json.dumps(s, indent=2, ensure_ascii=False))
        return
    for line in modctl.status_lines(s):
        click.echo(line)


@mod_cmd.command("enable")
@click.option("--dry-run", is_flag=True, help="Print the diff; write nothing.")
def mod_enable(dry_run):
    """Add the deploy copy to the user settings' CLAUDE_CODE_PLUGIN_DIRS."""
    from refmatrix import modctl
    _run(modctl.enable, dry_run)


@mod_cmd.command("disable")
@click.option("--dry-run", is_flag=True, help="Print the diff; write nothing.")
def mod_disable(dry_run):
    """Remove the deploy copy from the user settings' CLAUDE_CODE_PLUGIN_DIRS."""
    from refmatrix import modctl
    _run(modctl.disable, dry_run)
