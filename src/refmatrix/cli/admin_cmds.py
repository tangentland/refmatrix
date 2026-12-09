"""`install-hooks`, `upgrade`, `version`, `rules`: `refmatrix.cli.admin_cmds`, a member of the CLI package (task 29.5, ADR 0006).

Moved out of `cli.py` by `tools/split_module.py` from `tools/split_maps/cli.json`; never
hand-edited in the move. A core name is read late as `_cli.<name>`, so a test's patch on
`refmatrix.cli` reaches this code (ADR 0006 #late-core-list)."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
import click

from refmatrix import cli as _cli


@_cli.main.command()
@click.option("--from-dev", type=click.Path(path_type=Path), default=None,
              help="Promote a local dev tree's branch INTO this install instead "
                   "of pulling from GitHub (the dev->deploy ritual). "
                   "Fast-forward only.")
@click.option("--ref", default=None,
              help="Branch or tag to upgrade to (default: the install's current "
                   "branch; 'master' for --from-dev).")
@click.option("--check", is_flag=True,
              help="Dry-run: fetch and report current-vs-available version + "
                   "HEAD, mutating nothing.")
@click.option("--no-restart", is_flag=True,
              help="Skip the daemon restart after installing.")
def upgrade(from_dev, ref, check, no_restart):
    """Self-update this install: fast-forward its git tree, `pip install -e`,
    and restart the daemon, then report the version change.

    Default pulls from `origin/<branch>` (or `--ref`). `--from-dev <path>`
    promotes a local dev tree instead — the dev->deploy ritual, no GitHub
    round-trip. `--check` previews the change read-only. Merges are
    fast-forward only, so a divergent local tree is refused rather than
    rewritten.

    The restart targets the ACTIVE STORE (`_root()`), not the git tree being
    upgraded: handing the repo root to the restart reported `restarted=True`
    having restarted nothing (task 4.6 #b1-root, 2026-10-19)."""
    from refmatrix import upgrade as _up
    store = _cli._root()
    try:
        _up.upgrade(from_dev=from_dev, ref=ref, check=check,
                    restart=not no_restart, log=_cli.console.print,
                    store_root=store if store.is_dir() else None)
    except _up.UpgradeError as e:
        raise click.ClickException(str(e))


def cli_manifest() -> dict:
    """What this runtime's command tree serves (CF2, 0930-CF1, task-cf2 D2): `{version,
    import_path, commands: {"<path>": {"options": {"<form>": {"value": bool, "choices": [..] |
    None}}, "args": [[..] | None, ...], "passthrough": bool}}}`, one entry per command path of
    `cli.main` (the root is `""`; groups and hidden commands included).

    `options` holds every `opts` and `secondary_opts` form of each `click.Option`, the help
    option's included (read through a context, so an inherited `help_option_names` counts);
    `args` the choices of each `click.Choice` argument in order, None for any other, ending at
    a `nargs=-1` argument; `passthrough` is true when the command's context settings set
    `ignore_unknown_options` or `allow_extra_args` (`rmx grep`, `cctree`). Built by walking the
    live tree, so a runtime that dropped a command, an option or a choice answers without it:
    `capabilities` reads it as data and never imports the CLI (ADR 0006)."""
    import refmatrix

    commands: "dict[str, dict]" = {}

    def walk(cmd: click.Command, path: "list[str]", parent: "click.Context | None") -> None:
        ctx = click.Context(cmd, info_name=path[-1] if path else "rmx", parent=parent,
                            **(cmd.context_settings or {}))
        options: "dict[str, dict]" = {}
        args: list = []
        args_open = True
        for p in cmd.get_params(ctx):
            choices = (sorted(str(c) for c in p.type.choices)
                       if isinstance(p.type, click.Choice) else None)
            if isinstance(p, click.Option):
                takes = not (p.is_flag or p.count)
                for form in list(p.opts) + list(p.secondary_opts):
                    options[form] = {"value": takes, "choices": choices}
            elif isinstance(p, click.Argument) and args_open:
                if p.nargs == -1:
                    args_open = False
                    continue
                args.extend([choices] * max(int(p.nargs), 1))
        st = cmd.context_settings or {}
        commands[" ".join(path)] = {
            "options": options, "args": args,
            "passthrough": bool(st.get("ignore_unknown_options") or st.get("allow_extra_args"))}
        if isinstance(cmd, click.Group):
            for name, sub in sorted(cmd.commands.items()):
                walk(sub, path + [name], ctx)

    walk(_cli.main, [], None)
    return {"version": refmatrix.__version__,
            "import_path": str(Path(refmatrix.__file__).resolve().parent),
            "commands": commands}


@_cli.main.command("version")
@click.option("-v", "--verbose", is_flag=True,
              help="Also print which tree this interpreter imports "
                   "(code path, venv tree, editable target) and flag a "
                   "dev-tree mismatch.")
@click.option("--json", "as_json", is_flag=True,
              help="The identity as one JSON line (what `launchctl.binary_identity` "
                   "asks a binary before rendering a plist against it).")
@click.option("--cli", "with_cli", is_flag=True,
              help="With --json: the command tree this runtime serves (every command path, its "
                   "options, choices and choice arguments), as one JSON line: what `rmx "
                   "install-hooks --check` asks the hook runtime (CF2).")
def version_cmd(verbose: bool, as_json: bool, with_cli: bool):
    """Print the installed version; with -v, the runtime identity.

    `rmx --version` is click's eager option and says only the number. The
    number lied on 2026-09-14: the deploy venv imported the dev tree. `-v`
    shows the import path and shouts `[DEV TREE]` when the venv belongs to
    one tree and the code comes from another. `--json --cli` prints the
    manifest (`cli_manifest`) a generated config is checked against."""
    if with_cli:
        if not as_json:
            raise click.UsageError("--cli prints the manifest as JSON: pass --json with it")
        click.echo(json.dumps(cli_manifest(), sort_keys=True))
        return
    from refmatrix import upgrade as _up
    ident = _up.runtime_identity()
    if as_json:
        import json as _json
        click.echo(_json.dumps({k: (str(v) if isinstance(v, Path) else v)
                                for k, v in ident.items()}))
        return
    _cli.console.print(f"refmatrix {ident['version']}")
    if not verbose:
        return
    _cli._print_code_identity(ident["import_path"], ident["dev_tree"], ident)
    if ident.get("dev_tree"):
        _cli.console.print(f"dev reason: {ident.get('dev_reason')}")
    _cli.console.print(f"venv tree: {ident['venv_tree'] or '(none — system interpreter)'}")
    _cli.console.print(f"deploy root: {ident.get('deploy_root') or '(none — RMX_DEPLOY_ROOT unset and no ~/refmatrix)'}")
    _cli.console.print(f"editable target: {ident['editable_target'] or '(none)'}")


@_cli.main.command("install-hooks")
@click.option("--git/--no-git", default=True, help="Install git hooks.")
@click.option("--claude/--no-claude", default=True, help="Install Claude Code hook config.")
@click.option("--briefing/--no-briefing", default=True,
              help="Write .refmatrix/CLAUDE.md so Claude knows rmx is here.")
@click.option("--agent-env/--no-agent-env", default=True,
              help="Write ~/.claude/agent-bashrc.sh (rmx helper functions, "
                   "RMXGREP_MODE) and wire BASH_ENV into the settings env "
                   "block so every agent/subagent shell sources it.")
@click.option("--search/--no-search", default=True,
              help="Install the search hooks: the grep/rg→rmxgrep rewrite "
                   "guard (PreToolUse Bash) and the Grep-tool teach ping "
                   "(PostToolUse Grep), so every agent search feeds the "
                   "graph. Scripts land in ~/.claude/hooks.")
@click.option("--apply", is_flag=True,
              help="Actually write files. Without this flag, prints what would happen.")
@click.option("--force", is_flag=True, help="Overwrite existing files.")
@click.option("--scope", type=click.Choice(["project", "user"]), default="project",
              help="For Claude hooks: write to .claude/settings.json (project, "
                   "committed) or print a snippet for ~/.claude/settings.json (user).")
@click.option("--memory-hooks/--no-memory-hooks", default=True,
              help="SessionStart/UserPromptSubmit/PreCompact memory recall + "
                   "the memory-bridge catch-up.")
@click.option("--primer/--no-primer", default=True,
              help="Regenerate .refmatrix/PRIMER.md at SessionStart.")
@click.option("--scan-prompt/--no-scan-prompt", default=True,
              help="UserPromptSubmit scan-prompt + focus input capture.")
@click.option("--enforce/--no-enforce", "enforce", default=None,
              help="Emit the cat-herder enforcement hooks (enforce-test-to-file, "
                   "enforce-rmx-grep, adr-gate, p20-0 compile). Default: each "
                   "one when its script exists under .claude/.")
@click.option("--composite-every", type=int, default=3, show_default=True,
              help="scan-prompt --composite-every N (0 = off).")
@click.option("--precompact-checkpoint/--no-precompact-checkpoint", default=True,
              help="PreCompact `rmx save-state --precompact --timeout N`: save state (with "
                   "promote), start the memory bridge as a detached job, then print the "
                   "one-line summary instruction. Off: `rmx handoff precompact` prints the "
                   "instruction only, naming the newest save-state.")
@click.option("--stop-promote/--no-stop-promote", default=True,
              help="Stop runs `rmx focus summarize --promote`.")
@click.option("--resume-focus", type=int, default=15, show_default=True,
              help="Rows of the focus block in the handoff file SessionStart compact, clear "
                   "and resume write (`recall-state --handoff --focus-top N`; 0 = off).")
@click.option("--instructions", "instructions_opt", default=None, metavar="EVENTS",
              help="Comma-separated events whose instruction entries are rendered "
                   "(PreCompact, SessionStart, InstructionsLoaded: the compaction marker and "
                   "the instruction ledger's `rules loaded` writer, task-I1.b2; PreToolUse, "
                   "PostToolUse: the dispatcher `rules fire`, whose SessionStart entry reports "
                   "counted hook failures, task-I1.b3). Any listed event also counts the STM "
                   "capture hooks' failures instead of masking them. Recorded in "
                   ".claude/rmx-hooks.json; a later --apply without it keeps the recorded "
                   "list. An empty value or `none` turns them off.")
@click.option("--commit-msg/--no-commit-msg", "commit_msg_opt", default=None,
              help="Window 2's install step (bug-441): the generated `commit-msg` git hook, "
                   "which STOPS a commit on a failing check. Rendered only with this option on "
                   "AND the --instructions option on AND a check compiled; default off (window "
                   "1: checks run as the PostToolUse report only). Recorded in "
                   ".claude/rmx-hooks.json; a later --apply without it keeps the recorded "
                   "value; --no-commit-msg removes a generated hook.")
@click.option("--mod-guard", "mod_guard_opt", default=None, metavar="CLASSES",
              help="Comma-separated stand-down classes (task 24.6 R7: prompt, tool, stop, "
                   "rules): each moved entry of a listed class exits 0 while the mod's fresh "
                   "RMX_MOD_LIVE marker lists its class, so exactly one transport carries it. "
                   "`rules`: the mod answers the compiled table's deny / ask through tool.check "
                   "and delivers a rules context text as entries of tool.call's result context "
                   "(the PreToolUse text held by tool_use_id; the PostToolUse text after the "
                   "call); on a busy daemon it asks `rmx verb run rmx_rules_fire` in the project, "
                   "and allows the call only when that fails too. "
                   "Recorded in .claude/rmx-hooks.json; a later --apply without it keeps the "
                   "recorded list. An empty value or `none` guards nothing. The user's go.")
@click.option("--roster", "roster_opt", default=None, metavar="all|none|NAMES",
              help="Compose this project (task-H1.c): `all`, `none`, or comma-separated "
                   "agent and command names. Recorded in .claude/rmx-hooks.json with the "
                   "detected stacks; a later --apply without it keeps the recorded roster. "
                   "A project with no roster is not composed.")
@click.option("--check", "check_only", is_flag=True,
              help="Diff the installed .claude/settings.json against what this "
                   "version generates under the recorded flags "
                   "(.claude/rmx-hooks.json). Exit 1 on drift. Writes nothing.")
def install_hooks(git, claude, briefing, agent_env, search, apply, force, scope,
                  memory_hooks, primer, scan_prompt, enforce, composite_every,
                  precompact_checkpoint, stop_promote, resume_focus, instructions_opt,
                  commit_msg_opt, mod_guard_opt, roster_opt, check_only):
    """Install, preview, or verify the hooks that keep refmatrix in sync.

    The generated block is the ONLY source of a project's rmx hooks: `--apply`
    writes it (and records the flags), `--check` proves the installed file
    still equals it. Hand-edited hooks are drift, and drift is a failed check."""
    from refmatrix import compose, stacks
    from refmatrix import hooks as hooks_mod
    from refmatrix import instructions

    root = _cli._root()
    project_root = root.parent
    if check_only and roster_opt is not None:
        raise click.UsageError("--roster records a composition; --check writes nothing "
                               "(run --apply --roster first)")
    if roster_opt is not None and scope != "project":
        # bsd-h1c1 r1 M3 (L332): a composition is a project's; at user scope it was ignored
        # with exit 0
        raise click.UsageError("--roster composes a project; it cannot be used with "
                               "--scope user")
    if check_only:
        # The report is printed in both cases: a clean check still lists the local files
        # (task-I1.b1 #d5), and agent/command drift is printed without failing (#agents-leg).
        rep = hooks_mod.check_all(project_root, own_manifest=cli_manifest)
        settings = project_root / '.claude' / 'settings.json'
        if rep.settings_ok and rep.artifacts_ok:
            _cli.console.print(f"[green]hooks in sync[/] {settings}")
        # Name the leg that drifted (bsd-i1b1 r1 #m-1): settings.json only when it did.
        if not rep.settings_ok:
            _cli.console.print(f"[red]hooks drift[/] {settings}")
        if not rep.artifacts_ok:
            _cli.console.print("[red]instruction artifacts out of sync[/] (below)")
        if not rep.runtime_ok:
            # CF2 (task-cf2 D3): the third leg, the runtime that executes the config
            _cli.console.print("[red]runtime: the config names what its runtime does not "
                               "serve[/] (below)")
        if rep.text:
            click.echo(rep.text)
        if not rep.ok:
            raise SystemExit(1)
        return
    try:
        plan = hooks_mod.install(
            project_root=project_root, refmatrix_root=root,
            git=git, claude=claude, briefing=briefing, scope=scope,
            apply=apply, force=force, agent_env=agent_env, search=search,
            memory_hooks=memory_hooks, primer=primer, scan_prompt=scan_prompt,
            composite_every=composite_every or None,
            precompact_checkpoint=precompact_checkpoint, stop_promote=stop_promote,
            resume_focus=resume_focus or None, enforce=enforce,
            # task-I1.b #c-flag: None keeps the recorded list; an explicit value replaces it.
            instructions=hooks_mod.parse_instruction_events(instructions_opt),
            # task-H1.c D1: None keeps the recorded roster; a value records it.
            roster=roster_opt,
            # bug-441: None keeps the recorded value (default off)
            commit_msg=commit_msg_opt,
            # task 24.6 R7: None keeps the recorded classes; a value replaces them
            mod_guard=hooks_mod.parse_mod_guard(mod_guard_opt))
    except (instructions.CompileRefused, compose.ComposeRefused, compose.ComposeAtHome,
            stacks.DetectionError) as exc:
        # task-I1.b1 #d3, task-H1.c D1/D2/D5/D6: a refused unit or composition, or a stack
        # detection that could not run, is loud (stderr names each file and cause, exit 1)
        # and nothing was written.
        raise click.ClickException(str(exc)) from exc
    except ValueError as exc:
        # An unknown --instructions event or --mod-guard class, or a flags file whose recorded
        # list cannot be read
        # (task-I1.b2): exit 1 with the cause, nothing written.
        raise click.ClickException(" ".join(str(exc).split())) from exc
    for line in plan:
        # soft_wrap: a plan line is one line whatever the terminal width (a detection line's
        # stack and cause stay together in a captured log)
        _cli.console.print(line, soft_wrap=True)
    if apply and scope == "project":
        say_runtime_misses(project_root)


def say_runtime_misses(project_root: Path) -> None:
    """CF2 (task-cf2 D3, Q-a): after an `--apply` (or `rmx init`) wrote the config, say each
    capability its runtime lacks (the hook PATH's `rmx`, the session's mod, the bodies it
    wrote), and a runtime that cannot say, then exit 0 as before: the write stands, and a
    deploy that has them closes the window (D4 says it once to the sessions in it)."""
    from rich.markup import escape
    from refmatrix import capabilities
    leg = capabilities.runtime_leg(project_root, own=cli_manifest)
    for line in leg.lines + leg.problems:
        _cli.console.print(escape(line), soft_wrap=True)


@_cli.main.group("rules")
def rules_grp():
    """Instruction units: the one source file of each rule (task-I1.b1, plan-32, ADR-0007).

    `rmx install-hooks --apply` compiles the units of `.claude/{triggers,checks,rules,skills}/`
    and the packaged ones into `.claude/rmx-instructions.json`; `--check` proves every installed
    artifact equals its render and runs each local unit's fixtures."""


@rules_grp.command("replay")
@click.argument("unit_id")
@click.option("--days", type=int, default=30, show_default=True,
              help="How many days of STM tool events to read.")
@click.option("--show", is_flag=True,
              help="Print each hit's matched text (to the terminal only). Without it, hits are "
                   "the session hash, the time and the sha256 of the text.")
def rules_replay(unit_id, days, show):
    """Replay a unit's pattern over the STM ring, read-only (task-I1.b1 #d7).

    Reads `<store>/stm/*.jsonl` as files (no daemon, no store open): the tool events of the
    last DAYS days, the hits of the unit's tool binds (tool, `match`, `unless`). A deny is
    replayed before it ships: the unit is found in the layers by id, compiled or not. The
    limits line says what the ring cannot show."""
    from refmatrix import instructions
    root = _cli._root()
    if days < 1:
        raise click.ClickException("--days must be at least 1")
    try:
        unit = instructions.find_unit(root.parent, unit_id)
    except LookupError as exc:
        raise click.ClickException(str(exc)) from exc
    rep = instructions.replay(root, unit, days=days)
    for line in instructions.format_replay(rep, show=show):
        click.echo(line)


@rules_grp.command("loaded")
def rules_loaded():
    """Record one instruction load in the ledger (hook plumbing; task-I1.b2 #d8).

    The generated `InstructionsLoaded` entry runs this with the envelope on stdin: one
    `loaded` row in `<store>/instructions/ledger.jsonl` (ADR 0007 #ledger-row; no path text,
    a file that is not a unit is `file:<sha256 of its path>`). The entry bakes this project's
    store in; with no store there, nothing is written and that is not an error (ADR 0007
    #consequences): never the global store, never a new store. A row that cannot be written,
    or an unreadable envelope, is ONE stderr line and exit 1 (never 2, bug-308). No daemon
    call: one file append."""
    from refmatrix import instructions
    from refmatrix import stm as stm_mod
    root = _cli._root()
    raw = _cli._hook_stdin_text("rules loaded")
    if not root.is_dir():
        return
    env = stm_mod.read_hook_envelope(raw, root=root, hook="rules loaded",
                                     require_session=True, prose_ok=False)
    if env.envelope is None:
        raise SystemExit(1)             # read_hook_envelope said why, in one line
    try:
        res = instructions.record_loaded(root, env.envelope)
    except (instructions.LedgerWriteError, ValueError) as e:
        raise click.ClickException(" ".join(f"rules loaded: {e}".split())) from None
    problems = list(res["problems"])
    if res["reap_error"]:
        problems.append(f"the row was written; the reap of {res['path']} failed: "
                        f"{res['reap_error']}")
    if problems:
        raise click.ClickException(" ".join(("rules loaded: " + "; ".join(problems)).split()))


@rules_grp.command("fire")
@click.option("--event", type=click.Choice(["PreToolUse", "PostToolUse", "SessionStart"]),
              required=True, help="The hook event the generated entry fires on.")
def rules_fire(event):
    """The instruction dispatcher (hook plumbing; task-I1.b3, ADR 0007 #dispatcher).

    The generated PreToolUse / PostToolUse entry runs this, with the envelope on stdin, only
    after its bash prefilter matched (D2). It reads the compiled table, decides on the call's
    effective targets (D3) and prints at most one JSON object: a deny, a gate (a deny once per
    context, D5), or an inject; never `allow` (D4). On SessionStart it prints the
    once-per-count failure report (D8, D9). Every problem is ONE stderr line and exit 1, AFTER
    the decision is printed: the generated wrapper counts it in `<store>/hook_failures.jsonl`
    and exits 0, so no failure of the dispatcher ever blocks a call (D8, bug-308). No daemon
    call, no store open; its time budget is `RMX_RULES_FIRE_BUDGET_S` or one second inside the
    entry's `timeout`."""
    from refmatrix import instructions
    root = _cli._root()
    raw = _cli._hook_stdin_text(f"rules fire {event}")
    if event == "SessionStart":
        # CF2 (task-cf2 D4): the hook runtime is this process; it judges the project's
        # installed config against its own manifest, said once per change with the calls
        # rejected since (the `skew` rows)
        from refmatrix import capabilities
        runtime = sys.argv[0] if sys.argv and Path(sys.argv[0]).name == "rmx" else "rmx"
        reporter = capabilities.session_reporter(root.parent, manifest=cli_manifest(),
                                                 runtime=str(Path(runtime).absolute())
                                                 if "/" in runtime else runtime)
        try:
            lines, problems = instructions.failure_report(root, capability=reporter)
        except (OSError, ValueError) as e:
            raise click.ClickException(" ".join(f"rules fire SessionStart: the failure report "
                                                f"could not be read: {type(e).__name__}: "
                                                f"{e}".split())) from None
        lines, problems = list(lines), list(problems)
        # task-H1.c3 D14 (AC-22): `practice: none` on startup and resume, read from the
        # compiled file; an envelope or a table it cannot read is a counted problem
        try:
            lines += instructions.practice_lines(root, raw)
        except ValueError as e:
            problems.append(f"the practice line: {e}")
        for line in lines:
            click.echo(line)
        if problems:
            raise click.ClickException(" ".join(("rules fire SessionStart: "
                                                 + "; ".join(problems)).split()))
        return
    # Task 24.2a R8: PreToolUse / PostToolUse are the `rmx_rules_fire` verb's (the dispatcher
    # behind data); this command maps the envelope to it, prints the decision as the one JSON
    # object the hook reads and counts a problem as ONE stderr line and exit 1 AFTER it.
    from refmatrix import verbs as _verbs
    env, why = instructions.parse_envelope(raw)
    if env is None:
        raise click.ClickException(" ".join(f"rules fire {event}: {why}".split()))
    res = _verbs.rules_fire(root, event=event, session=str(env.get("session_id") or ""),
                            envelope=env, started=_cli._CLI_T0)
    out = instructions.render_decision(event, res.get("decision"), res.get("reason"),
                                       res.get("context"))
    if out:
        click.echo(out)
    if res.get("failures"):
        raise click.ClickException(" ".join((f"rules fire {event}: "
                                             + "; ".join(res["failures"])).split()))


@rules_grp.command("check")
@click.option("--on", "on", type=click.Choice(["commit", "merge", "release", "auto"]),
              required=True,
              help="The git event whose checks run; `auto` reads it from the repository "
                   "(MERGE_HEAD: merge; a staged change to pyproject.toml's version line: "
                   "release; else commit), the generated commit-msg hook's form.")
@click.option("--message", default=None,
              help="The commit message file the checks read (RMX_CHECK_MESSAGE); the hook "
                   "passes git's.")
@click.option("--head", "head", is_flag=True,
              help="Judge the commit HEAD names, already made (with --on auto): the command "
                   "the PostToolUse leg names when its budget left a check not judged.")
@click.option("--json", "as_json", is_flag=True, help="Print the verb's result as JSON.")
def rules_check(on, message, head, as_json):
    """Run this repository's compiled check units for a git event (task-I1.e #d1).

    Every `check` unit of the event runs as `sh -c <run>` from the repository root, side by
    side, with RMX_CHECK_ON, RMX_CHECK_FILES (one per line), RMX_CHECK_RANGE,
    RMX_CHECK_MESSAGE and RMX_CHECK_COMMIT set. A merge also runs the commit checks over the
    branch's files; a release runs the commit checks too. Exit 0 when every check passed or
    there is none; exit 1 naming each check that failed or could not run (a command that
    cannot start, or that outlives RMX_CHECK_TIMEOUT_S, 60 s), or naming the compiled table
    when it cannot be read. The generated `commit-msg` hook runs `--on auto`; its non-zero
    exit stops the commit. `--head` judges the commit HEAD names, already made (bug-640: the
    PostToolUse leg names it when its time budget left a check not judged). Rows go to
    `<work tree>/.refmatrix` (or REFMATRIX_ROOT) only when that store exists. No daemon call."""
    from refmatrix import checks
    env_root = os.environ.get("REFMATRIX_ROOT")
    try:
        top = checks.toplevel(_cli._cwd())
    except checks.CheckError as e:
        raise click.ClickException(" ".join(f"rules check: {e}".split())) from None
    root = Path(env_root) if env_root else top / ".refmatrix"
    try:
        res = _rules_verbs().rules_check(root, on, message=message, repo=str(top), head=head)
    except _rules_verbs().VerbError as e:
        raise click.ClickException(" ".join(str(e).split())) from None
    failed = res["failed"]
    if as_json:
        click.echo(json.dumps(res, indent=2, sort_keys=True))
    else:
        # task-H1.c3 D12 (AC-20): a check an exception skipped is listed and counted too
        rep = checks.Report(event=res["event"], results=[
            checks.Result(id=f["id"], sha=None, on=f["on"], text=f["text"],
                          outcome=f["outcome"], why=f["why"], stderr=f["stderr"],
                          seconds=float(f.get("seconds") or 0.0), cause=f.get("cause") or "")
            for f in failed] + [checks.Result(id=i, sha=None, on="", text="", outcome="pass")
                                for i in res["passed"]]
            + [checks.Result(id=s["id"], sha=None, on=s.get("on", ""), text="",
                             outcome=checks.SKIPPED, why=s["why"])
               for s in res.get("skipped", [])], next=res.get("next"))
        for line in checks.format_report(rep):
            click.echo(line, err=bool(failed))
    if res.get("unrecorded"):
        click.echo(f"rmx rules check: {res['unrecorded']}", err=True)
    if res["problems"]:
        click.echo(" ".join(("rmx rules check: " + "; ".join(res["problems"])).split()),
                   err=True)
    if failed or res["problems"]:
        raise SystemExit(1)


def _rules_verbs():
    from refmatrix import verbs as _verbs
    return _verbs


class _BuiltinName(click.Choice):
    """`rules builtin`'s NAME: one of `checks.BUILTINS`, read when the CLI is imported (CF2
    `#builtins`, 680-B1's case 1). An unknown name keeps click's usage line (`Error: Invalid
    value for '{a|b|…}': 'x' is not one of …`) and exits 127, sh's "not found", which is true:
    this runtime has no such builtin. The check runner reads 126/127 as `could not run`, never
    `fail` (its `_CANNOT_START`), and its cause as `skew` by that usage line."""

    def convert(self, value, param, ctx):
        try:
            return super().convert(value, param, ctx)
        except click.BadParameter as e:
            e.exit_code = 127
            raise


def _builtin_names() -> "list[str]":
    from refmatrix import checks
    return sorted(checks.BUILTINS)


@rules_grp.command("builtin")
@click.argument("name", type=_BuiltinName(_builtin_names()))
def rules_builtin(name):
    """One packaged check's logic over git state and files (hook plumbing; task-I1.e #d5).

    A check unit's `run:` calls this (`rmx rules builtin pop-in-commit`); it reads the state
    the runner describes in RMX_CHECK_ON / _FILES / _RANGE / _MESSAGE / _COMMIT, from the
    current repository. Each problem is one stderr line and the exit is 1; a state it cannot
    read is one stderr line and exit 1 too. No daemon call, no store. NAME is one of the
    choices `--help` lists; an unknown one exits 127 (CF2: a check unit naming a builtin this
    runtime lacks could not run, it did not fail)."""
    from refmatrix import checks
    try:
        problems = checks.run_builtin(name, _cli._cwd())
    except checks.CheckError as e:
        raise click.ClickException(" ".join(f"rules builtin {name}: {e}".split())) from None
    for p in problems:
        click.echo(f"{name}: {p}", err=True)
    if problems:
        raise SystemExit(1)
