"""`grep`: `refmatrix.cli.grep_cmds`, a member of the CLI package (task 29.5, ADR 0006).

Moved out of `cli.py` by `tools/split_module.py` from `tools/split_maps/cli.json`; never
hand-edited in the move. A core name is read late as `_cli.<name>`, so a test's patch on
`refmatrix.cli` reaches this code (ADR 0006 #late-core-list)."""
from __future__ import annotations

from typing import Callable
import os
from pathlib import Path
import click
from refmatrix.telemetry import log_query

from refmatrix import cli as _cli


def _parse_grep_flags(s: str | None) -> dict:
    """Parse a grep-style flag bundle string into a dict of bool flags.
    Accepts space-separated or bundled forms: '-il', '-i -l', '-inl', '-i'.
    Unknown letters raise click.UsageError."""
    f = {
        "ignore_case": None, "files_only": False, "count": False,
        "invert": False, "word": False, "force_substring": False,
        "force_regex": False, "files_without_match": False,
        "whole_line": False,
        # Output-shaping knobs. NOT pipe-only: a named-file read is a drop-in
        # read and honours them too (bug-060). `_resolve_output_shape` turns
        # these into the one shape every render path consults.
        "line_number": False, "with_filename": None, "quiet": False,
        "only_matching": False, "max_count": None, "after": 0, "before": 0,
    }
    if not s:
        return f
    # Every letter the argv parser honours. `h`/`o` were missing while legal
    # in argv, so `--flags '-o'` raised "unknown letter" for a flag the same
    # command accepted positionally (bug-060).
    valid = "irIRnLlcvwFEHho"
    for chunk in s.split():
        if not chunk.startswith("-") or len(chunk) < 2:
            raise click.UsageError(
                f"--flags: '{chunk}' is not a grep-style flag (need leading dash)"
            )
        for ch in chunk[1:]:
            if ch not in valid:
                raise click.UsageError(
                    f"--flags: unknown letter '-{ch}'. Recognized: {valid}"
                )
            if ch == "i":
                f["ignore_case"] = True
            elif ch == "I":
                f["ignore_case"] = False
            elif ch == "l":
                f["files_only"] = True
            elif ch == "L":
                f["files_without_match"] = True
            elif ch == "c":
                f["count"] = True
            elif ch == "v":
                f["invert"] = True
            elif ch == "w":
                f["word"] = True
            elif ch == "o":
                f["only_matching"] = True
            elif ch == "h":
                f["with_filename"] = False
            elif ch == "H":
                f["with_filename"] = True
            elif ch == "n":
                f["line_number"] = True
            elif ch == "F":
                f["force_substring"] = True
            elif ch == "E":
                f["force_regex"] = True
            # r, n, H are accepted but no-op
    if f["force_substring"] and f["force_regex"]:
        raise click.UsageError("--flags: -F and -E are mutually exclusive")
    if f["files_only"] and f["files_without_match"]:
        raise click.UsageError("--flags: -l and -L are mutually exclusive")
    return f


# Bare grep/rg flag compatibility. `rmx grep -rn "pat" src/` should behave like
# a drop-in for grep/rg so a rewrite hook can route EVERY search through the
# learning grep. Three flag classes:
#   - ANSWER: changes which rows match → honored (or fail loud if unsupported).
#   - FORMAT: only changes rendering/recursion rmx already does → ignored + note.
#   - VALUE: consumes the next token (so it can't be mistaken for the pattern).
_GREP_VALUE_FLAGS = {"-e", "-A", "-B", "-C", "-m", "-g", "--glob", "-t",
                     "--max-count", "--after-context", "--before-context",
                     "--context", "--include", "--exclude", "--exclude-dir",
                     "--iglob", "-T", "--type-not"}


# FORMAT/recursion flags rmx grep ignores (its output is always path:line, it
# always searches the whole index): line numbers, filename toggles, only-match,
# recursion, binary/color/heading knobs.
_GREP_FORMAT_FLAGS = set("nHhroRasIbTup")


_GREP_FORMAT_LONG = {"--color", "--colour", "--no-heading", "--heading",
                     "--line-number", "--no-line-number", "--with-filename",
                     "--no-filename", "--only-matching", "--recursive",
                     "--no-messages", "--binary-files", "--null"}


# Output-shaping flags. rmx grep stands in for grep byte-for-byte on a pipe AND
# on a named-file read, so these are honoured in both — gating them on
# `stdin_mode` is what made `-o` a dead flag on a file read (bug-060).
_GREP_STDIN_SHORT = {
    "n": lambda gf: gf.__setitem__("line_number", True),
    "H": lambda gf: gf.__setitem__("with_filename", True),
    "h": lambda gf: gf.__setitem__("with_filename", False),
    "o": lambda gf: gf.__setitem__("only_matching", True),
}


_GREP_STDIN_LONG = {
    "--line-number": _GREP_STDIN_SHORT["n"],
    "--no-line-number": lambda gf: gf.__setitem__("line_number", False),
    "--with-filename": _GREP_STDIN_SHORT["H"],
    "--no-filename": _GREP_STDIN_SHORT["h"],
    "--only-matching": _GREP_STDIN_SHORT["o"],
}


def _split_grep_argv(tokens: list) -> tuple:
    """Split a raw grep-style argv into (flag_tokens, pattern, paths, warnings).

    Honors `--` (end of flags), `-e PAT` (explicit pattern), and value-taking
    flags (-A/-B/-C/-m/-g/-t) so their argument is never mistaken for the
    pattern. The first non-flag token (or the `-e` value) is the pattern; the
    rest are paths. A pattern beginning with `-` requires `--`."""
    flags: list = []
    pattern = None
    pattern_from_file = False
    paths: list = []
    warnings: list = []
    i = 0
    n = len(tokens)
    end_of_flags = False
    while i < n:
        tok = str(tokens[i])
        if not end_of_flags and tok == "--":
            end_of_flags = True
            i += 1
            continue
        is_flag = (not end_of_flags) and tok.startswith("-") and tok != "-"
        if is_flag:
            # -e PAT: the value IS the pattern.
            base = tok.split("=", 1)[0]
            # -f FILE / --file=FILE: grep's PATTERN FILE. The patterns come
            # from the file, so every positional is a path (2026-10-07: the
            # rmx `-f` bundle is gone and `-f` means what it means to grep).
            if base in ("-f", "--file"):
                flags.append(tok)
                if "=" not in tok and i + 1 < n:
                    flags.append(str(tokens[i + 1])); i += 1
                pattern_from_file = True
                i += 1
                continue
            if base == "-e" or base == "--regexp":
                if "=" in tok:
                    pattern = tok.split("=", 1)[1]
                elif i + 1 < n:
                    pattern = str(tokens[i + 1]); i += 1
                i += 1
                continue
            flags.append(tok)
            # consume a value token for value-flags written separately (-C 3).
            if base in _GREP_VALUE_FLAGS and "=" not in tok and i + 1 < n:
                flags.append(str(tokens[i + 1])); i += 1
            i += 1
            continue
        # non-flag: pattern first, then paths (all paths under -f FILE).
        if pattern is None and not pattern_from_file:
            pattern = tok
        else:
            paths.append(tok)
        i += 1
    return flags, pattern, paths, warnings


def _grep_bare_flags(flag_tokens: list, gf: dict, stdin_mode: bool = False) -> tuple:
    """Fold bare grep/rg flag tokens into `gf` (mutated in place) with grep
    semantics. Returns (ignored_note | None, error | None, delegate | list).

    ANSWER flags are honored on the index; FORMAT flags are ignored (surfaced
    in the note); a valid grep/rg flag the index CANNOT express (path filters
    -g/--glob/-t/--include, context -A/-B/-C, per-file -m, unknown letters/
    longs, -NUM) lands in `delegate` — the caller then bypasses the index and
    runs the real tool with the original argv, so every flag keeps its real
    semantics. `error` is reserved for genuinely malformed input (bad numeric
    value, mutually exclusive flags).

    Under `stdin_mode` (pipe filtering, no index involved) rmx grep IS grep, so
    the rendering flags -n/-H/-h/-o/-q and the value flags -m/-A/-B/-C are
    honored rather than ignored."""
    ignored: list = []
    delegate: list = []
    j = 0
    n = len(flag_tokens)
    while j < n:
        tok = str(flag_tokens[j]); j += 1
        base = tok.split("=", 1)[0]
        # value-flags: their consumed argument was appended right after them.
        if base in _GREP_VALUE_FLAGS:
            has_inline = "=" in tok
            val = None
            if has_inline:
                val = tok.split("=", 1)[1]
            elif j < n:
                val = flag_tokens[j]; j += 1
            if base in ("-A", "-B", "-C", "-m", "--after-context",
                        "--before-context", "--context", "--max-count"):
                if not stdin_mode:
                    # Context/max-count shape the ANSWER; the indexed path
                    # can't render them, the real tool can.
                    delegate.append(f"{base} (context/max-count)")
                    continue
                try:
                    num = int(str(val))
                except (TypeError, ValueError):
                    return None, (f"grep: '{base}' expects a number, got "
                                  f"{val!r}"), delegate
                if base in ("-m", "--max-count"):
                    gf["max_count"] = num
                elif base in ("-A", "--after-context"):
                    gf["after"] = num
                elif base in ("-B", "--before-context"):
                    gf["before"] = num
                else:
                    gf["after"] = gf["before"] = num
                continue
            # -g/--glob/-t/--include… narrow the file set — the index can't,
            # the real tool can.
            delegate.append(f"{base} (path filter)")
            continue
        if base.startswith("--"):
            if base in _GREP_FORMAT_LONG:
                if base in _GREP_STDIN_LONG:
                    _GREP_STDIN_LONG[base](gf); continue
                ignored.append(tok); continue
            if base in ("--quiet", "--silent"):
                if stdin_mode:
                    gf["quiet"] = True; continue
                delegate.append(f"{base} (exit-code semantics)")
                continue
            if base in ("--ignore-case",): gf["ignore_case"] = True; continue
            if base in ("--word-regexp",): gf["word"] = True; continue
            if base in ("--invert-match",): gf["invert"] = True; continue
            if base in ("--files-with-matches",): gf["files_only"] = True; continue
            if base in ("--files-without-match",):
                gf["files_without_match"] = True; continue
            if base in ("--count",): gf["count"] = True; continue
            if base in ("--fixed-strings",): gf["force_substring"] = True; continue
            if base in ("--extended-regexp", "--regexp-extended"):
                gf["force_regex"] = True; continue
            if base in ("--line-regexp",): gf["whole_line"] = True; continue
            delegate.append(f"{base} (not index-expressible)")
            continue
        # short cluster, e.g. -inl. Value letters may carry their argument
        # attached (`-C1`, `-nA2`, `-m10`) and a bare `-3` means `-C 3`.
        body = tok[1:]
        if body.isdigit():
            # `-NUM` (GNU -C shorthand): let the real tool interpret its own
            # dialect rather than guessing.
            delegate.append(f"{tok} (-NUM context shorthand)")
            continue
        k = 0
        while k < len(body):
            ch = body[k]; k += 1
            if ch in "ABCm" and body[k:].isdigit() and body[k:]:
                num = int(body[k:]); k = len(body)
                if not stdin_mode:
                    ignored.append(f"-{ch}{num}")
                elif ch == "m": gf["max_count"] = num
                elif ch == "A": gf["after"] = num
                elif ch == "B": gf["before"] = num
                else: gf["after"] = gf["before"] = num
                continue
            if ch == "i": gf["ignore_case"] = True
            elif ch == "w": gf["word"] = True
            elif ch == "v": gf["invert"] = True
            elif ch == "l": gf["files_only"] = True
            elif ch == "L": gf["files_without_match"] = True
            elif ch == "c": gf["count"] = True
            elif ch == "F": gf["force_substring"] = True
            elif ch == "E": gf["force_regex"] = True
            elif ch == "x": gf["whole_line"] = True
            elif ch == "q" and stdin_mode: gf["quiet"] = True
            elif ch in _GREP_STDIN_SHORT:
                _GREP_STDIN_SHORT[ch](gf)
            elif ch in _GREP_FORMAT_FLAGS:
                ignored.append(f"-{ch}")
            else:
                delegate.append(f"-{ch} (not index-expressible, in {tok!r})")
    if delegate and not stdin_mode:
        return None, None, delegate
    if gf["force_substring"] and gf["force_regex"]:
        return None, "grep: -F and -E are mutually exclusive", delegate
    if gf["files_only"] and gf["files_without_match"]:
        return None, "grep: -l and -L are mutually exclusive", delegate
    note = None
    if ignored:
        seen = []
        for x in ignored:
            if x not in seen: seen.append(x)
        note = ("rmx grep: ignoring formatting/recursion flags "
                + " ".join(seen) + " (output is always path:line over the "
                "whole index)")
    return note, None, delegate


def _render_grep_rows(rows, gf, limit, source_tag="idx"):
    """Render index-backed rows respecting the gf flag bundle:
      -l files-only          → one line per unique file path
      -L files-without-match → refused, falls back to rg (needs file universe)
      -c count               → `path: N` per file
      -v invert              → refused, falls back to rg (needs a full
                               entity universe the indexed rows lack)
      default                → `path:line  [src linkage]  concept` per row
    """
    if gf["invert"] or gf["files_without_match"]:
        # Both -v and -L need a complete file universe to subtract matches
        # from. The indexed path only sees matched rows, so we can't
        # express either honestly. Punt to the rg/grep fallback.
        flag_name = "-L (files-without-match)" if gf["files_without_match"] else "-v (invert)"
        _cli.console.print(
            f"[yellow]{flag_name} is not implemented on the indexed path; "
            "drop --no-fallback to use rg's equivalent.[/]"
        )
        return
    if gf["files_only"]:
        seen: list[str] = []
        seen_set: set[str] = set()
        for r in rows:
            loc = r["path"] or r["entity"]
            if loc and loc not in seen_set:
                seen_set.add(loc)
                seen.append(loc)
                if len(seen) >= limit:
                    break
        for loc in seen:
            click.echo(loc)
        return
    if gf["count"]:
        from collections import Counter
        c: Counter = Counter()
        for r in rows:
            loc = r["path"] or r["entity"]
            if loc:
                c[loc] += 1
        for loc, n in c.most_common(limit):
            click.echo(f"{loc}: {n}")
        return
    # Default rendering — file:line  [src linkage]  concept
    for r in rows:
        loc = r["path"] or r["entity"]
        line = f":{r['line']}" if r["line"] is not None else ""
        click.echo(
            f"{loc}{line}  [{r['linkage']}]  {r['concept']}"
        )


def _is_stdin_piped() -> bool:
    """Is stdin a STREAM someone handed us, rather than nothing?

    THE QUESTION CHANGED, and that is bug-062's fix. This used to ask whether
    bytes were PENDING, which conflates "the producer wrote nothing yet/ever"
    with "there is no producer": `{ true; } | rmx grep hello` read as not-piped,
    fell through to index exploration, and returned repo hits with exit 0 where
    grep prints nothing and exits 1 — inverting `if cmd | rmx grep PAT`. It also
    TAUGHT the graph from a tree search nobody asked for.

    bug-062's own analysis said the two cases are indistinguishable at the fd
    level ("both a FIFO at EOF") and therefore needed a product decision. They
    are not, and measuring said so (`tests/test_grep_empty_pipe.py` pins it):

        bare command under the Claude Bash tool   fd 0 = CHR  (/dev/null)
        `{ true; } | cmd`                         fd 0 = FIFO

    So the shape of the fd answers it. A FIFO is a pipe whether or not anything
    was written — which is exactly how grep treats one — and a character device
    is not a pipe no matter how non-tty it looks.

    This also RETIRES the blocking `select()` + FIONREAD probe that the 0.65.1
    stdin race required. That probe existed to wait out a slow upstream before
    judging emptiness; with emptiness no longer part of the judgement there is
    nothing to wait for, so the slow-producer race cannot come back through this
    function and a pipeline stage no longer blocks here at all.

    Regular files count: `rmx grep PAT < file` is stdin input to grep too. A
    closed fd 0, or an fstat that raises, is not a stream.
    """
    import sys as _sys
    try:
        import os as _os
        import stat as _stat
        st = _os.fstat(_sys.stdin.fileno())
    except (ValueError, OSError, AttributeError, TypeError):
        # Closed fd, a replaced `sys.stdin` with no `fileno()` (CliRunner), or
        # None. Not a stream we can read.
        return False
    mode = st.st_mode
    if _stat.S_ISFIFO(mode):
        # A shell pipeline, and the only shape bug-062 is about.
        return True
    if _stat.S_ISREG(mode):
        # A redirect of an EMPTY file is still a redirect: grep reads it, finds
        # nothing and exits 1. Size is not the question here either.
        return True
    # A SOCKET is deliberately NOT a stream here, and that cost a regression to
    # learn: this harness hands a BACKGROUNDED command a unix socket on fd 0, so
    # counting `S_ISSOCK` made `rmx grep PATTERN` try to filter a socket that
    # never delivers data and never delivers EOF — a real process sat blocked
    # for five minutes at 0.11 s CPU while the same grep in the foreground took
    # 0.21 s. Nothing in a pipeline hands a socket to a filter; it is an
    # artifact of how a command was launched. A hang is the worst outcome a read
    # command has, because it is indistinguishable from slow and takes the whole
    # turn, so an ambiguous socket explores instead.
    #
    # CHR, DIR, BLK, SOCK: not a stream. A TTY needs no separate `isatty()` —
    # a terminal IS a character device, so it lands here with /dev/null. The
    # mutation check is what established that: deleting an `isatty()` pre-check
    # changed no behaviour, including with a real pty, so it was a branch no
    # test could ever hold responsible.
    return False


_STDIN_LABEL = "(standard input)"


# Modes whose stdout is near-certainly parsed by the next stage of the
# pipeline (`| wc -l`, `&& …`, `$(…)`): the rmx addendum is suppressed so it
# can never be mistaken for data.
_STDIN_MACHINE_KEYS = ("quiet", "count", "files_only", "files_without_match",
                       "only_matching")


def _grep_stdin(pattern: str, regex: bool, gf: dict, limit: int | None,
                tlog: "log_query | None" = None) -> None:
    """Pipe-mode grep: search lines from sys.stdin, ignore the index.

    Output is byte-compatible with `grep` reading stdin — plain matching
    lines, `N:` only under -n, `(standard input):` only under -H — because a
    rewrite hook drops this into arbitrary pipelines where the next stage
    parses what grep would have produced. Honors -i/-I/-w/-v/-F/-E/-x plus
    the pipe-mode knobs -n/-H/-h/-o/-q/-c/-l/-L/-m/-A/-B/-C. Exits 1 when
    nothing matched (grep's contract for `&&` / `if` callers).

    Anything rmx has to add beyond grep is appended AFTER the grep output,
    never interleaved with it (see `_grep_stdin_addendum`)."""
    import re as _re
    import sys as _sys
    from collections import deque as _deque
    if regex:
        rx_pattern = pattern
    else:
        rx_pattern = _re.escape(pattern)
    if gf["word"]:
        rx_pattern = rf"\b{rx_pattern}\b"
    if gf["whole_line"]:
        rx_pattern = rf"^(?:{rx_pattern})$"
    flags_re = _re.IGNORECASE if gf["ignore_case"] is True else 0
    try:
        rx = _re.compile(rx_pattern, flags_re)
    except _re.error as exc:
        raise click.ClickException(f"invalid regex: {exc}")

    max_count = gf["max_count"]
    cap = limit if limit is not None else None
    before, after = gf["before"], gf["after"]
    show_num = gf["line_number"]
    show_name = bool(gf["with_filename"])

    def _fmt(n: int, line: str, sep: str = ":") -> str:
        head = f"{_STDIN_LABEL}{sep}" if show_name else ""
        if show_num:
            head += f"{n}{sep}"
        return head + line

    out: list[str] = []
    total = 0
    ctx_before = _deque(maxlen=before) if before else _deque(maxlen=0)
    after_left = 0
    last_emitted = 0        # line number of the last line pushed to `out`
    truncated = False
    for n, raw in enumerate(_sys.stdin, start=1):
        line = raw.rstrip("\n")
        hit = bool(rx.search(line))
        if gf["invert"]:
            hit = not hit
        if hit and max_count is not None and total >= max_count:
            hit = False
            after_left = 0
        if hit:
            total += 1
            if cap is not None and total > cap:
                truncated = True
            elif not gf["quiet"] and not gf["count"] and not gf["files_only"]:
                if (before or after) and last_emitted and out and \
                        n - len(ctx_before) > last_emitted + 1:
                    out.append("--")
                for cn, cline in ctx_before:
                    out.append(_fmt(cn, cline, "-"))
                if gf["only_matching"]:
                    for m in rx.finditer(line):
                        out.append(_fmt(n, m.group(0)))
                else:
                    out.append(_fmt(n, line))
                last_emitted = n
            ctx_before.clear()
            after_left = after
            if gf["quiet"] or (gf["files_only"] and not gf["count"]):
                # Nothing more to learn: -q/-l answer on the first match.
                break
        else:
            if after_left and not (gf["quiet"] or gf["count"]
                                   or gf["files_only"]):
                out.append(_fmt(n, line, "-"))
                last_emitted = n
                after_left -= 1
            elif before:
                ctx_before.append((n, line))

    # --- grep-expected output first, verbatim -------------------------------
    emitted = 0
    if gf["quiet"]:
        pass
    elif gf["count"]:
        click.echo(str(total))
        emitted = 1
    elif gf["files_only"]:
        if total:
            click.echo(_STDIN_LABEL)
            emitted = 1
    elif gf["files_without_match"]:
        if not total:
            click.echo(_STDIN_LABEL)
            emitted = 1
    else:
        for line in out:
            click.echo(line)
        emitted = len(out)
    # Task 21.1 R6: `cardinality` was null on every one of the 3,521 grep-stdin rows of
    # the exploration window (2026-09-23..10-07); it is the number of lines emitted.
    if tlog is not None:
        tlog.cardinality = emitted

    # --- rmx-specific output strictly AFTER the grep output -----------------
    if truncated:
        click.echo(f"rmx grep: output capped at --limit {cap} "
                   f"({total} lines matched)", err=True)
    if not gf["quiet"] and not any(gf[k] for k in _STDIN_MACHINE_KEYS):
        _cli._grep_stdin_addendum(pattern, total)

    raise SystemExit(0 if total else 1)


def _filter_rows_by_paths(rows: list[dict], paths: tuple) -> list[dict]:
    """Keep only index rows whose `path` lies under any of the given paths."""
    if not paths:
        return rows
    resolved = [Path(p).resolve() for p in paths]
    out: list[dict] = []
    for r in rows:
        rp = r.get("path")
        if not rp:
            continue
        try:
            rp_abs = Path(rp).resolve()
        except (OSError, ValueError):
            continue
        if any(rp_abs == base or rp_abs.is_relative_to(base) for base in resolved):
            out.append(r)
    return out


@_cli.main.command(context_settings={"ignore_unknown_options": True,
                                # grep's -h is "no filename"; click claimed
                                # it as --help, so it never reached the parser.
                                "help_option_names": ["--help"]})
@click.argument("argv", nargs=-1, type=click.UNPROCESSED)
@click.option("--regex/--substring", default=False,
              help="Treat PATTERN as a regex. Default is a case-SENSITIVE "
                   "substring, as in grep; -i ignores case. On the path-less "
                   "index read a MULTI-WORD pattern also matches its "
                   "identifier spellings (snake/camel/kebab), "
                   "case-insensitively.")
@click.option("--linkage", default=None,
              help="Restrict to one linkage type (e.g. defines, mentions).")
@click.option("--kind", "-k", type=click.Choice(["doc", "code"]), default=None,
              help="Restrict to entities of this kind.")
@click.option("--limit", default=100, type=int,
              help="Cap the number of result rows (or files in -l mode). "
                   "0 = no cap. On a drop-in invocation with explicit file "
                   "paths the cap is OFF unless you pass this flag, because "
                   "grep returns every match; a truncated set is always "
                   "reported on stderr.")
@click.option("--fallback/--no-fallback", default=True,
              help="Fall through to `rg` (then `grep -rn`) when the indexed "
                   "lookup returns zero matches.")
@click.option("--learn/--no-learn", default=True,
              help="When fallback finds hits, fold them into the index as a "
                   "`query/PATTERN` concept so future searches hit the index.")
@click.option("--via-replica", is_flag=True,
              help="Read from the rotation reader slot instead of the daemon. "
                   "Lock-free; default ON when the replica file exists. "
                   "Learning still works: fallback hits are brokered to "
                   "the daemon writer as a fire-and-forget RPC.")
@click.pass_context
def grep(ctx, argv, regex, linkage, kind, limit, fallback,
         learn, via_replica):
    """Index-backed grep: find concepts whose name matches PATTERN and
    print file:line for every recorded reference. Falls back to `rg` /
    `grep -rn` under the project root when the index has no hits.

    Drop-in for grep/rg: bare grep-style flags work directly, so a rewrite hook
    can route every search through the learning grep.

        rmx grep -rn "daemon" src/           # bare flags, like grep
        rmx grep -i -l "daemon" src/         # case-insensitive, files only
        rmx grep -inl "Daemon"               # bundled short flags
        rmx grep -e "-x" -- src/             # -e gives the pattern
        rg -l TODO | rmx grep "FIXME"        # pipe mode (no index)

    Answer-changing flags (-i -w -v -l -L -c -F -E -x -e) are honored;
    formatting/recursion flags (-n -H -r -o --color …) are ignored with a note;
    an unsupported flag that would change the result set (path filters
    -g/--glob/-t, unknown letters) fails loudly rather than silently mangling
    the search. `-f FILE` / `--file=FILE` is grep's pattern file; the old
    `-f/--flags` bundle was removed 2026-10-07 (pass grep flags bare).
    """
    import sys as _sys
    # The `-f/--flags` bundle is GONE (user, 2026-10-07): it collided with
    # grep's own `-f FILE`, so `git diff | rmx grep -f '-c' "^+"` meant two
    # different things (plan-16 spec review r3 #b-r3-1). Bare grep flags have
    # worked since 0.25.7. `--flags` is refused with a pointer, never read as
    # something else.
    for tok in argv:
        if str(tok) == "--flags" or str(tok).startswith("--flags="):
            raise click.UsageError(
                "--flags was removed: pass grep flags directly "
                "(e.g. `rmx grep -c -i PAT`). `-f FILE` is grep's pattern file.")
    flag_tokens, pattern, path_strs, _w = _split_grep_argv(list(argv))
    _pattern_file = any(t.split("=", 1)[0] in ("-f", "--file") for t in flag_tokens)
    if pattern is None and not _pattern_file:
        raise click.UsageError("grep: no PATTERN given")
    # The argv SPELLINGS, not `Path` objects (ch-bsd r3 #b-4): `str(Path(
    # './f0.txt')) == 'f0.txt'`, so converting here collapsed `./f0.txt
    # f0.txt` into one `-c` row with the SUMMED count — the r2 #b-2 defect
    # surviving one call above the code that fixed it. grep echoes a path
    # exactly as given; so does every consumer below.
    paths = list(path_strs)
    gf = _parse_grep_flags(None)
    # Pipe mode is decided BEFORE flag folding: it changes which flags are
    # answer-changing (-n/-o/-m/-A… render output when we're standing in for
    # grep, but mean nothing against the index).
    # Explicit path args win over a pipe — `foo | grep pat file` searches
    # the file, never stdin (grep's contract). Short-circuiting also skips
    # the blocking pipe probe when stdin was never the target.
    piped = (not paths) and _is_stdin_piped()
    if flag_tokens:
        note, err, delegate = _grep_bare_flags(flag_tokens, gf,
                                               stdin_mode=piped)
        if err:
            raise click.UsageError(err)
        if delegate:
            # Full flag compatibility: a valid grep/rg flag the index can't
            # express bypasses the index — the real tool runs with the
            # ORIGINAL argv so every flag keeps its native semantics. It
            # teaches nothing (ch-bsd r6 #s-1), and an EXPLICIT `--learn`
            # that it cannot honour says so, as the toggle branch does
            # (ch-bsd r7 #m-4). stdout stays the tool's bytes.
            try:
                if (ctx.get_parameter_source("learn")
                        is click.core.ParameterSource.COMMANDLINE and learn):
                    click.echo("# rmx: a delegated grep teaches nothing — "
                               "--learn ignored for this call", err=True)
            except Exception as e:  # noqa: BLE001 — a note, never a failure
                click.echo(f"# rmx: --learn note unavailable ({type(e).__name__})",
                           err=True)
            _grep_delegate(list(argv), path_strs, delegate, piped=piped)
            return
        # Habitual grep flags (-rn) hit this on every call; the note says
        # nothing actionable, so it only prints under RMX_GREP_VERBOSE=1.
        if note and not piped and os.environ.get("RMX_GREP_VERBOSE"):
            click.echo(note, err=True)
    # --regex/--substring is the canonical control; -F / -E in --flags can
    # override it for convenience.
    if gf["force_substring"]:
        regex = False
    if gf["force_regex"]:
        regex = True
    if not regex and not gf["force_substring"]:
        # GNU BRE escape metas (\| \( \{ …) have no substring reading and
        # no python-re equivalent in this mode: matching them literally
        # returned the silent wrong answer for `grep 'a\|b'` piped through
        # the drop-in wrappers. UsageError exits 2, which is the wrappers'
        # fall-back-to-the-real-tool signal.
        import re as _re
        bre = _re.search(r"\\[|(){}]", pattern)
        if bre:
            raise click.UsageError(
                f"grep: BRE escape {bre.group(0)!r} is not supported "
                "(pass -E for ERE, or -F for a literal match)"
            )

    # Stdin mode: data piped in → grep the pipe, ignore the index entirely.
    # isatty() alone is not enough -- subprocess invocations (Bash tool,
    # post-commit hooks) have a non-tty stdin even when no data is being
    # piped, which used to silently swallow the request. Peek with select
    # to confirm there is actually a byte ready before switching modes.
    if piped:
        # --limit is an index-side guard; silently truncating a pipe would be
        # a wrong answer, so it only applies when the user asked for it.
        cap = limit
        try:
            ctx = click.get_current_context()
            if (ctx.get_parameter_source("limit")
                    == click.core.ParameterSource.DEFAULT):
                cap = None
        except Exception:
            cap = None
        # The filter path was INVISIBLE in query.log: it returns before the
        # store is resolved, so no `log_query` ever wrapped it. The root is
        # passed as a callable and resolved at exit, after the bytes are out,
        # so a piped grep still pays nothing for being counted.
        with log_query(None, kind="grep", body=pattern,
                       source="grep-stdin", root=_cli._root) as _tlog:
            _tlog.answered_by = "stdin"
            _tlog.learn = False   # a filter teaches nothing, by contract
            _grep_stdin(pattern, regex, gf, cap, tlog=_tlog)
        return

    # -x / --line-regexp: whole-line match. Forces regex and anchors the
    # pattern; an answer-changing flag, so it must be honored, not ignored.
    if gf["whole_line"]:
        regex = True
    # Word-boundary wrapping when regex mode is on.
    effective_pattern = pattern
    if gf["word"] and regex:
        effective_pattern = rf"\b{pattern}\b"
    if gf["whole_line"]:
        effective_pattern = rf"^{effective_pattern}$"
    from refmatrix import daemon as daemon_mod
    root = _cli._root()
    # The operator-level toggle, resolved ONCE here — above the replica /
    # daemon / direct fork, for the same reason `--limit` and the output shape
    # are (bug-058: a rule resolved per path becomes a rule implemented per
    # path). `--learn` governs one invocation; this governs the machine, and
    # neither the daemon's drain nor a hook-spawned child ever sees a flag.
    from refmatrix import learn_switch as _ls
    _learn_state = _ls.decision(root)
    if learn and not _learn_state.enabled:
        explicit = False
        try:
            explicit = (ctx.get_parameter_source("learn")
                        is click.core.ParameterSource.COMMANDLINE)
        except Exception:
            explicit = False
        if explicit:
            # A DEFAULT-on call silenced by the operator's own marker stays
            # quiet — a line per grep would make the toggle unusable. An
            # explicit `--learn` asked for something the toggle refused, and
            # that conflict is said out loud, once, on stderr (stdout is grep
            # bytes only).
            click.echo(
                f"# rmx: learning is disabled ({_learn_state.rule}) — "
                f"--learn ignored for this call", err=True)
        learn = False
    # `--limit` means two different things and conflating them is what made a
    # 500-match read return 100 rows with exit 0 (bug-058). An EXPLICIT flag is
    # a user instruction and is always honoured; the DEFAULT is an exploration
    # cap that must not apply to a drop-in read of explicit file paths, where
    # grep returns everything. 0 disables it either way.
    #
    # Resolved HERE, above the replica / daemon / direct fork, because the
    # replica branch is the DEFAULT path and an earlier fix that resolved this
    # further down reached only the branch it was written beside.
    if limit == 0 or (paths and ctx.get_parameter_source("limit")
                      is not click.core.ParameterSource.COMMANDLINE):
        limit = None
    via_replica = _cli._should_via_replica(via_replica)
    if via_replica:
        # Read-only replica path. Skip the daemon entirely so a busy
        # writer can't make us wait. `--learn` is implicitly disabled
        # because writes require the daemon's write connection.
        # `--learn` stays honored under the replica default: the read is
        # lock-free, and any fallback hits are brokered to the daemon
        # writer via `learn_from_grep` (see _grep_run_direct). Pre-0.55
        # this forced learn OFF, which silently made the "learning grep"
        # teach nothing on its default path.

        def _run(s):
            with log_query(s, kind="grep", body=pattern,
                           source="grep-replica", root=root) as _tlog:
                _tlog.learn = bool(learn)
                _grep_run_direct(
                    s, pattern, effective_pattern, regex,
                    linkage, kind, limit, fallback, learn, gf, paths, _tlog,
                )
        _cli._replica_read(_run)
        return
    # Read-only Store from the replica reader slot. A read-only attach
    # against the ACTIVE catalog is impossible while the daemon holds it:
    # DuckDB takes an exclusive cross-process lock, so even a read_only
    # open raises `IOException: Could not set lock on file`. So when the
    # daemon is up we use the replica (`_reader_store`, which returns None
    # on a lock conflict / missing replica); `_grep_run` then serves the
    # read over the daemon RPC (`grep_indexed`) and never touches `s`.
    # Only with no daemon do we open the catalog directly via `_store()`.
    # Try the replica FIRST regardless of ping: a saturated daemon fails the
    # 0.5s ping but the replica is still lock-free, so this avoids opening the
    # writer slot (which would raise "Conflicting lock"). s stays None when
    # there's no replica but a daemon is up -> `_grep_run` serves via RPC.
    s = _cli._reader_store()
    if s is None and not daemon_mod.ping(root):
        s = _cli._store()
    with log_query(s, kind="grep", body=pattern, source="grep",
                   root=root) as _tlog:
        _tlog.learn = bool(learn)
        _grep_run(
            s, root, daemon_mod, pattern, effective_pattern, regex,
            linkage, kind, limit, fallback, learn, gf, paths, _tlog,
        )


def _grep_delegate(raw_tokens: list, path_strs: list, reasons: list,
                   piped: bool = False) -> None:
    """Run the user's grep invocation VERBATIM through the real tool because
    it carries flags the index can't express. rg first (it understands most
    of the surface); on a usage error (exit 2 — e.g. grep-only flags like
    --include) retry with grep. Output passes through byte-for-byte, and
    nothing is taught (ch-bsd r6 #s-1: the output's shape is the user's).

    Exit codes follow the tool: 0 hits, 1 no hits, tool's own error text on
    genuinely invalid flags — flag compatibility means the real tool is the
    authority, not this wrapper."""
    import shutil
    import subprocess
    import sys as _sys

    tokens = [str(x) for x in raw_tokens]
    if not path_strs and not piped:
        # No explicit target and no pipe: grep/rg would read stdin and hang.
        tokens = tokens + [str(_cli._root().parent)]
        # A directory target needs recursion under plain grep; rg recurses
        # by default. Harmless duplicate if the user already passed -r.
        grep_extra = ["-r"]
    else:
        grep_extra = []
    stdin_arg = None if piped else subprocess.DEVNULL

    attempts = []
    rg = shutil.which("rg")
    if rg:
        attempts.append([rg, *tokens])
    gtool = shutil.which("grep")
    if gtool:
        attempts.append([gtool, *grep_extra, *tokens])
    if not attempts:
        raise click.ClickException("neither rg nor grep on PATH")

    reason_txt = ", ".join(reasons)
    res = None
    for i, cmd in enumerate(attempts):
        res = subprocess.run(cmd, stdin=stdin_arg,
                             capture_output=True, text=True)
        if res.returncode != 2:
            click.echo(f"# rmx grep delegated to {Path(cmd[0]).name} "
                       f"({reason_txt})", err=True)
            break
        # exit 2 = usage error for both tools; try the next dialect.
        if i == len(attempts) - 1:
            _sys.stderr.write(res.stderr)
            raise SystemExit(2)
    assert res is not None
    if res.stdout:
        _sys.stdout.write(res.stdout)
    if res.stderr and res.returncode not in (0, 1):
        _sys.stderr.write(res.stderr)

    # The delegate TEACHES NOTHING (ch-bsd r6 #s-1, user-approved 2026-10-07).
    # Its output is whatever shape the user's flags asked for, and every guard
    # tried here keyed on flag spellings rather than the shape: a default
    # `--include` grep taught rg's padded `f.yml:  7:` as line 7 of a 3-line
    # file, `-m 5` taught the concept `query/5`, and both rows are protected,
    # so prune never reclaims them. Grep is observed, not answered; plan-16
    # task 16.5 deletes this branch and the learner (16.1) owns teaching.
    raise SystemExit(res.returncode)


def _index_may_answer(paths: list) -> bool:
    """May the INDEX answer this invocation, or must the files be read?

    `grep PAT file` names its corpus, and grep's contract is to read it. The
    index holds learned `query/PAT` evidence, which is a DIFFERENT set: it is
    whatever past lookups happened to teach, duplicated once per learning run,
    rendered as `path:line  [mentions]  query/PAT`. Measured on a 500-match
    file against a store that had learned the pattern: 1000 rows, each line up
    to 3x, covering ~100 of the 500 lines (bug-058). That is the real cause of
    "line numbers that did not correspond to the file".

    So the index answers exploration (`rmx grep PATTERN`, no paths) and never a
    drop-in read. Learning still happens either way — the hits are brokered to
    the daemon after the real tool answers.
    """
    return not paths


def _floor_answered_by(paths) -> str:
    """WHICH kind of tool-floor read this is, for the telemetry row.

    `floor` means the index was ELIGIBLE and had nothing — the event the
    grep→graph learning loop exists to prevent, and the only bucket whose rate
    learning can move. `dropin` means paths were named, so `_index_may_answer`
    was false and the real tool answered BY CONTRACT; counting that as a miss
    would make the loop look dead precisely where it is behaving correctly.

    Decided here, once, because `_grep_rg_fallback` is shared by the replica and
    daemon read paths and four defects in this file came from resolving a rule
    per path instead (bug-058/059/060, and `_resolve_output_shape` next door is
    the fix for exactly that shape)."""
    return "dropin" if paths else "floor"


def _resolve_output_shape(gf: dict, paths: list) -> dict:
    """THE output shape of a drop-in read, decided ONCE for every render path.

    Four defects came from deciding it per path instead: bug-058 (truncation and
    the `-c` prefix), bug-059 (the same `-c` prefix surviving in a second copy of
    the fallback), bug-060 (`-o` honoured only in `_grep_stdin`). Each was
    correct on the one path its author exercised.

    grep's contract, mirrored here and pinned to real-grep controls in
    tests/test_grep_output_shape.py:
      * the filename prefix appears for 2+ targets or a directory walk, never
        for one named file; `-H` / `-h` override either way.
      * `-n` adds line numbers; without it there are none.
      * `-c` prints a bare count for one target, `file:count` for several.
    """
    multi = (len(paths) != 1) or any(Path(p).is_dir() for p in paths)
    with_filename = gf["with_filename"]
    if with_filename is None:
        with_filename = multi
    return {
        "with_filename": bool(with_filename),
        "line_number": bool(gf["line_number"]),
        "only_matching": bool(gf["only_matching"]),
        "count": bool(gf["count"]),
    }


def argv_order_index(paths: list) -> "tuple[list, dict]":
    """`([(argv_index, spelling, is_file)], {})` — the argument list, as given.

    grep's contract for named paths is ARGUMENT order: it processes argv
    left to right, and for a directory argument under `-r` it walks that
    directory in its OWN order, grouped. `rg`'s fan-out is completion order,
    nondeterministic, so the divergence reproduces only sometimes — ch-bsd r1
    #b-2 measured it at 0/40 argv-order holds with 4+ files.

    NO `Path.resolve()` (ch-bsd r2 #b-2). Resolving looked like the obvious
    identity and was wrong three ways at once: a symlink and its target
    collapsed into ONE `-c` row carrying the SUMMED count, a directory
    argument seeded a fabricated `.:0`, and a nonexistent argument seeded
    `nosuch.txt:0` where grep errors to stderr and exits 2. grep echoes a path
    exactly as given, so the SPELLING is the identity and `os.path.normpath`
    is as much normalisation as is safe.
    """
    out: list = []
    for i, p_ in enumerate(paths or []):
        sp = str(p_)
        try:
            is_file = Path(sp).is_file()
        except (OSError, ValueError):
            is_file = False
        out.append((i, sp, is_file))
    # Second element kept for callers that still unpack a pair; the spelling
    # IS the display form now, so no separate map is needed.
    return out, {}


def argv_rank(emitted_path: str, argv: list) -> int:
    """Which ARGUMENT produced this output path.

    An exact spelling match (a named file) wins; otherwise the LONGEST
    directory argument that is a prefix, so `rmx grep -rn PAT a_dir b.txt`
    ranks a_dir's walked files before b.txt. Unmatched sorts last.
    """
    import os as _os

    if not argv:
        return 0
    # The RAW spelling first (ch-bsd r3 #b-4): `f0.txt ./f0.txt` are two
    # arguments, and `normpath` folds both to `f0.txt`, so every row ranked
    # with the first and the second argument's rows came out ahead of their
    # turn.
    for i, sp, _is_file in argv:
        if emitted_path == sp:
            return i
    em = _os.path.normpath(emitted_path)
    best = len(argv)
    best_len = -1
    for i, sp, _is_file in argv:
        spn = _os.path.normpath(sp)
        if em == spn:
            return i
        if spn not in (".", "") and em.startswith(spn + _os.sep):
            if len(spn) > best_len:
                best, best_len = i, len(spn)
        elif spn in (".", "") and best_len < 0:
            best, best_len = i, 0
    return best


def order_triples_by_argv(triples: list, argv: list) -> list:
    """`(file, line, text)` triples grouped by ARGUMENT order.

    STABLE, and keyed on the argument index ALONE (ch-bsd r2 #b-1). The first
    cut sorted on `(rank, line)`, and the carve-out was `if not order` — but
    `rmx grep -rn PAT .` NAMES the directory, so the order was non-empty with
    one entry, every walked file tied at that rank, and the tiebreak became the
    LINE NUMBER. That interleaved a walk's files:

        grep -rn        rmx 0.76.0        the first remedy
        f0:1 f0:3       f2:1 f2:3         f2:1 f0:1 f1:1
        f1:1 f1:3       f0:1 f0:3         f2:3 f0:3 f1:3
          grouped         grouped           INTERLEAVED

    Grouping is something no grep has ever broken, and it is the form every
    rewritten bare grep takes — strictly worse than the build it replaced.
    A stable sort on the rank alone keeps the tool's own order WITHIN an
    argument (so a walk is untouched) while still honouring argument order
    ACROSS arguments. Lines within a file arrive in order from the tool, so
    they need no key of their own.
    """
    if not argv:
        return list(triples)
    return sorted(triples, key=lambda tr: argv_rank(tr[0], argv))


def argv_count_rows(argv: list) -> list:
    """The `-c` rows grep prints, zeros included, in argv order.

    A named FILE is one row. A DIRECTORY is one row per file its walk reaches
    (ch-bsd r3 #b-4): `grep -rc zzz sub` prints `sub/s1.txt:0` and
    `sub/s2.txt:0`, and before this the dir produced nothing, so the
    nothing-matched branch fell back to a bare `0` in a filename-shaped
    answer. Within a directory the order is the sorted walk — grep's own walk
    order is the filesystem's, which no tool reproduces (accepted at r2).

    A missing argument gets no row (ch-bsd r2 #b-2): grep errors on it and
    exits 2, and fabricating `nosuch.txt:0` claims it read a file it could
    not open.
    """
    out: list = []
    for _i, sp, is_file in argv:
        if is_file:
            out.append(sp)
        elif Path(sp).is_dir():
            out.extend(_walk_files(sp))
    return out


def _walk_files(sp: str) -> list:
    """The files a recursive grep of directory `sp` reads, spelled the way the
    tool spells them (`sp/rel`). `rg --files` when rg is the floor, so the
    universe matches the walk that produced the counts (same ignore rules);
    `os.walk` otherwise, matching `grep -r`, which ignores nothing."""
    import os as _os
    import shutil
    import subprocess

    rg = shutil.which("rg")
    if rg:
        res = subprocess.run([rg, "--files", "--sort", "path", sp],
                             capture_output=True, text=True)
        if res.returncode not in (0, 1):
            raise click.ClickException(
                f"rg --files {sp} failed: {res.stderr.strip()}")
        return res.stdout.splitlines()
    found = []
    for dirpath, dirnames, filenames in _os.walk(sp):
        dirnames.sort()
        found.extend(_os.path.join(dirpath, f) for f in sorted(filenames))
    return found


def _grep_rg_fallback(*, pattern, regex, gf, limit, paths, _tlog, project_root,
                      learn_broker=None):
    """Run `rg` then `grep -rn` as a fallback when the index returns
    zero rows. Extracted from `_grep_run` so the replica-read path can
    reuse it without re-implementing the rg/grep arg construction.

    `learn_broker(hits)` — hits as [{file, line}] — is called best-effort
    with the parsed fallback matches so the replica read path can still
    teach the graph through the daemon writer (reads stay lock-free, the
    learn is a fire-and-forget RPC)."""
    import shutil
    import subprocess

    targets = [str(p) for p in paths] if paths else [str(project_root)]
    shape = _resolve_output_shape(gf, list(paths))
    # Labelled BEFORE the exec, so an exit raised mid-read (grep's no-match
    # SystemExit, a closed consumer) still records what was answering.
    _tlog.answered_by = _floor_answered_by(paths)
    tool = shutil.which("rg")
    if tool:
        # grep's case rule: case-SENSITIVE unless `-i`. No flag used to map to
        # rg's smart-case `-S`, so `rmx grep error e.txt` matched `ERROR here`
        # and exited 0 where grep exits 1 — on the path every rewritten bare
        # grep with a named file takes (ch-bsd r3 #b-2). The index read is
        # case-sensitive since bug-073; the floor beneath it now agrees.
        case_flag = "-i" if gf["ignore_case"] is True else "-s"
        # ALWAYS -nH. The tool's output is the CANONICAL `file:line:text` this
        # function parses — for the learn broker AND for reshaping below. The
        # caller's shape is applied at render time; asking the TOOL for a
        # different layout is what produced the prefix nobody could switch off
        # (`-c` handed through gave `file:1`, bug-059).
        cmd = ["rg", "-nH", case_flag, "--no-heading"]
        if gf["word"]:
            cmd.append("-w")
        if gf["invert"]:
            cmd.append("-v")
        if shape["only_matching"] and not shape["count"]:
            # The TOOL decides what a match is; with -nH it still emits
            # `file:line:match`, so learning keeps full fidelity (bug-060).
            cmd.append("-o")
        if gf["files_only"]:
            cmd.append("-l")
        if gf["files_without_match"]:
            cmd.append("--files-without-match")
        if not regex:
            # bug-063: `-F` was parsed, resolved into `regex=False` above, and
            # then DROPPED here — rg is regex-by-default, so a literal with a
            # metacharacter matched lines grep rejects entirely
            # (`-F 'alpha|beta'` returned 2 rows and exit 0 against grep's 0
            # rows and exit 1, which inverts `if cmd | grep -F ...`). The grep
            # branch below always said `E if regex else F`; only this branch
            # had a default instead of a decision.
            cmd.append("-F")
        cmd += ["--regexp", pattern] + targets
    else:
        tool = shutil.which("grep")
        if not tool:
            raise click.ClickException(
                "no indexed match and neither rg nor grep on PATH"
            )
        # `rHn` unconditionally, same canonical-form reason. NOTE `r` is itself
        # a prefix-forcer on BSD grep: `grep -rciF PAT file` prints `file:1` even
        # with the H removed, so bug-059 was never fixable by dropping `-H`.
        g_letters = "rHn"
        if gf["ignore_case"] is True:        # grep's own rule; see rg above
            g_letters += "i"
        if gf["word"]:
            g_letters += "w"
        if gf["invert"]:
            g_letters += "v"
        if shape["only_matching"] and not shape["count"]:
            g_letters += "o"
        if gf["files_only"]:
            g_letters += "l"
        if gf["files_without_match"]:
            g_letters += "L"
        g_letters += "E" if regex else "F"
        cmd = [tool, f"-{g_letters}", pattern] + targets
    res = subprocess.run(cmd, capture_output=True, text=True)
    # The TOOL's errors are the caller's errors (ch-bsd r3 #m-4). Both rg and
    # grep exit 2 on an error (a missing or unreadable path) — even when other
    # operands matched — and this function read neither `res.stderr` nor the
    # code, so a missing file printed "no matches" and exited 1: absent and
    # zero could not be told apart. The message goes to stderr verbatim; the
    # exit status is 2 on every branch below.
    tool_error = res.returncode == 2
    if tool_error and res.stderr.strip():
        click.echo(res.stderr.rstrip("\n"), err=True)

    def _banner() -> None:
        """Provenance: ONE stderr line, from ONE place.

        `tests/test_grep_output_shape.py::test_the_fallback_renderer_exists_exactly_once`
        counts this literal, and it caught the `-l`/`-L` fix pasting a second
        copy. That guard exists because `_grep_run` once carried an inlined
        duplicate of this whole function and bug-058 was then fixed in one copy
        and missed in the other.
        """
        click.echo(f"# rmx grep fallback via "
                   f"{'rg' if tool.endswith('/rg') else 'grep'}", err=True)

    # ARGUMENT ORDER, once, for every output shape (ch-bsd r1 #b-2).
    #
    # bug-063/064 diagnosed the general cause — "the tool emits
    # fan-out/completion order" — and then fixed `-l`/`-L` only. On the
    # deployed build `rmx grep -n alpha b.txt a.txt` still returned a.txt's
    # rows where grep returns b.txt's, and `-c` was wrong in two ways at once.
    # A directory walk keeps the tool's own order: re-sorting a walk would
    # invent an order grep does not promise either.
    # The argument list, as given — no resolve() (r2 #b-2).
    argv_list, _ = argv_order_index(paths)

    if gf["files_only"] or gf["files_without_match"]:
        # bug-064. `-l`/`-L` are handled HERE, before the empty-output branch
        # below, because that branch gets BOTH of their answers wrong:
        #
        #   * ORDER. The tool's output is fan-out/completion order, so
        #     `-l alpha a.txt b.txt` came back `b.txt, a.txt` and
        #     `grep -l X *.py | head -1` picked an arbitrary file.
        #   * EXIT STATUS. grep's status reflects whether a line was SELECTED,
        #     not whether filenames were printed. `-L zzz a.txt b.txt` prints
        #     both files and exits 1 (nothing matched); `-L alpha a.txt` prints
        #     NOTHING and exits 0 (a line matched). Falling through to the
        #     empty-output branch inverted the second case too, which is the
        #     half the row did not name.
        listed = [l for l in res.stdout.splitlines() if l.strip()]
        if argv_list:
            # Stable, rank ONLY — same rule as the line branch (r2 #b-1).
            listed.sort(key=lambda line: argv_rank(line, argv_list))

        if gf["files_without_match"]:
            # The `-L` list cannot say whether anything matched — it is the
            # complement. Ask the tool the other question; one extra exec, and
            # only on this flag.
            probe = list(cmd)
            if "--files-without-match" in probe:
                probe[probe.index("--files-without-match")] = "-l"
            else:
                probe = [c.replace("L", "l") if c.startswith("-") and "L" in c
                         else c for c in probe]
            pr = subprocess.run(probe, capture_output=True, text=True)
            matched_any = bool(pr.stdout.strip())
        else:
            matched_any = bool(listed)

        _tlog.cardinality = len(listed)
        if listed:
            _banner()
            for line in listed:
                click.echo(line)
        if not matched_any:
            if not listed and not tool_error:
                click.echo("rmx grep: no matches", err=True)
            raise SystemExit(2 if tool_error else 1)
        return

    if not res.stdout.strip():
        _tlog.cardinality = 0
        if shape["count"]:
            # `grep -c` prints a row per NAMED FILE even when nothing matched,
            # and exits 1. ch-bsd r2 #b-3: the zero-seeding lived in the
            # some-matched branch below, so `-c zzz f0 f1` printed NOTHING
            # where grep prints `f0.txt:0` and `f1.txt:0`, and `-hc` printed a
            # single `0` where grep prints one per file. Third sibling-branch
            # miss in one remedy, in the function whose own comment below
            # already warns that this branch gets the answers wrong.
            named = argv_count_rows(argv_list)
            if named and shape["with_filename"]:
                for sp in named:
                    click.echo(f"{sp}:0")
            elif named:
                for _sp in named:
                    click.echo("0")
            elif not argv_list:
                # No paths at all — the project-root exploration read: one
                # number, so `n=$(rmx grep -c …)` is still a number.
                click.echo("0")
            # Paths were named and none of them yields a row (a missing file,
            # an empty dir): print NOTHING. A bare `0` there was r3 #b-4 —
            # `-rc zzz sub` and `-c zzz sub nosuch.txt` answered `0`, a
            # number grep never prints for a filename-shaped read.
        # grep semantics: silent stdout, exit 1 — or 2 if the tool errored,
        # whose own message is already on stderr. The note goes to stderr so
        # a tty user still learns why nothing printed.
        if not tool_error:
            click.echo("rmx grep: no matches", err=True)
        raise SystemExit(2 if tool_error else 1)
    # Provenance is one stderr line, not a per-line stdout tag: tagging every
    # hit broke file:line copy-paste and any consumer parsing grep format.
    _banner()
    prefix = ""
    shown = 0
    produced = res.stdout.splitlines()

    # `grep PAT file` is a DROP-IN invocation and grep returns every match. The
    # default cap exists for index-style exploration, never for a file read:
    # a peer session piped a 391-line SQL file to `tail -5` and got lines
    # 101-105, because output stopped at the cap with exit 0 and nothing on
    # stderr. A short read that looks successful is the worst failure shape
    # this project has (bug-058).
    effective_limit = limit          # already resolved by the caller; None = uncapped

    def _emit(rows: list) -> int:
        n = 0
        for raw in rows:
            if effective_limit is not None and n >= effective_limit:
                break
            click.echo(prefix + raw)
            n += 1
        if effective_limit is not None and len(rows) > n:
            # Never silent: say what was withheld and how to get it.
            click.echo(
                f"# rmx grep: TRUNCATED — showing {n} of {len(rows)} matches "
                f"({len(rows) - n} withheld); pass --limit 0 for all",
                err=True)
        return n

    # Canonical `file:line:text` -> triples. ONE parse feeds both the render and
    # the learn broker, so a reshaped view can never cost the graph a hit.
    triples: list[tuple] = []
    for raw in produced:
        parts = raw.split(":", 2)
        if len(parts) >= 3:
            try:
                triples.append((parts[0], int(parts[1]), parts[2]))
            except ValueError:
                pass
    # The LEARNED copy is absolute (ch-bsd r3 #s-6): the tool printed the argv
    # spelling, often cwd-relative, and the learned row was later verified
    # against whatever cwd the reader had. This is the one place that knows the
    # cwd the tool ran in. `normpath`, not `resolve` — the spelling is the
    # identity, and a symlink is not its target. The DISPLAY keeps grep's
    # spelling; only what the graph stores changes.
    # The cwd through the shared reader (bug-212 r1 a6, 2026-11-13): census item -- unreachable
    # from the CLI in a vanished cwd (`_root()` reads it first), but no cwd read stays raw.
    import os as _os
    _here = str(_cli._cwd())
    fb_hits = [{"file": _os.path.normpath(_os.path.join(_here, f)), "line": n}
               for f, n, _ in triples]

    def _shaped(f: str, n: int, text: str) -> str:
        out = f"{f}:" if shape["with_filename"] else ""
        if shape["line_number"]:
            out += f"{n}:"
        return out + text

    # The same argument-order rule the `-l` branch above applies (#b-2).
    triples = order_triples_by_argv(triples, argv_list)

    if shape["count"]:
        counts: dict = {}
        # A row for EVERY named FILE, zeros included, in argv order. Keyed on
        # the argv SPELLING, never a resolved path: resolving collapsed a
        # symlink and its target into one row carrying the SUMMED count, and
        # fabricated `.:0` for a directory and `nosuch.txt:0` for a missing
        # file (r2 #b-2).
        for sp in argv_count_rows(argv_list):
            counts.setdefault(sp, 0)
        for f, _n, _t in triples:
            counts[f] = counts.get(f, 0) + 1
        rendered = [f"{f}:{c}" if shape["with_filename"] else str(c)
                    for f, c in counts.items()]
    else:
        rendered = [_shaped(f, n, t) for f, n, t in triples]

    _emit(rendered)
    _tlog.cardinality = len(fb_hits)
    if learn_broker is not None and fb_hits:
        try:
            learn_broker(fb_hits)
        except Exception as e:  # noqa: BLE001 — named, never mute
            # Was a bare `pass` on a memory path (CLAUDE.md#no-silent-
            # failures; found beside ch-bsd r3 #m-4). Stderr, never stdout.
            click.echo(f"# rmx: learn failed ({type(e).__name__}) — the graph "
                       f"did not record {len(fb_hits)} hit(s) for {pattern!r}",
                       err=True)
    if tool_error:
        raise SystemExit(2)


def _grep_index_notes(stats: dict, limit) -> None:
    """Say on STDERR what the index answer left out. stdout stays grep bytes.

    `capped` (ch-bsd r3 #b-1): the verified answer had more rows than
    `--limit`. Before this an index read said nothing when the cap bit, so 13
    of 96 read exactly like 13 of 13 — bug-058's shape. `unreadable` (#s-6):
    rows whose file could not be read were dropped by verification; the count
    was computed and no caller printed it.
    """
    if stats.get("capped"):
        click.echo(f"rmx grep: index answer capped at --limit {limit} "
                   "(pass --limit 0 for every row)", err=True)
    n = int(stats.get("unreadable", 0) or 0)
    if n:
        click.echo(f"rmx grep: {n} index row(s) dropped — their file could "
                   "not be read", err=True)


def _grep_run_direct(s, pattern, effective_pattern, regex,
                     linkage, kind, limit, fallback, learn, gf, paths, _tlog):
    """Read-only path: no daemon, no _store_lock. Mirrors the SQL the
    daemon's `_op_grep_indexed` runs but against the replica reader
    slot. Learning still works: the READ never touches the writer, but a
    fallback hit is brokered to the daemon's `learn_from_grep` op as a
    fire-and-forget write — the replica default no longer means the graph
    learns nothing (which made the always-on learning grep a no-op)."""
    rows: list[dict] = []
    stats: dict = {}
    # Drop-in read: the named files are the corpus, not the learned index.
    # SIBLING of the same rule in `_grep_run` — this is the REPLICA path and
    # therefore the DEFAULT one, which is why an earlier version of this fix
    # that touched only `_grep_run` changed nothing in practice.
    skip_index = not _index_may_answer(paths)
    if not skip_index:
        # `Store.grep_evidence` — the SAME read the daemon op and the direct
        # branch use. This is the DEFAULT path, which is why an earlier fix
        # that touched only `_grep_run` changed nothing in practice.
        rows = s.grep_evidence(effective_pattern, regex=regex, linkage=linkage,
                               kind=kind, limit=limit,
                               # `ILIKE` cannot honour case (bug-073); the row
                               # verification does, and `-i` must keep the
                               # case-insensitive rows it would otherwise drop.
                               ignore_case=gf.get("ignore_case") is True,
                               verify_stats=stats,
                               word=bool(gf.get("word")))

    if paths:
        rows = _filter_rows_by_paths(rows, paths)

    if rows:
        _tlog.cardinality = len(rows)
        _tlog.answered_by = "index"
        _render_grep_rows(rows, gf, limit, source_tag="idx-replica")
        _grep_index_notes(stats, limit)
        return

    if not fallback:
        _tlog.cardinality = 0
        _tlog.answered_by = "none"
        click.echo("rmx grep: no indexed matches", err=True)
        raise SystemExit(1)

    # Replica path: reads stay on the replica, the learn write is
    # brokered to the daemon (best-effort, short timeout, swallowed).
    broker: Callable[[list], None] | None = None
    if learn:
        from refmatrix import daemon as _dmod
        _r = _cli._root()

        def _send_learn(hits):
            _cli._broker_learn_from_grep(_r, pattern, hits)

        broker = _send_learn

    _grep_rg_fallback(
        pattern=pattern, regex=regex, gf=gf, limit=limit,
        paths=paths, _tlog=_tlog, project_root=_cli._cwd(),
        learn_broker=broker,
    )


def _grep_run(s, root, daemon_mod, pattern, effective_pattern, regex,
              linkage, kind, limit, fallback, learn, gf, paths, _tlog):
    rows: list[dict] = []
    stats: dict = {}
    if not _index_may_answer(paths):
        rows = []                     # drop-in read: the FILE is the corpus
    elif daemon_mod.ping(root):
        resp = daemon_mod.call(root, "grep_indexed", {
            "pattern": effective_pattern, "regex": regex,
            "linkage": linkage, "kind": kind, "limit": limit,
            # The third caller of `grep_evidence`, and the one bug-073's fix
            # missed: without this the daemon path matched case-sensitively
            # under `-i` and fell to the floor (ch-bsd r3 #b-2).
            "ignore_case": gf.get("ignore_case") is True,
            "word": bool(gf.get("word")),          # -w, ch-bsd r3 #s-7
        }, timeout=60.0)
        if not resp.get("ok"):
            raise click.ClickException(resp.get("error", "daemon error"))
        result = resp["result"]
        _cli._say_busy(result)
        rows = result["rows"]
        stats = {"capped": bool(result.get("capped")),
                 "unreadable": int(result.get("unreadable", 0))}
    else:
        # Direct path: only used when daemon is down. Same read as the daemon
        # op and the replica path — `Store.grep_evidence` is the ONE
        # implementation. This branch used to carry its own copy of the SQL
        # (with `~` where the daemon used `regexp_matches`), which is how
        # bug-067 would have needed fixing in three places.
        rows = s.grep_evidence(effective_pattern, regex=regex, linkage=linkage,
                               kind=kind, limit=limit,
                               # `ILIKE` cannot honour case (bug-073); the row
                               # verification does, and `-i` must keep the
                               # case-insensitive rows it would otherwise drop.
                               ignore_case=gf.get("ignore_case") is True,
                               verify_stats=stats,
                               word=bool(gf.get("word")))

    # PATHS filter: drop rows whose entity path is outside the given targets.
    if paths:
        rows = _filter_rows_by_paths(rows, paths)

    if rows:
        _tlog.cardinality = len(rows)
        _tlog.answered_by = "index"
        _render_grep_rows(rows, gf, limit, source_tag="idx")
        _grep_index_notes(stats, limit)
        return

    if not fallback:
        _tlog.cardinality = 0
        # Eligible, empty, and no floor permitted: NOTHING answered. Distinct
        # from `floor` — counting it there would credit the tool with a read it
        # never did.
        _tlog.answered_by = "none"
        click.echo("rmx grep: no indexed matches", err=True)
        raise SystemExit(1)

    # ONE fallback implementation. This block used to be an inlined copy of
    # `_grep_rg_fallback` — whose docstring already said it was "extracted from
    # `_grep_run`", because the extraction happened and the original was never
    # deleted. bug-058 then patched BOTH copies rather than removing one (its own
    # comment called them "SIBLING" blocks "fixed together"), so `-c` was fixed
    # twice and `-o` was missed twice. Duplicating a renderer means every future
    # flag rule has to be written twice, and will not be.
    def _report_learned(hits: list) -> None:
        # The one real difference on this path: it WANTS the learn result so it
        # can report what was learned. Bounded (bug-049).
        r = _cli._broker_learn_from_grep(root, pattern, hits, want_result=True)
        if r:
            click.echo(
                f"# rmx learned: concept '{r['concept']}' "
                f"({r['added']} file(s)) — future searches hit the index",
                err=True)

    _grep_rg_fallback(
        pattern=pattern, regex=regex, gf=gf, limit=limit, paths=paths,
        _tlog=_tlog, project_root=root.parent,
        learn_broker=_report_learned if learn else None,
    )
