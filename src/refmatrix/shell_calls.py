"""A Bash command line as its simple commands, each with the directory it runs in.

Two readers need the same answer to "which command runs, and where": bug-318's git milestone
capture (`cli._git_milestone_calls`: which ref-moving git verb ran, in which repo) and the
instruction dispatcher (task-I1.b3 #d3: `where` and `when` are judged on the EFFECTIVE target
of a call, not the envelope's `cwd`). ch-bsd counted 360 of 551 live git events running
`cd <clone> && git ...` under the dev tree's `cwd` (bsd-impressions
#imp-capture-cwd-is-not-the-repo), so the envelope's `cwd` is the wrong place for both.

The tokenizer (`segments`, `strip_prefix`, `resolve_dir`) moved here from `cli.py` unchanged
(task-I1.b3, 2026-11-26; lead ruling on RED's trap 21): one walk, `calls`, yields every simple
command with the directory its `cd` / `pushd` moves left it in and, for a git call, the repo
each `-C` moved it to. The milestone filter (only ref-moving verbs) stays on the milestone
side, in `cli`; the dispatcher reads every call. Pure: no I/O, no subprocess.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field, replace

GIT_OPT_WITH_ARG = ("-C", "-c", "--git-dir", "--work-tree", "--namespace")
SEGMENT_SPLIT_RE = re.compile(r"&&|\|\||[;|&\n`]")
OPEN, CLOSE = ["\0("], ["\0)"]       # subshell markers between the simple commands
WRAPPERS = ("time", "command", "nohup", "exec", "{", "!", "builtin",
            "do", "then", "else", "elif", "if", "while", "until")   # loop / if bodies
_ASSIGN_RE = re.compile(r"^([A-Za-z_]\w*)=(.*)$", re.S)


MASK = "\x07"                        # not whitespace: `\s` must not match it (U+001F is)
SHELLS = ("sh", "bash", "zsh")
PIPE = ["\0|"]                       # a `|` between two simple commands (dispatch mode only)
# dispatch mode only (bug-380 P10, L341 (3)): the operators that make the next command
# conditional (`&&`, `||`; a backtick, read as one) or background the list before (`&`). A `;`
# or a newline leaves no marker: two segments with nothing between them are two lists.
AND, OR, BG = ["\0&&"], ["\0||"], ["\0&"]
# dispatch mode: the `( … )` of a CHILD shell (an `sh|bash|zsh -c` argument, a heredoc fed to a
# shell), closed by CLOSE. A child does not see the parent's unexported variables, so nothing
# the parent resolved is used inside it, and a `source` there rebinds nothing in the parent.
SUB = ["\0(sh"]
_MARKERS = (OPEN, SUB, CLOSE, PIPE, AND, OR, BG)
# dispatch mode (bug-660, window 1): a one-pair segment `[(FN, NAME)]` left where a function
# head was dropped: the `{ … }` group after it is NAME's body. `calls` reads it and emits no
# call for it; every other reader of the segments sees a word that is no name.
FN = "\0fn"
_VAR_RE = re.compile(r"\$\{([A-Za-z_]\w*)\}|\$([A-Za-z_]\w*)")
_BIND_RE = re.compile(r"^([A-Za-z_]\w*)\+?=")
_NAME_RE = re.compile(r"[A-Za-z_]\w*")
# bug-384 (a): P5's forms (L288), now cases of the one ordered resolver: a variable whose LAST
# unconditional assignment was `$(mktemp …)` / `$(cat …)` holds a directory the call made or
# was handed, with no store. `FRESH` is that value; a path inside it (no `..`) is FRESH too.
_FRESH_VALUE_RE = re.compile(r"^\$\(\s*(?:mktemp|cat)\b.*\)$", re.S)
FRESH = "?fresh"
_REBINDS = ("source", ".", "eval")      # can bind any variable
_DECLARES = ("export", "local", "declare", "typeset", "readonly", "let")
# `env`'s options that take the next word as their operand (BSD and GNU env). Accepted
# under-match: `-S STRING` / `--split-string STRING` runs the command held in STRING, which is
# not parsed; `-C DIR` / `--chdir DIR` moves the command into DIR, which `here` does not follow.
_ENV_OPERAND_OPTS = ("-u", "--unset", "-C", "--chdir", "-P", "-S", "--split-string")


def _bindings(raw: "list[str]", w: "list[str]") -> "list[str]":
    """The names one simple command binds (bug-384): its leading `NAME=value` words (`w` is
    `raw` after `strip_prefix`), a `NAME+=` in command position, and the `NAME=` arguments of a
    declaration builtin (`export`, `local`, `declare` …). `NAME=` text in another command's
    arguments (`echo "T=$T"`) binds nothing."""
    out = [m.group(1) for m in map(_BIND_RE.match, raw[:len(raw) - len(w)]) if m]
    if w:
        m = _BIND_RE.match(w[0])
        if m:
            out.append(m.group(1))
        elif w[0] in _DECLARES:
            out += [m.group(1) for m in map(_BIND_RE.match, w[1:]) if m]
    return out
# Inside a quoted word's VIEW these become MASK: the word stays ONE token to a pattern, its
# content still readable as an argument (`-k "not slow"`), but it can never read as an
# operator, a redirect or a second word (L288 P1, L290 S1).
_QUOTE_HIDES = frozenset(" \t\n;&|()<>`")
# Inside an unquoted `$( … )` word's VIEW only the operators become MASK (L324 (2), bsd-i1c
# r4-B1): the substitution's calls are parsed on their own, so its `|`, `;` or `>` is never the
# outer call's pipe, separator or redirect. Before, `pytest -q $(ls t | grep a) 2>&1 | tee x`
# read the substitution's `|` as the end of the run's first stage. Spaces and parens stay, so
# the words inside still read as written (`REFMATRIX_ROOT=$( pwd )/x`).
_SUBST_HIDES = frozenset("\n;&|<>`")
_SHELL_C_RE = re.compile(r"^-[A-Za-z]*c[A-Za-z]*$")
_HEREDOC_RE = re.compile(r"<<-?\s*(['\"]?)([A-Za-z_][\w]*)\1")
_FUNC_NAME_RE = re.compile(r"^[A-Za-z_][\w:.-]*$")
_EMPTY_PARENS_RE = re.compile(r"\(\s*\)")


def _mask(text: str, hides: "frozenset[str]" = _QUOTE_HIDES) -> str:
    return "".join(MASK if ch in hides else ch for ch in text)


def _runs_its_argument(words: "list[str]") -> bool:
    """Does the next word of this simple command run as a command line: the argument of
    `sh|bash|zsh -c` (any flag cluster holding `c`, e.g. `-lc`), or of `eval` (L289 (3))?"""
    head = strip_prefix(list(words))
    if not head:
        return False
    name = head[0].rsplit("/", 1)[-1]
    if name == "eval":
        return True
    return name in SHELLS and len(head) >= 2 and bool(_SHELL_C_RE.match(head[-1]))


def segments(cmd: str) -> "list[list[str]]":
    """The simple commands of a shell line as word lists, with `(`/`)` as marker segments:
    split on unquoted `&&`, `||`, `;`, `|`, `&`, newlines and backticks; quotes group a word and
    hide operators; heredoc bodies are skipped; a `$(...)` inside double quotes is parsed as its
    own commands. Not a full shell: enough to tell a command from text."""
    return [s if s in (OPEN, CLOSE, PIPE) else [w for w, _v in s]
            for s in _segments(cmd, dispatch=False)]


def _segments(cmd: str, *, dispatch: bool) -> list:
    """`segments`' walk. Each segment is a list of (word, view) pairs, or a marker. The VIEW of
    a word is the word as written with its quoted parts masked (`_mask`), quotes kept, and, in
    dispatch mode, the operators of an unquoted `$( … )` masked (`_SUBST_HIDES`).

    `dispatch` (task-I1.c fold, L288 P1, L289 (3), L290 (2)) is the instruction dispatcher's
    reading, the one place it is built: the quoted argument of `sh|bash|zsh -c` or `eval`, and
    a heredoc body fed to `sh|bash|zsh`, are parsed as commands inside `( … )`; a single `|`
    leaves a `PIPE` marker so a call's pipeline can be read with it (`| tee <file>`); and the
    `&` of a redirect (`2>&1`, `&>`) does not split a command. Off, the walk is the one bug-318's
    milestone capture has always read. Accepted carve-out (L289 (5)): a heredoc fed to
    `python3 -` stays a body, even when the script shells out."""
    segs: list = []
    words: list = []
    cur: "list[str]" = []
    curv: "list[str]" = []
    have = False
    heredocs: "list[tuple[str, bool]]" = []
    i, n = 0, len(cmd)

    def end_word():
        nonlocal cur, curv, have
        if have:
            words.append(("".join(cur), "".join(curv)))
        cur, curv, have = [], [], False

    def end_seg():
        nonlocal words
        end_word()
        if words:
            segs.append(words)
        words = []

    def defines_function() -> bool:
        # the words so far are a function's head: `NAME` or `function NAME` (bsd-i1c c2-B1)
        names = [w for w, _v in words] + (["".join(cur)] if have else [])
        if names[:1] == ["function"]:
            names = names[1:]
        return len(names) == 1 and bool(_FUNC_NAME_RE.match(names[0]))

    while i < n:
        c = cmd[i]
        if c == "\\" and i + 1 < n:
            cur.append(cmd[i + 1]); curv.append(cmd[i:i + 2]); have = True; i += 2; continue
        if c in "'\"":
            j = i + 1
            while j < n and cmd[j] != c:
                j += 2 if (c == '"' and cmd[j] == "\\") else 1
            body = cmd[i + 1:j]
            if dispatch and not have and _runs_its_argument([w for w, _v in words]):
                plain = body.replace('\\"', '"').replace("\\\\", "\\") if c == '"' else body
                end_seg()
                segs.append(SUB)
                segs.extend(_segments(plain, dispatch=True))
                segs.append(CLOSE)
                cur, curv, have = [")"], [")"], True       # the group's tail starts here
                i = j + 1
                continue
            if c == '"':
                k = body.find("$(")
                while k >= 0:           # command substitutions inside double quotes
                    depth, m = 1, k + 2
                    while m < len(body) and depth:
                        depth += {"(": 1, ")": -1}.get(body[m], 0)
                        m += 1
                    if not dispatch:
                        end_seg()
                    # dispatch (fold 4): the substitution's calls go ahead of this one and the
                    # word stays whole, as for an unquoted `$( … )`: ending the segment here made
                    # `REFMATRIX_ROOT="$(pwd)/.refmatrix" rmx sync` a call whose command word
                    # is `$(pwd)/.refmatrix`, which no head anchors on
                    segs.append(OPEN)
                    segs.extend(_segments(body[k + 2:m - 1], dispatch=dispatch))
                    segs.append(CLOSE)
                    k = body.find("$(", m)
            cur.append(body); curv.append(c + _mask(body) + c); have = True; i = j + 1
            continue
        if cmd.startswith("<<", i) and not cmd.startswith("<<<", i):
            m = _HEREDOC_RE.match(cmd, i)
            if m:
                head = strip_prefix([w for w, _v in words] + (["".join(cur)] if have else []))
                fed = dispatch and bool(head) and head[0].rsplit("/", 1)[-1] in SHELLS
                heredocs.append((m.group(2), fed)); i = m.end(); continue
        if c == "\n" and heredocs:
            end_seg()
            i += 1
            for tag, fed in heredocs:
                body_lines = []
                while i < n:
                    e = cmd.find("\n", i)
                    line = cmd[i:n if e < 0 else e]
                    i = n if e < 0 else e + 1
                    if line.strip() == tag:
                        break
                    body_lines.append(line)
                if fed:
                    segs.append(SUB)
                    segs.extend(_segments("\n".join(body_lines), dispatch=True))
                    segs.append(CLOSE)
            heredocs = []
            continue
        if dispatch and cmd.startswith("$(", i):
            # an unquoted `$( … )` stays part of its word (`X=$(pwd)/.refmatrix` is one value)
            # and its commands are parsed too, ahead of the call they feed
            depth, m = 1, i + 2
            while m < n and depth:
                depth += {"(": 1, ")": -1}.get(cmd[m], 0)
                m += 1
            segs.append(OPEN)
            segs.extend(_segments(cmd[i + 2:m - 1], dispatch=True))
            segs.append(CLOSE)
            end = m - 1 if depth == 0 else m          # an unclosed `$(` runs to the end
            cur.append(cmd[i:m])
            curv.append(cmd[i:i + 2] + _mask(cmd[i + 2:end], _SUBST_HIDES) + cmd[end:m])
            have = True; i = m; continue
        if dispatch and c == "(" and defines_function():
            m = _EMPTY_PARENS_RE.match(cmd, i)
            if m:
                # task-I1.c fold 4 (L320 (1), bsd-i1c c2-B1): `NAME()` / `function NAME()`
                # defines a function, it opens no subshell: the head is dropped and its
                # `{ … }` body is read as calls, a group like any other. Read as `(` + `)`,
                # fold 3's closer put the body behind `)`, where no head anchors on it.
                name = [w for w, _v in words] + (["".join(cur)] if have else [])
                words.clear(); cur, curv, have = [], [], False; i = m.end()
                segs.append([(FN, name[-1])])     # bug-660: the body that follows is NAME's
                continue
        if c in "()":
            end_seg(); segs.append(OPEN if c == "(" else CLOSE); i += 1
            if dispatch and c == ")":
                # task-I1.c fold 3 (bsd-i1c c-B1): the words after `)` up to the next operator
                # are the subshell's redirects; they form its closer segment, `)` first
                cur, curv, have = [")"], [")"], True
            continue
        if dispatch and c == "&" and ((i > 0 and cmd[i - 1] in "<>")
                                      or cmd.startswith("&>", i)):
            cur.append(c); curv.append(c); have = True; i += 1; continue
        m = SEGMENT_SPLIT_RE.match(cmd, i)
        if m:
            end_seg()
            if dispatch:
                op = m.group(0)
                mark = {"|": PIPE, "&&": AND, "||": OR, "`": OR, "&": BG}.get(op)
                if mark is not None:
                    segs.append(mark)
            i = m.end(); continue
        if c.isspace():
            end_word(); i += 1
            if dispatch and len(words) == 2 and words[0][0] == "function" and defines_function():
                segs.append([(FN, words[1][0])])  # bug-660: the body that follows is NAME's
                words.clear()          # `function NAME { … }`: the body is the calls (c2-B1)
            continue
        cur.append(c); curv.append(c); have = True; i += 1
    end_seg()
    return segs


def strip_prefix(w: "list[str]", assigns: "dict[str, str] | None" = None) -> "list[str]":
    """The command words after env assignments and wrappers (env, sudo, time, command, `{`).
    `assigns`, when given, collects the `NAME=value` words dropped on the way (the leading
    assignments and `env`'s), last one winning."""
    while w:
        m = _ASSIGN_RE.match(w[0])
        if m or w[0] in WRAPPERS:
            if m and assigns is not None:
                assigns[m.group(1)] = m.group(2)
            w = w[1:]
        elif w[0] == "env":
            w = w[1:]
            while w and (w[0].startswith("-") or "=" in w[0]):
                # bug-384 (d), L347 (1), P14: an option that takes an operand takes the next
                # word too (`-u NAME`, `--unset NAME`, `-C DIR`, `--chdir DIR`, `-P PATH`,
                # `-S STRING`), or `env -u X cmd` kept `X` as the head and every head-anchored
                # unit missed `cmd`
                if w[0] in _ENV_OPERAND_OPTS:
                    w = w[2:]
                    continue
                m = _ASSIGN_RE.match(w[0])
                if m and assigns is not None:
                    assigns[m.group(1)] = m.group(2)
                w = w[1:]
        elif w[0] == "sudo":
            w = w[1:]
            while w and w[0].startswith("-"):
                w = w[2:] if w[0] in ("-u", "-g") else w[1:]
        else:
            break
    return w


def expand(text: str, known: "dict[str, str]") -> str:
    """`$NAME` / `${NAME}` in `text` replaced by its value in `known` (bug-380 P10, L341 (3):
    the variables `calls` resolved); any other `$` is left as written, so the caller still sees
    an unresolved root."""
    return _VAR_RE.sub(lambda m: known.get(m.group(1) or m.group(2), m.group(0)), text)


def _never_resolved(segs: list) -> "set[str] | None":
    """The names a line never resolves (bug-380 P10, bug-384 (a)), or None when the line runs
    `source`, `.` or `eval` inside a `{ … }` group / function body or a loop (outside a child
    shell): it can bind anything, whenever the body runs. A name is never resolved when a bare
    word `NAME` appears (`for`, `read`, `unset`, `export NAME`, `printf -v` …), or when the
    name is bound (`_bindings`) inside a `{ … }` group or function body or a loop: that binding
    runs when the function is called or the loop comes round, out of the line's text order,
    which the ordered walk in `calls` cannot follow. A `source` anywhere else is followed in
    order by `calls`: it unresolves what was resolved before it."""
    never: "set[str]" = set()
    groups: "list[bool]" = []                 # open `( … )`: is each a child shell
    blocks: "list[str]" = []                  # open `{ … }` groups and loops
    for s in segs:
        if s in (OPEN, SUB):
            groups.append(s == SUB)
            continue
        if s == CLOSE:
            if groups:
                groups.pop()
            continue
        if s in _MARKERS:
            continue
        raw = [w for w, _v in s]
        head = strip_prefix(list(raw))
        if raw[0] == "{":
            blocks.append("{")
        elif raw[0] in ("for", "while", "until", "select"):
            blocks.append("loop")
        if head and head[0] in _REBINDS and blocks and not any(groups):
            return None
        if blocks:
            never.update(_bindings(raw, head))
        never.update(x for x in raw if not _BIND_RE.match(x) and _NAME_RE.fullmatch(x))
        for kind, closer in (("{", "}"), ("loop", "done")):
            if raw[0] == closer and kind in blocks:
                del blocks[len(blocks) - 1 - blocks[::-1].index(kind)]
    return never


def _fresh_path(text: str) -> bool:
    """Is `text` the fresh directory or a path inside it (no `..` climbing out)?"""
    if text == FRESH:
        return True
    return text.startswith(FRESH + "/") and ".." not in text[len(FRESH) + 1:].split("/")


def _resolve_value(value: str, known: "dict[str, str]") -> "str | None":
    """An assignment's value as L341 (3) and bug-384 (a) resolve it: `$(mktemp …)` /
    `$(cat …)` (P5's forms) as `FRESH`; a literal absolute path (`~` expanded, normalised); a
    resolved variable plus a literal suffix (`P=$S/p`, `FRESH` when `S` is). None for anything
    else, which unresolves the name."""
    if _FRESH_VALUE_RE.match(value):
        return FRESH
    if "`" in value or "$(" in value:
        return None
    v = os.path.expanduser(value) if value == "~" or value.startswith("~/") else value
    e = expand(v, known)
    if "$" in e:
        return None
    if FRESH in e:
        return FRESH if _fresh_path(e) else None
    return os.path.normpath(e) if os.path.isabs(e) else None


def move(base: str, path: str) -> str:
    """`path` (expanded) against `base`, as a `cd`, a `git -C` or a store root moves it: a
    path holding an unresolved `$` is `?cd <path>`; a fresh path (`_fresh_path`) is `FRESH`;
    any other mention of `FRESH` is `?cd <path>` (not known); else `resolve_dir`, which
    decides the rest (an absolute path leaves any base)."""
    if "$" in path or (FRESH in path and not _fresh_path(path)):
        return f"?cd {path}"
    if _fresh_path(path):
        return FRESH
    return resolve_dir(base, path)


def resolve_dir(base: str, path: str) -> str:
    """`path` against `base` (`~` expanded): the ONE place a target is decided.

    An absolute (or `~`) path names its directory whatever `base` is: a known directory, an
    unknown one (`?cd $X`) or the fresh one (`FRESH`). bug-388 (bsd-0890 r1 B1, 2026-11-29;
    PATTERN unresolved-target-judged-at-cwd, the third sighting after bug-381 and bug-384 (b)):
    bug-384 let an absolute path leave the fresh base inside `move` but sent an unknown base
    here, which kept it unknown, so `cd $FOO; cd <store tree> && rmx sync` (and `pushd`,
    `git -C`, `--root`, `REFMATRIX_ROOT=` after it) was judged at the envelope's cwd and passed
    every `where: store` unit from a clone. A relative path from an unknown base stays unknown
    (nothing is guessed; the dispatcher reads it as unknown on `where: store`, L360); from the
    fresh base it stays fresh, and a `..` out of it is `?cd <path>`."""
    p = os.path.expanduser(path)
    if os.path.isabs(p):
        return os.path.normpath(p)
    if base == FRESH and ".." in p.split("/"):
        return f"?cd {path}"
    if base.startswith("?"):       # a relative move from a base not known stays unknown
        return base
    return os.path.normpath(os.path.join(base, p))


@dataclass(frozen=True)
class Call:
    """One simple command of a line. `words`: after env assignments and wrappers; `here`: the
    directory the `cd` / `pushd` before it left (`?cd <arg>` when that `cd` was not followed);
    `env`: its leading `NAME=value` assignments; `git_verb` / `repo`: for a git call, the verb
    after git's global options and `here` moved by every `-C` (`here` for any other call)."""
    words: "tuple[str, ...]"
    here: str
    env: "dict[str, str]" = field(default_factory=dict)
    git_verb: "str | None" = None
    repo: str = ""
    # dispatch mode only (task-I1.c fold): the words as written, quoted parts masked, after the
    # same prefix strip as `words`; and whether a `|` pipes this call into the next one
    view: "tuple[str, ...]" = ()
    piped: bool = False
    # dispatch mode (fold 3, c-B1): the groups this call runs inside (`( … )`, an unwrapped
    # `-c` / `eval` argument, `{ …; }`, a `for` / `while` / `until` loop), innermost last, and,
    # for a group's closer (`) …`, `} …`, `done …`), the group it closes
    enclosing: "tuple[int, ...]" = ()
    closer_of: "int | None" = None
    # dispatch mode (L312 (3)): the `NAME=value` words the prefix strip dropped (the leading
    # assignments and `env`'s), as written, quoted parts masked: a command's text includes them
    assign_view: "tuple[str, ...]" = ()
    # dispatch mode (bug-380 P10, L341 (3)): the variables resolved where this call runs, for
    # the dispatcher's own roots (`REFMATRIX_ROOT=$P/…`, `--root $S/…`): `shell_calls.expand`
    resolved: "dict[str, str]" = field(default_factory=dict)
    # dispatch mode (bug-660, window 1): for a call in a function body that the body did not
    # move (no `cd` of its own before it), the (here, resolved) of each later call of the
    # function in the line, in order. A body runs where the function is CALLED: `R() { … rmx
    # "$@"; }; cd $P && R init` runs rmx in `$P`, not where `R` was defined. Empty when the
    # line never calls it (the call is then judged where it was defined, as before).
    sites: "tuple[tuple[str, dict], ...]" = ()


def calls(cmd: str, cwd: str = "", *, dispatch: bool = False) -> "list[Call]":
    """Every simple command `cmd` runs, in order, each with the directory it runs in: `cwd`,
    moved by the `cd` / `pushd` before it in the same chain or subshell (a `( ... )` restores
    it); for a git call, its repo moved by each `-C <path>` (`~` expanded, relative to the
    directory so far). A `cd` itself is not a call. A `cd $X` is not followed: the calls after
    it carry `?cd $X`, which no reader takes for a place.

    Dispatch mode, bug-380 P10 (L341 (3)): a variable the line assigned EARLIER, unconditionally,
    resolves in a `cd` / `pushd` / `git -C` target and in the call's `resolved` map. Its value is
    a literal absolute path, `$(mktemp …)`, or a resolved variable plus a literal suffix
    (`_resolve_value`). Unconditionally: an assignment-only simple command at the top level (no
    subshell, group, loop, `if` or `case`), not piped and not backgrounded, that is the first
    command of its list (after the start, `;` or a newline; it then holds for the rest of the
    line) or is reached through `&&` only (it then holds until that list meets `||` or ends).
    bug-384 (a), L345 (3): ONE ordered resolver. The LAST such assignment before a use wins
    (an unresolvable value unresolves the name), P5's `$(mktemp …)` / `$(cat …)` are cases of it
    (`FRESH`, a directory with no store), and any other binding of a name on the way (a prefix,
    `export`, a group, an `if`, after `||`, piped, backgrounded) leaves it unknown from there on.
    A name bound in a function body or a loop, or written as a bare word (`for`, `read`,
    `unset` …), and every name of a `source` / `.` / `eval` line, never resolves
    (`_never_resolved`). Anything else stays `?cd $X` (or, for `git -C $X`, `?cd $X` too,
    bug-381: it was `<cwd>/$X`, a directory that does not exist, so a store unit passed in the
    store tree) until an absolute or `~` move leaves it (`resolve_dir`, bug-388). The
    dispatcher reads a `?cd` target as unknown: `where: store` holds there, every other
    `where:` judges it at the envelope's cwd (L360, `instructions._where_at`)."""
    out: "list[Call]" = []
    here, stack = cwd, []
    kinds: "list[str]" = []          # group id -> kind: "(", "{", "loop"
    open_groups: "list[int]" = []    # the groups open at this point, innermost last
    pending: "int | None" = None     # a `( … )` group whose `)` closer segment may follow
    segs = _segments(cmd, dispatch=dispatch)
    never = _never_resolved(segs) if dispatch else None
    known: "dict[str, str]" = {}     # resolved for the rest of the line (first of its list)
    scoped: "dict[str, str]" = {}    # resolved while the current top-level list goes on by `&&`
    in_list: "list[str]" = []        # names `known` gained in the current top-level list
    lead, all_and, after_seg, piped_in = True, True, False, False
    saved: "list[tuple[bool, bool, bool, bool]]" = []   # the state at each open `( … )`
    child: "list[bool]" = []         # per open `( … )`: is it a child shell (SUB)
    cond = 0                         # open `if` / `case` statements
    fn_next: "str | None" = None     # bug-660: the function whose `{ … }` body opens next
    fn_groups: "dict[int, tuple[str, str]]" = {}   # body group id -> (name, here at its `{`)
    fn_sites: "dict[str, list[tuple[str, dict]]]" = {}  # name -> its later call sites
    fn_body: "list[tuple[int, str, str]]" = []     # (index in out, name, here at its `{`)

    def close(kind: str) -> "int | None":
        for k in range(len(open_groups) - 1, -1, -1):
            if kinds[open_groups[k]] == kind:
                return open_groups.pop(k)
        return None

    def new_list() -> None:
        # a `;` or newline between two segments at the top level: the list before has ended.
        # bug-660 (window 1, fix-0920b): not inside an open loop, `{ … }` group, `if` or `case`,
        # whose own `;` (`for a in x; do …`) is part of the compound command the list runs: a
        # `D=$(mktemp …) && for a in x; do (cd $D && …); done` lost D at the header's `;`
        nonlocal lead, all_and
        if after_seg and not saved and not open_groups and not cond:
            scoped.clear(); in_list.clear(); lead, all_and = True, True

    def visible() -> "dict[str, str]":
        # inside a child shell the parent's unexported variables are not set
        return {} if any(child) else {**known, **scoped}

    def resolve(arg: str) -> str:
        """A `cd` / `-C` argument holding `$`, with what is resolved here expanded."""
        return expand(arg, visible()) if dispatch else arg

    for n, seg in enumerate(segs):
        if seg == OPEN or seg == SUB:
            new_list()
            after_seg = False                # the group is the next element of this list
            stack.append(here)
            saved.append((lead, all_and, after_seg, piped_in))
            lead, all_and, after_seg, piped_in = True, True, False, False
            kinds.append("("); open_groups.append(len(kinds) - 1); pending = None
            child.append(seg == SUB)
            continue
        if seg == CLOSE:
            here = stack.pop() if stack else here
            if saved:
                lead, all_and, after_seg, piped_in = saved.pop()
            if child:
                child.pop()
            pending = close("(")
            continue
        if seg == PIPE:
            if out:
                out[-1] = replace(out[-1], piped=True)
            lead, after_seg, piped_in = False, False, True
            continue
        if seg in (AND, OR, BG):
            lead, after_seg = seg == BG, False
            if not saved:
                if seg == OR:
                    all_and = False; scoped.clear()
                elif seg == BG:
                    # the list ran in the background: its assignments never reach this shell
                    for name in in_list:
                        known.pop(name, None)
                    scoped.clear(); in_list.clear(); all_and = True
            continue
        if dispatch and len(seg) == 1 and seg[0][0] == FN:
            fn_next = seg[0][1]
            continue
        new_list()
        raw = [w for w, _v in seg]
        closes = None
        if dispatch:
            if raw[0] == ")" and pending is not None:
                closes = pending
            elif raw[0] == "}":
                closes = close("{")
            elif raw[0] == "done":
                closes = close("loop")
            elif raw[0] == "{":
                kinds.append("{"); open_groups.append(len(kinds) - 1)
                if fn_next is not None:
                    # bug-660: NAME's body; its later calls are its sites
                    fn_groups[len(kinds) - 1] = (fn_next, here)
                    fn_sites.setdefault(fn_next, [])
            elif raw[0] in ("for", "while", "until", "select"):
                kinds.append("loop"); open_groups.append(len(kinds) - 1)
            fn_next = None
            if raw[0] in ("if", "case"):
                cond += 1
            elif raw[0] in ("fi", "esac"):
                cond = max(0, cond - 1)
        pending = None
        assigns: "dict[str, str]" = {}
        w = strip_prefix(raw, assigns)
        view = tuple(v for _w, v in seg[len(raw) - len(w):])
        assign_view = tuple(v for w0, v in seg[:len(raw) - len(w)] if _ASSIGN_RE.match(w0))
        if never is not None:
            # bug-384 (a): one ordered resolver. An unconditional assignment-only command at
            # the top level sets each name to its value, the LAST such assignment before a use
            # winning (an unresolvable value unresolves the name); any other binding of a name
            # (a prefix, `export`, a group, an `if`, after `||`, piped, backgrounded) leaves
            # it unknown from there on.
            nxt = segs[n + 1] if n + 1 < len(segs) else None
            uncond = (not w and not saved and not open_groups and not cond and not piped_in
                      and nxt not in (PIPE, BG) and (lead or all_and)
                      and all(_ASSIGN_RE.match(x) for x in raw))
            if w and w[0] in _REBINDS and not any(child):
                # a `source` / `eval` may rebind anything resolved so far (bug-384)
                known.clear(); scoped.clear(); in_list.clear()
            pairs = ([_ASSIGN_RE.match(x).groups() for x in raw] if uncond
                     else [(name, None) for name in _bindings(raw, w)])
            for name, value in pairs:           # in order: `S=/a T=$S/x` reads `/a`
                r = None
                if uncond and name not in never:
                    r = _resolve_value(value, {**known, **scoped})
                known.pop(name, None); scoped.pop(name, None)
                if r is None:
                    continue
                if lead:
                    known[name] = r; in_list.append(name)
                else:
                    scoped[name] = r     # a value that holds only while this list goes on
        if not w:
            lead, after_seg, piped_in = False, True, False
            continue
        lead, after_seg, piped_in = False, True, False
        if w[0] in ("cd", "pushd"):
            args = [a for a in w[1:] if not a.startswith("-")]
            if args and dispatch:
                # an unresolved `$` is not followed: said at the call, not guessed
                here = move(here, resolve(args[0]))
            elif args and "$" in args[0]:
                here = f"?cd {args[0]}"
            elif args:
                here = resolve_dir(here, args[0])
            continue
        verb, repo = None, here
        if w[0].rsplit("/", 1)[-1] == "git":
            k = 1
            while k < len(w) and w[k].startswith("-"):
                if w[k] == "-C" and k + 1 < len(w):
                    arg = w[k + 1]
                    if dispatch:
                        # bug-381: an unresolved `-C $X` is `?cd $X`, never `<cwd>/$X`
                        repo = move(repo, resolve(arg))
                    else:
                        repo = resolve_dir(repo, arg)
                k += 2 if w[k] in GIT_OPT_WITH_ARG else 1
            verb = w[k] if k < len(w) else None
        if dispatch:
            body = [g for g in open_groups if g in fn_groups]
            if body:
                name, at = fn_groups[body[-1]]
                fn_body.append((len(out), name, at))
            elif w[0] in fn_sites:
                fn_sites[w[0]].append((here, visible()))
        out.append(Call(tuple(w), here, assigns, verb, repo, view,
                        enclosing=tuple(open_groups), closer_of=closes, assign_view=assign_view,
                        resolved=visible() if dispatch else {}))
    for i, name, at in fn_body:
        # bug-660: a body call the body did not move runs at each later call of its function
        if out[i].here == at and fn_sites.get(name):
            out[i] = replace(out[i], sites=tuple(fn_sites[name]))
    return out


# bug-660 / bug-662: the builtins whose bare-word arguments bind a name (a loop variable, a
# `read` target, a `local NAME` with no value): the line does not show what it holds.
_BINDERS = ("for", "select", "read", "unset", "printf", "getopts", "mapfile", "readarray",
            *_DECLARES)


def line_bindings(cmd: str) -> "dict[str, list[str | None]]":
    """Every binding of each name ANYWHERE in the line, in the dispatcher's reading (bug-660 /
    bug-662, A1 on L591): a value for a `NAME=value` (a leading or `env` assignment, a
    declaration's argument), None for a binding whose value the line does not show (`NAME+=`,
    a bare word of a binder: `for NAME`, `read NAME`, `local NAME`). Unlike `calls`' ordered
    resolver it ignores order and scope (a function body, a loop, after a newline or a
    `source`): `instructions._scratch_text` asks only whether every value the line could
    give a name is under a temp root."""
    out: "dict[str, list[str | None]]" = {}
    for s in _segments(cmd, dispatch=True):
        if s in _MARKERS or (len(s) == 1 and s[0][0] == FN):
            continue
        raw = [w for w, _v in s]
        w = strip_prefix(list(raw))
        for x in raw[:len(raw) - len(w)]:
            m = _ASSIGN_RE.match(x)
            if m:
                out.setdefault(m.group(1), []).append(m.group(2))
        if not w:
            continue
        m = _BIND_RE.match(w[0])
        if m:
            out.setdefault(m.group(1), []).append(None)
        elif w[0] in _BINDERS:
            for x in w[1:]:
                m = _ASSIGN_RE.match(x)
                if m and w[0] in _DECLARES:
                    out.setdefault(m.group(1), []).append(m.group(2))
                elif _NAME_RE.fullmatch(x):
                    out.setdefault(x, []).append(None)
    return out


# ---- CF2 (0930-CF1, task-cf2 D2): the `rmx` calls a text makes ---------------------------------
#
# One call parser for every reader of generated config: `capabilities` (the hook commands, the git
# hooks, the search scripts, the check units' `run:` lines and the route bodies) and the
# instruction compile (`instructions.compile_layers`' `unknown builtin` rule). It lives here, not in
# `capabilities`, because `capabilities` imports `instructions`: placed there, the compile's import
# would be a cycle (task-cf2 `#amend-680b1`).

# A variable bound to the hook runtime: `RMX=rmx` or `RMX="${RMXGREP_RMX:-rmx}"` (the search
# script's form). Its default is what runs; an override through the env names another runtime,
# which, like an explicit path, is not modelled.
_RMX_BIND_RE = re.compile(r"(?:^|[\s;&|(])(?:export\s+|local\s+|readonly\s+|declare\s+)?"
                          r"([A-Za-z_]\w*)=([\"']?)(?:rmx|\$\{[A-Za-z_]\w*:-rmx\})\2(?=$|[\s;&|)])",
                          re.M)
# A redirection word (`>/dev/null`, `2>`, `&>x`, `<in`); a `<…>` word is a placeholder, not one.
_REDIRECT_RE = re.compile(r"^(?:\d*|&)(?:>>?|<)(?:&-?\d*)?")


def cut_comments(text: str) -> str:
    """`text` with every unquoted shell comment cut: a `#` at a word's start (the line's first
    non-blank character, or after whitespace) outside quotes, to the end of its line. A quote
    opened in a comment would otherwise swallow the script after it (`repository's` in the
    commit-msg hook's header line)."""
    out: "list[str]" = []
    quote = ""
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if quote:
            out.append(c)
            if c == "\\" and quote == '"' and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if c == quote:
                quote = ""
            i += 1
            continue
        if c == "\\" and i + 1 < n:
            out.append(text[i:i + 2])
            i += 2
            continue
        if c in "'\"":
            quote = c
        elif c == "#" and (i == 0 or text[i - 1] in " \t\n;&|("):
            j = text.find("\n", i)
            i = n if j < 0 else j
            continue
        out.append(c)
        i += 1
    return "".join(out)


def rmx_calls(text: str) -> "list[tuple[str, ...]]":
    """The words of every `rmx` call `text` makes, after the `rmx` word, redirections dropped,
    comments cut (`cut_comments`). A call is a simple command (`calls`) whose command word is the
    bare word `rmx`, or a variable the same text binds to `rmx` or to `${<ENV>:-rmx}` (`$RMX`,
    `"$RMX"`, `${RMX}`). An explicit path (`.venv-eval/bin/rmx`, `~/bin/rmx`) names another
    runtime and is not a call."""
    text = cut_comments(text)
    names = {m.group(1) for m in _RMX_BIND_RE.finditer(text)}
    heads = {"rmx"} | {f"${n}" for n in names} | {f"${{{n}}}" for n in names}
    out: "list[tuple[str, ...]]" = []
    for c in calls(text):
        w = list(c.words)
        if not w or w[0] not in heads:
            continue
        args: "list[str]" = []
        drop_next = False
        for x in w[1:]:
            if drop_next:
                drop_next = False
                continue
            m = _REDIRECT_RE.match(x)
            if m and not (x.startswith("<") and x.endswith(">")):
                drop_next = m.group(0) == x          # a bare operator: its target follows
                continue
            args.append(x)
        out.append(tuple(args))
    return out
