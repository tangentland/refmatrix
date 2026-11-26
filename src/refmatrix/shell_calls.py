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


# ---- the command as the shell runs it (task-I1.c fold, L288 P1, L289 (3)) -------------------
#
# The lead's 30-day replay of I1.c's units (workflow/measurements/instruction-replay.md
# #pattern-bugs, P1) found 63 hits across eight units on text the shell never runs: a heredoc
# body fed to `cat` or `python3 -`, a quoted argument, a `|` inside a quoted grep regex read as a
# pipe. One live block on 2026-11-26: enforce-test-to-file.sh denied the lead's read-only
# analysis script because its quoted regex held the word `pytest`. `command_view` is the ONE
# place that builds the text a `command` pattern is matched against, so no unit masks for
# itself.

MASK = "\x1f"
SHELLS = ("sh", "bash", "zsh")
# Inside a masked quote these become MASK: the quote stays ONE word to a pattern, so its
# content is still readable as an argument (`-k "not slow"`, a quoted live path in an
# assignment value) but can never open a command position or read as an operator.
_QUOTE_HIDES = frozenset(" \t\n;&|()<>`")
_SHELL_C_RE = re.compile(r"^-[A-Za-z]*c[A-Za-z]*$")
_HEREDOC_RE = re.compile(r"<<-?\s*(['\"]?)([A-Za-z_][\w]*)\1")


def _mask(text: str) -> str:
    return "".join(MASK if ch in _QUOTE_HIDES else ch for ch in text)


def _head(words: "list[str]") -> "list[str]":
    """The words of a simple command after its assignments and wrappers (`strip_prefix`)."""
    return strip_prefix(list(words))


def _runs_its_argument(words: "list[str]") -> bool:
    """Does the next word of this simple command run as a command line: the argument of
    `sh|bash|zsh -c` (any flag cluster holding `c`, e.g. `-lc`), or of `eval`?"""
    head = _head(words)
    if not head:
        return False
    name = head[0].rsplit("/", 1)[-1]
    if name == "eval":
        return True
    return name in SHELLS and len(head) >= 2 and bool(_SHELL_C_RE.match(head[-1]))


def command_view(cmd: str) -> str:
    """`cmd` as the text a `command` pattern is matched against (L288 P1): what the shell runs.

    - A heredoc body is dropped, unless the heredoc feeds `sh`, `bash` or `zsh`: then its body
      is matched as commands, inside `( … )`.
    - A quoted string is masked: its quotes stay, and its spaces and shell operators become
      `MASK`, so it is one opaque word. Its other characters stay, so an argument pattern still
      reads it, and a quoted assignment value is still a value (P4).
    - The quoted argument of `sh|bash|zsh -c` or of `eval` is matched as commands, inside
      `( … )`; a `$( … )` inside double quotes is matched as commands too (the shell runs it).

    Unquoted text is copied as it is. Accepted carve-outs (L289 (5)): a heredoc fed to
    `python3 -` is masked even when the script shells out; an unquoted `bash -c word` is one
    word, as the shell reads it. Pure: no I/O."""
    out: "list[str]" = []
    words: "list[str]" = []        # the current simple command's words, unquoted
    cur: "list[str]" = []
    have = False
    heredocs: "list[tuple[str, bool]]" = []
    i, n = 0, len(cmd)

    def end_word():
        nonlocal cur, have
        if have:
            words.append("".join(cur))
        cur, have = [], False

    def end_cmd():
        nonlocal words
        end_word()
        words = []

    while i < n:
        c = cmd[i]
        if c == "\\" and i + 1 < n:
            out.append(cmd[i:i + 2]); cur.append(cmd[i + 1]); have = True; i += 2; continue
        if c in "'\"":
            j = i + 1
            while j < n and cmd[j] != c:
                j += 2 if (c == '"' and cmd[j] == "\\") else 1
            body = cmd[i + 1:j]
            plain = body.replace('\\"', '"').replace("\\\\", "\\") if c == '"' else body
            if not have and _runs_its_argument(words):
                out.append(" ( " + command_view(plain) + " ) ")
            elif c == '"' and "$(" in body:
                out.append(c + _view_substitutions(body) + c)
            else:
                out.append(c + _mask(body) + c)
            cur.append(plain); have = True; i = j + 1; continue
        if cmd.startswith("<<", i) and not cmd.startswith("<<<", i):
            m = _HEREDOC_RE.match(cmd, i)
            if m:
                end_word()
                head = _head(words)
                fed = bool(head) and head[0].rsplit("/", 1)[-1] in SHELLS
                heredocs.append((m.group(2), fed))
                out.append(m.group(0)); i = m.end(); continue
        if c == "\n" and heredocs:
            out.append("\n"); end_cmd(); i += 1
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
                    out.append("(\n" + command_view("\n".join(body_lines)) + "\n)\n")
            heredocs = []
            continue
        m = SEGMENT_SPLIT_RE.match(cmd, i)
        if m or c in "()":
            end_cmd()
            tok = m.group(0) if m else c
            out.append(tok); i += len(tok); continue
        if c.isspace():
            end_word(); out.append(c); i += 1; continue
        out.append(c); cur.append(c); have = True; i += 1
    return "".join(out)


def _view_substitutions(body: str) -> str:
    """A double-quoted body with each `$( … )` matched as commands and the rest masked."""
    parts, k, last = [], body.find("$("), 0
    while k >= 0:
        depth, m = 1, k + 2
        while m < len(body) and depth:
            depth += {"(": 1, ")": -1}.get(body[m], 0)
            m += 1
        parts.append(_mask(body[last:k]))
        parts.append("$( " + command_view(body[k + 2:m - 1]) + " )")
        last = m
        k = body.find("$(", m)
    parts.append(_mask(body[last:]))
    return "".join(parts)
