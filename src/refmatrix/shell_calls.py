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
from dataclasses import dataclass, field

GIT_OPT_WITH_ARG = ("-C", "-c", "--git-dir", "--work-tree", "--namespace")
SEGMENT_SPLIT_RE = re.compile(r"&&|\|\||[;|&\n`]")
OPEN, CLOSE = ["\0("], ["\0)"]       # subshell markers between the simple commands
WRAPPERS = ("time", "command", "nohup", "exec", "{", "!", "builtin",
            "do", "then", "else", "elif", "if", "while", "until")   # loop / if bodies
_ASSIGN_RE = re.compile(r"^([A-Za-z_]\w*)=(.*)$", re.S)


def segments(cmd: str) -> "list[list[str]]":
    """The simple commands of a shell line as word lists, with `(`/`)` as marker segments:
    split on unquoted `&&`, `||`, `;`, `|`, `&`, newlines and backticks; quotes group a word and
    hide operators; heredoc bodies are skipped; a `$(...)` inside double quotes is parsed as its
    own commands. Not a full shell: enough to tell a command from text."""
    segs: "list[list[str]]" = []
    words: "list[str]" = []
    cur: "list[str]" = []
    have = False
    heredocs: "list[str]" = []
    i, n = 0, len(cmd)

    def end_word():
        nonlocal cur, have
        if have:
            words.append("".join(cur))
        cur, have = [], False

    def end_seg():
        nonlocal words
        end_word()
        if words:
            segs.append(words)
        words = []

    while i < n:
        c = cmd[i]
        if c == "\\" and i + 1 < n:
            cur.append(cmd[i + 1]); have = True; i += 2; continue
        if c in "'\"":
            j = i + 1
            while j < n and cmd[j] != c:
                j += 2 if (c == '"' and cmd[j] == "\\") else 1
            body = cmd[i + 1:j]
            if c == '"':
                k = body.find("$(")
                while k >= 0:           # command substitutions inside double quotes
                    depth, m = 1, k + 2
                    while m < len(body) and depth:
                        depth += {"(": 1, ")": -1}.get(body[m], 0)
                        m += 1
                    end_seg()
                    segs.append(OPEN)
                    segs.extend(segments(body[k + 2:m - 1]))
                    segs.append(CLOSE)
                    k = body.find("$(", m)
            cur.append(body); have = True; i = j + 1; continue
        if cmd.startswith("<<", i) and not cmd.startswith("<<<", i):
            m = re.match(r"<<-?\s*(['\"]?)([A-Za-z_][\w]*)\1", cmd[i:])
            if m:
                heredocs.append(m.group(2)); i += m.end(); continue
        if c == "\n" and heredocs:
            end_seg()
            i += 1
            for tag in heredocs:
                while i < n:
                    e = cmd.find("\n", i)
                    line = cmd[i:n if e < 0 else e]
                    i = n if e < 0 else e + 1
                    if line.strip() == tag:
                        break
            heredocs = []
            continue
        if c in "()":
            end_seg(); segs.append(OPEN if c == "(" else CLOSE); i += 1; continue
        m = SEGMENT_SPLIT_RE.match(cmd, i)
        if m:
            end_seg(); i = m.end(); continue
        if c.isspace():
            end_word(); i += 1; continue
        cur.append(c); have = True; i += 1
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


def resolve_dir(base: str, path: str) -> str:
    """`path` against `base` (`~` expanded). A base that is not known (`?cd $X`) stays
    unknown: nothing is guessed."""
    if base.startswith("?"):       # a cd whose target is not known stays unknown
        return base
    return os.path.normpath(os.path.join(base, os.path.expanduser(path)))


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


def calls(cmd: str, cwd: str = "") -> "list[Call]":
    """Every simple command `cmd` runs, in order, each with the directory it runs in: `cwd`,
    moved by the `cd` / `pushd` before it in the same chain or subshell (a `( ... )` restores
    it); for a git call, its repo moved by each `-C <path>` (`~` expanded, relative to the
    directory so far). A `cd` itself is not a call. A `cd $X` is not followed: the calls after
    it carry `?cd $X`, which no reader takes for a place."""
    out: "list[Call]" = []
    here, stack = cwd, []
    for w in segments(cmd):
        if w == OPEN:
            stack.append(here); continue
        if w == CLOSE:
            here = stack.pop() if stack else here
            continue
        assigns: "dict[str, str]" = {}
        w = strip_prefix(w, assigns)
        if not w:
            continue
        if w[0] in ("cd", "pushd"):
            args = [a for a in w[1:] if not a.startswith("-")]
            if args and "$" in args[0]:
                here = f"?cd {args[0]}"      # not followed: said at the call, not guessed
            elif args:
                here = resolve_dir(here, args[0])
            continue
        verb, repo = None, here
        if w[0].rsplit("/", 1)[-1] == "git":
            k = 1
            while k < len(w) and w[k].startswith("-"):
                if w[k] == "-C" and k + 1 < len(w):
                    repo = resolve_dir(repo, w[k + 1])
                k += 2 if w[k] in GIT_OPT_WITH_ARG else 1
            verb = w[k] if k < len(w) else None
        out.append(Call(tuple(w), here, assigns, verb, repo))
    return out
