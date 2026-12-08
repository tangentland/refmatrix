"""`section` (task 35.4 D2, D4): `refmatrix.cli.section_cmds`, a CLI package member (ADR 0006).

Read, replace and set the attributes of one GMD section by `<doc-id>#<anchor>`. Every command is
a twin of the verb `rmx_section` (`read` its `CLI_MAP` twin, the rest `CLI_ACTIONS` twins) and
takes the `rules check` form: the tree is the cwd's git top, `repo` is that top, and the root is
`<top>/.refmatrix`, never opened (no `_root()`, whose fallback is the global store, and no
daemon). This member parses, calls the verb and prints; the logic is `refmatrix.gmd_section`.

Exit codes (D4): 0 done or no change, 1 refused (the reason on stderr), 2 a usage error.
"""
from __future__ import annotations

import contextlib
import json
import signal
import threading
from pathlib import Path

import click

from refmatrix import cli as _cli


def _verbs():
    from refmatrix import verbs as _v
    return _v


def _tree() -> Path:
    from refmatrix import gmd_section
    try:
        return gmd_section.tree_top(_cli._cwd())
    except gmd_section.SectionError as e:
        click.echo(f"Error: rmx section: {e}", err=True)
        raise SystemExit(1) from None


class Terminated(Exception):
    """SIGTERM arrived during a section call (bug-691, A5)."""


@contextlib.contextmanager
def _sigterm_raises():
    """For the call's duration, SIGTERM raises `Terminated` instead of ending the process at once,
    so the wait on the toolkit sees an exception and kills the toolkit's process group before the
    CLI exits (bug-691, bsd-354's re-check of A4: `kill`, `timeout` and a harness send SIGTERM,
    and the default action left the toolkit, in its own session, to write 3.5 s later). The old
    handler is restored after. Only the main thread can set a handler; elsewhere (an embedding
    caller's worker thread) the call runs as before."""
    if threading.current_thread() is not threading.main_thread():
        yield
        return
    def _raise(signum, _frame):
        raise Terminated(f"terminated by signal {signum}")
    old = signal.signal(signal.SIGTERM, _raise)
    try:
        yield
    finally:
        signal.signal(signal.SIGTERM, old)


def _call(ref: str, **kw) -> dict:
    """The verb, in this process, on the cwd's tree. A `VerbArgsError` exits 2, a `VerbError` 1,
    each with its whole reason on stderr."""
    top = _tree()
    v = _verbs()
    try:
        with _sigterm_raises():
            res = v.section(top / ".refmatrix", ref, repo=str(top), **kw)
    except v.VerbArgsError as e:
        click.echo(f"Error: {e}", err=True)
        raise SystemExit(2) from None
    except v.VerbError as e:
        click.echo(f"Error: {e}", err=True)
        raise SystemExit(1) from None
    except Terminated:
        click.echo(f"Error: {ref}: terminated (SIGTERM); the toolkit was stopped before it "
                   "finished", err=True)
        raise SystemExit(143) from None
    # the toolkit's stderr on exit 0, less its own human lines (bsd-354 M2)
    for w in res.get("warnings") or ():
        click.echo(f"rmx section: toolkit warning: {w}", err=True)
    return res


def _json(res: dict) -> None:
    click.echo(json.dumps(res, indent=2, ensure_ascii=False))


def _write_line(res: dict, *, with_base: bool) -> str:
    """D4's one stderr line of a write: `rmx section: <path> #<anchor> dry run|applied|unchanged
    [base <12 hex>] [-> <12 hex>]`, the lint's unjudged findings counted (an `attr set` has no
    base, red-354 spec issue 3)."""
    anchor = res["ref"].strip().strip("[]").rpartition("#")[2]
    state = ("unchanged" if not res.get("changed") else
             "applied" if res.get("applied") else "dry run")
    line = f"rmx section: {res['path']} #{anchor} {state}"
    if with_base and res.get("base"):
        line += f" base {res['base'][:12]}"
    if res.get("applied") and res.get("sha"):
        line += f" -> {res['sha'][:12]}"
    unjudged = (res.get("lint") or {}).get("unjudged") or []
    if unjudged:
        line += (f"; lint: {len(unjudged)} unjudged finding(s): "
                 + "; ".join(f"[{u.get('code')}] {u.get('message')}" for u in unjudged))
    return line


@_cli.main.group("section")
def section_grp():
    """Read or edit one section of a GMD doc by `<doc-id>#<anchor>`, through the GMD toolkit.

    The ref is `<doc-id>#<anchor>`, `<path>.md#<anchor>`, `<project>/<doc-id>#<anchor>` or
    `[[...]]`, resolved in the git work tree of the current directory. The toolkit is the tree's
    tools/gmd/section.py, else ~/claude_tools/gmd/section.py. No store and no daemon: a daemon
    watching the tree ingests the written file.
    """


@section_grp.command("read")
@click.argument("ref")
@click.option("--max-bytes", "max_bytes", type=int, default=16000, show_default=True,
              help="Bound the text to whole lines within N bytes; 0 reads the section whole.")
@click.option("--json", "as_json", is_flag=True, help="Print the verb's result as JSON.")
def section_read(ref, max_bytes, as_json):
    """Print one section's text exactly; its line range, size and sha go to stderr."""
    res = _call(ref, action="read", max_bytes=max_bytes)
    if as_json:
        _json(res)
        return
    click.echo(res["text"], nl=False)
    a, b = res["lines"]
    click.echo(f"rmx section: {res['path']}:{a}-{b} #{res['anchor']} {res['bytes']} B "
               f"sha {res['sha'][:12]}", err=True)
    if res.get("truncated"):
        kids = ", ".join(f"#{c['anchor']} ({c['bytes']} B)" for c in res.get("children") or [])
        click.echo(f"truncated at {len(res['text'].encode('utf-8'))} of {res['bytes']} B; "
                   f"--max-bytes 0 reads it whole; children: {kids or '-'}", err=True)


@section_grp.command("replace")
@click.argument("ref")
@click.option("--content-file", "content_file", required=True,
              help="The section's new text, its anchor line first; `-` reads stdin.")
@click.option("--base", default=None,
              help="12+ hex of the section's sha from a read or a dry run (needed with --apply).")
@click.option("--apply", "apply", is_flag=True, help="Write; without it, a dry run.")
@click.option("--drop-anchor", "drop_anchor", multiple=True,
              help="An anchor the replace may drop (repeatable).")
@click.option("--drop-edge", "drop_edge", multiple=True,
              help="An edge the replace may drop, as a refusal prints it: "
                   "'#<owner> rel: <verb> -> <target>' (repeatable).")
@click.option("--max-bytes", "max_bytes", type=int, default=16000, show_default=True,
              help="Bound the printed diff; 0 prints it whole.")
@click.option("--json", "as_json", is_flag=True, help="Print the verb's result as JSON.")
def section_replace(ref, content_file, base, apply, drop_anchor, drop_edge, max_bytes, as_json):
    """Replace one section: the diff on stdout, one state line on stderr."""
    if content_file == "-":
        content = click.get_text_stream("stdin").read()
    else:
        try:
            content = Path(content_file).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as e:
            click.echo(f"Error: cannot read --content-file {content_file}: "
                       f"{type(e).__name__}: {e}", err=True)
            raise SystemExit(2) from None
    res = _call(ref, action="replace", content=content, base=base, apply=apply,
                drop_anchors=list(drop_anchor), drop_edges=list(drop_edge), max_bytes=max_bytes)
    if as_json:
        _json(res)
        return
    if res.get("diff"):
        click.echo(res["diff"], nl=False)
    click.echo(_write_line(res, with_base=True), err=True)


@section_grp.command("attr-get")
@click.argument("ref")
@click.argument("key", required=False)
@click.option("--json", "as_json", is_flag=True, help="Print the verb's result as JSON.")
def section_attr_get(ref, key, as_json):
    """Print a node's attributes as `key: value` lines, or one KEY's bare value."""
    res = _call(ref, action="attr_get", key=key)
    if as_json:
        _json(res)
        return
    attrs = res.get("attrs") or {}
    if key:
        click.echo(attrs[key])
        return
    for k, val in attrs.items():
        click.echo(f"{k}: {val}")


@section_grp.command("attr-set")
@click.argument("ref")
@click.argument("values", nargs=-1)
@click.option("--unset", "unset", multiple=True, help="A key to remove (repeatable).")
@click.option("--apply/--dry-run", "apply", default=True, show_default=True,
              help="Write (default), or show the diff only.")
@click.option("--json", "as_json", is_flag=True, help="Print the verb's result as JSON.")
def section_attr_set(ref, values, unset, apply, as_json):
    """Set KEY=VALUE attributes of a heading's block and remove --unset keys: the diff on stdout,
    one state line on stderr. The result's sha is the base for a following replace."""
    res = _call(ref, action="attr_set", values=list(values), unset=list(unset), apply=apply)
    if as_json:
        _json(res)
        return
    if res.get("diff"):
        click.echo(res["diff"], nl=False)
    click.echo(_write_line(res, with_base=False), err=True)
