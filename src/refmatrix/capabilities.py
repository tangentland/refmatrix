"""Generated config is checked against the runtime that executes it (CF2, 0930-CF1, POP row 6b).

`rmx install-hooks --check` proves the installed config equals the render; nothing proved the
runtime that executes it serves what it names. Hook commands, git hooks, the search scripts and
the check units' `run:` lines run the hook PATH's `rmx` (`hooks.HOOK_ENV`: `$HOME/bin`,
`$HOME/.local/bin`, then `$PATH`: the deploy), agent `tools:` are served by the session's mod,
and the route bodies (commands, skills, the briefing) are run by a model in the session's Bash.
Master's render took effect while both were older: bug-492 (112 `No such command` rows),
0930-B1 (agents with no rmx tool, silently), green-0930w's open item 1, and 680-B1 (a check
unit's builtin the deployed rmx lacked, read as `fail` on every commit).

This module generalises the two parts that already did it right (task-cf2 `#why`):
`launchctl.binary_identity` asks a binary what it is before rendering against it and reads an
unknown answer as an objection; the mod registers only the tools its store serves and says a skew
once per change. One judge, `missing`, reads the needs a config names (`config_needs`,
`render_needs`, `body_needs`) against a runtime's manifest (`rmx version --json --cli`,
`cli.cli_manifest`) and the mod's served tools (`served_tools`); every miss prints through ONE
class table, `CAPABILITY_LINES` (bug-619's rule; its routes are followed by
`tests/test_hook_wiring.py::test_every_capability_hint_works`).

It imports stdlib, `shell_calls`, `agent_ledger`, `modgen`, `modctl` and `instructions`, never
`cli` or `verbs` (ADR 0006): the CLI layer hands its own manifest in as a callable
(`runtime_manifest(..., own=)`), so a runtime that is this process is answered in-process.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from refmatrix import agent_ledger, modctl, modgen, shell_calls

# ---- the class table (D2) ----------------------------------------------------------------------

# Every miss prints through this table and nothing else (`tests/test_hooks_reproducible.py`
# `_HINT_TABLES`). Each backticked `rmx` route is one the test runs as printed:
# `rmx install-hooks --check` is the diagnostic (it exits 1 and names the same miss again), and
# `rmx mod enable` makes the agent leg clean (D5: the real twin of the faked session restart).
# `{calls}` is one or more "`rmx <call>` (<where>)" items; `{rejected}` is empty at `--check` and
# `--apply`, and at SessionStart "; N call(s) rejected since <ts>, newest <ts>" (D4).
CAPABILITY_LINES = {
    "cli-command": ("rmx hooks: the hook runtime (rmx {version}, {runtime}) has no command "
                    "{calls}{rejected}; every such call fails until a deploy that has it: "
                    "`rmx install-hooks --check` lists each"),
    "cli-option": ("rmx hooks: the hook runtime (rmx {version}, {runtime}) has no option or "
                   "value {calls}{rejected}; every such call fails until a deploy that has it: "
                   "`rmx install-hooks --check` lists each"),
    "tool-unserved": ("rmx agents: {agents} list {tools}, which the mod at {mod} (rmx {version}) "
                      "does not serve, so an agent dispatched with it gets no such tool until a "
                      "deploy that has it: `rmx install-hooks --check` lists each"),
    "mod-off": ("rmx agents: {n} agent definition(s) list mcp__rmx__ tools ({agents}) and no "
                "settings scope loads the mod, so an agent dispatched here gets no rmx tool: run "
                "`rmx mod enable`, then restart the session"),
    "runtime-unknown": ("rmx hooks: the runtime {runtime} could not say what it serves "
                        "({reason}), so nothing the config names is known to run: "
                        "`rmx install-hooks --check` passes once it answers"),
}

# D2: how long `runtime_manifest` waits for a binary's answer (the 30 s of `binary_identity`),
# and the test-sized knob (test discipline 6: no test sits out the real bound).
ASK_TIMEOUT_ENV = "RMX_RUNTIME_ASK_TIMEOUT_S"
ASK_TIMEOUT_S = 30.0
TOOL_PREFIX = "mcp__rmx__"
# D3b: a word holding any of these is a placeholder, never a route's word.
PLACEHOLDER_MARKS = ("<", ">", "{", "}", "[", "]", "$", "…", "...")
# D3b: a fence whose info string is empty or one of these is walked; `example` in it is not.
SHELL_INFOS = ("bash", "sh", "shell", "zsh", "console")
SETTINGS_REL = ".claude/settings.json"


@dataclass(frozen=True)
class Need:
    """One capability a config names. `kind`: `cli` (an `rmx` call: `words` are the words after
    `rmx`) or `tool` (`mcp__rmx__<x>`). `where`: the file (project-relative where it is in the
    project), `<file>:<line>` for a body route. `events`: what runs it (settings events, a git
    hook's name, a check unit, an agent). `body`: a route in a body (D3b: positionals are not
    checked and placeholders are skipped)."""
    kind: str
    name: str
    where: str
    events: "tuple[str, ...]" = ()
    words: "tuple[str, ...]" = ()
    body: bool = False


@dataclass(frozen=True)
class Miss:
    """One need the runtime lacks: its `CAPABILITY_LINES` class and the offending `call` (the
    command path plus the option, value or builtin the runtime lacks, `rmx `-led; a tool's
    name for `tool-unserved`)."""
    cls: str
    call: str
    need: Need


@dataclass(frozen=True)
class Unknown:
    """A runtime or a mod that could not say what it serves: `runtime` names it, `reason` why.
    Never read as "fine" (Q-c)."""
    runtime: str
    reason: str


@dataclass(frozen=True)
class Served:
    """`served_tools`' answer: `state` is `served` (`tools`, from the mod at `folder`, version
    `version`), `mod-off` (no settings scope loads the mod) or `unknown` (`unknown` says why)."""
    state: str
    tools: "frozenset[str]" = frozenset()
    folder: str = ""
    version: str = ""
    unknown: "Unknown | None" = None


# ---- reading a config's needs (D2) -------------------------------------------------------------

def _cli_needs(text: str, where: str, events: "tuple[str, ...]",
               body: bool = False) -> "list[Need]":
    return [Need("cli", "rmx " + " ".join(w), where, events, tuple(w), body)
            for w in shell_calls.rmx_calls(text)]


def settings_needs(block: dict, where: str = SETTINGS_REL) -> "list[Need]":
    """The `rmx` calls of every rmx-managed hook entry of a settings `hooks` block, each with
    its event. `block` is the settings object (or `render_managed`'s, which holds `hooks`)."""
    from refmatrix.hooks import _is_rmx_hook
    out: "list[Need]" = []
    for event, entries in ((block or {}).get("hooks") or {}).items():
        for entry in entries or []:
            for h in (entry or {}).get("hooks") or []:
                cmd = (h or {}).get("command") or ""
                if _is_rmx_hook(cmd):
                    out += _cli_needs(cmd, where, (event,))
    return out


def table_needs(text: str, where: str) -> "list[Need]":
    """The `rmx` calls of each check unit's `run:` in a compiled table's text (the file
    `rules check` reads). Raises ValueError when the text is not the table."""
    doc = json.loads(text)
    if not isinstance(doc, dict) or not isinstance(doc.get("units"), list):
        raise ValueError("it holds no `units` list")
    out: "list[Need]" = []
    for u in doc["units"]:
        run = u.get("run") if isinstance(u, dict) else None
        if isinstance(run, str):
            out += _cli_needs(run, where, (f"check `{u.get('id')}`",))
    return out


def _shell_artifact(name: str, text: str) -> bool:
    """A search script or git hook that a shell runs: `.sh`, or a `sh`/`bash`/`zsh` shebang
    (`rmxgrep-rewrite.py` is python3 and calls no `rmx`)."""
    if name.endswith(".sh"):
        return True
    first = text.split("\n", 1)[0]
    return first.startswith("#!") and any(s in first for s in ("sh", "bash", "zsh")) \
        and "python" not in first


def render_needs(block: dict, artifacts: "dict[str, str]") -> "list[Need]":
    """The needs of a render before it is written: `block` as `hooks.render_managed` returns
    it, `artifacts` {the path it is written to: its text} (`.git/hooks/<name>`,
    `~/.claude/hooks/<name>`, `.claude/rmx-instructions.json`)."""
    from refmatrix.instructions import COMPILED_REL
    out = settings_needs(block)
    for path, text in artifacts.items():
        name = path.rsplit("/", 1)[-1]
        if path.endswith(COMPILED_REL) or name == Path(COMPILED_REL).name:
            out += table_needs(text, path)
        elif _shell_artifact(name, text):
            ev = (name,) if "/.git/hooks/" in "/" + path else (path,)
            out += _cli_needs(text, path, ev)
    return out


def _rel(path: Path, project_root: Path, home: Path) -> str:
    try:
        return str(path.relative_to(project_root))
    except ValueError:
        pass
    try:
        return "~/" + str(path.relative_to(home))
    except ValueError:
        return str(path)


def _read(path: Path) -> str:
    return path.read_bytes().decode("utf-8")


def config_needs(project_root: Path, home: "Path | None" = None
                 ) -> "tuple[list[Need], list[str]]":
    """(needs, problems) of the project's INSTALLED config: the rmx-managed settings entries,
    the marked git hooks, the search scripts (`search_hooks.render_scripts` names, where they
    are installed), the compiled table's check units and `.claude/agents/*.md`'s `mcp__rmx__`
    tools. A file that is absent names nothing; a file that cannot be read is a problem naming
    it, never skipped (task-cf2 D3)."""
    from refmatrix import hooks, search_hooks
    from refmatrix.instructions import COMPILED_REL
    project_root = Path(project_root)
    home = Path(home) if home is not None else Path.home()
    needs: "list[Need]" = []
    problems: "list[str]" = []
    sp = project_root / SETTINGS_REL
    if sp.exists():
        try:
            obj = json.loads(_read(sp))
            if not isinstance(obj, dict):
                raise ValueError("it is not a JSON object")
            needs += settings_needs(obj)
        except (OSError, ValueError) as e:
            problems.append(f"{SETTINGS_REL} cannot be read ({type(e).__name__}: {e})")
    hd = project_root / ".git" / "hooks"
    if hd.is_dir():
        for name in sorted(hooks.GENERATED_GIT_HOOKS):
            p = hd / name
            if not p.is_file():
                continue
            rel = f".git/hooks/{name}"
            try:
                text = _read(p)
            except (OSError, ValueError) as e:
                problems.append(f"{rel} cannot be read ({type(e).__name__}: {e})")
                continue
            if hooks.GIT_HOOK_MARKER_RE.search(text):
                needs += _cli_needs(text, rel, (name,))
    sdir = search_hooks.hooks_dir()
    for name in sorted(search_hooks.render_scripts()):
        p = sdir / name
        if not p.is_file():
            continue
        shown = _rel(p, project_root, home)
        try:
            text = _read(p)
        except (OSError, ValueError) as e:
            problems.append(f"{shown} cannot be read ({type(e).__name__}: {e})")
            continue
        if _shell_artifact(name, text):
            needs += _cli_needs(text, shown, (shown,))
    tp = project_root / COMPILED_REL
    if tp.exists():
        try:
            needs += table_needs(_read(tp), COMPILED_REL)
        except (OSError, ValueError) as e:
            problems.append(f"{COMPILED_REL} cannot be read ({type(e).__name__}: {e})")
    ad = project_root / ".claude" / "agents"
    if ad.is_dir():
        for p in sorted(ad.glob("*.md")):
            rel = f".claude/agents/{p.name}"
            try:
                tools = agent_ledger.definition_tools(p)
            except (OSError, ValueError) as e:
                problems.append(f"{rel} cannot be read ({type(e).__name__}: {e})")
                continue
            for t in tools:
                if t.startswith(TOOL_PREFIX):
                    needs.append(Need("tool", t, rel, (p.stem,)))
    return needs, problems


# ---- route bodies (D3b) ------------------------------------------------------------------------

def _fence(line: str) -> "tuple[str, int, str] | None":
    s = line.lstrip()
    for ch in ("`", "~"):
        if s.startswith(ch * 3):
            n = len(s) - len(s.lstrip(ch))
            return ch, n, s[n:].strip()
    return None


def _spans(line: str) -> "list[str]":
    """The inline code spans of one markdown line (a run of N backticks closed by N)."""
    out, i, n = [], 0, len(line)
    while i < n:
        if line[i] != "`":
            i += 1
            continue
        j = i
        while j < n and line[j] == "`":
            j += 1
        tick = line[i:j]
        k = line.find(tick, j)
        while k >= 0 and k + len(tick) < n and line[k + len(tick)] == "`":
            k = line.find(tick, k + len(tick) + 1)
        if k < 0:
            break
        out.append(line[j:k].strip())
        i = k + len(tick)
    return out


def body_needs(path: "Path | str", shown: "str | None" = None) -> "list[Need]":
    """The routes of one markdown body (D3b): each line of a fence whose info string is empty
    or a shell (`$ ` prompts stripped, `\\` continuations joined), and each inline code span that
    starts with `rmx `, read through `shell_calls.rmx_calls` (a bare `rmx` word only; an unquoted
    ` #` comment cut). A fence whose info string holds `example`, or in any other language, is
    not walked. Each need's `where` is `<shown>:<line>`. Raises OSError / ValueError for a file
    that cannot be read."""
    p = Path(path)
    shown = shown or str(p)
    text = _read(p)
    out: "list[Need]" = []
    fence: "tuple[str, int, bool] | None" = None
    cont, cont_at = "", 0
    for n, line in enumerate(text.splitlines(), 1):
        f = _fence(line)
        if fence is None:
            if f is not None:
                info = f[2].lower().split()
                walk = (not info or info[0] in SHELL_INFOS) and "example" not in info
                fence, cont = (f[0], f[1], walk), ""
                continue
            for span in _spans(line):
                if span.startswith("rmx "):
                    out += _cli_needs(span, f"{shown}:{n}", (), body=True)
            continue
        if f is not None and f[0] == fence[0] and f[1] >= fence[1] and not f[2]:
            fence = None
            continue
        if not fence[2]:
            continue
        s = line.strip()
        if s.startswith("$ "):
            s = s[2:]
        if not cont:
            cont_at = n
        if s.endswith("\\"):
            cont += s[:-1] + " "
            continue
        s, cont = cont + s, ""
        out += _cli_needs(s, f"{shown}:{cont_at}", (), body=True)
    return out


def installed_body_needs(project_root: Path, home: "Path | None" = None
                         ) -> "tuple[list[Need], list[str]]":
    """(needs, problems) of the installed copies a model reads (D3b): the project's agents and
    commands named by `init_agents.packaged_md`, the installed paths of the packaged layer
    (rules, skills, triggers, checks), the user-level pair and the briefing. A project's own
    file (no template) is not walked."""
    from refmatrix import init_agents, instructions
    project_root = Path(project_root)
    home = Path(home) if home is not None else Path.home()
    files: "list[Path]" = []
    for kind in ("agents", "commands"):
        d = project_root / ".claude" / kind
        files += [d / name for name in sorted(init_agents.packaged_md(kind))]
    problems: "list[str]" = []
    try:
        layers = instructions.load_layers(project_root)
        files += [project_root / pf.installed for pf in layers.packaged if pf.installs]
    except (OSError, ValueError) as e:
        problems.append(f"the packaged instruction layer cannot be read ({type(e).__name__}: "
                        f"{e})")
    files += [init_agents.user_commands_dir() / n for n in sorted(init_agents.USER_LEVEL_COMMANDS)]
    files.append(project_root / ".refmatrix" / "CLAUDE.md")
    needs: "list[Need]" = []
    seen: "set[Path]" = set()
    for p in files:
        if p in seen or not p.is_file():
            continue
        seen.add(p)
        shown = _rel(p, project_root, home)
        try:
            needs += body_needs(p, shown)
        except (OSError, ValueError) as e:
            problems.append(f"{shown} cannot be read ({type(e).__name__}: {e})")
    return needs, problems


# ---- the runtime and the mod (D2) --------------------------------------------------------------

def ask_timeout_s() -> float:
    """`ASK_TIMEOUT_ENV` when it is a positive number, else `ASK_TIMEOUT_S`."""
    try:
        v = float(os.environ.get(ASK_TIMEOUT_ENV) or "")
    except ValueError:
        return ASK_TIMEOUT_S
    return v if v > 0 else ASK_TIMEOUT_S


def hook_path_dirs(home: "Path | None" = None, path_env: "str | None" = None) -> "list[str]":
    """The directories `hooks.HOOK_ENV`'s PATH searches, in order: `$HOME/bin`,
    `$HOME/.local/bin`, then `$PATH`."""
    home = Path(home) if home is not None else Path.home()
    path_env = os.environ.get("PATH", "") if path_env is None else path_env
    return [str(home / "bin"), str(home / ".local" / "bin")] + [d for d in path_env.split(
        os.pathsep) if d]


def hook_runtime(home: "Path | None" = None, path_env: "str | None" = None
                 ) -> "Path | Unknown":
    """The `rmx` a hook runs, resolved exactly as `HOOK_ENV`'s PATH does, or Unknown when no
    `rmx` is on it."""
    dirs = hook_path_dirs(home, path_env)
    found = shutil.which("rmx", path=os.pathsep.join(dirs))
    if found is None:
        return Unknown("rmx", f"rmx is not on the hook PATH ({os.pathsep.join(dirs)})")
    return Path(found)


def _self_paths() -> "set[Path]":
    out = set()
    for p in (Path(sys.executable).parent / "rmx",
              Path(sys.argv[0]) if sys.argv and Path(sys.argv[0]).name == "rmx" else None):
        if p is None:
            continue
        try:
            out.add(p.resolve())
        except OSError:
            continue
    return out


_ASKED: "dict[str, dict | Unknown]" = {}


def runtime_manifest(path: "Path | str",
                     own: "Callable[[], dict] | None" = None) -> "dict | Unknown":
    """The manifest of the `rmx` at `path`. A path that resolves to this process's own console
    script is answered in-process by `own` (the CLI layer's `cli_manifest`); any other is asked
    (`<path> version --json --cli`, bounded by `ask_timeout_s()`, cached per path, as
    `launchctl.binary_identity` asks). An answer that is not a manifest (a release from before
    CF2 rejects `--cli`, a timeout, a binary that cannot start) is Unknown, never "fine"."""
    p = Path(path)
    try:
        is_self = own is not None and p.resolve() in _self_paths()
    except OSError:
        is_self = False
    if is_self:
        return own()
    key = str(p)
    if key in _ASKED:
        return _ASKED[key]
    limit = ask_timeout_s()
    try:
        r = subprocess.run([key, "version", "--json", "--cli"], capture_output=True, text=True,
                           timeout=limit, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        ans: "dict | Unknown" = Unknown(key, f"`version --json --cli` gave no answer within "
                                             f"{limit:g}s ({ASK_TIMEOUT_ENV})")
    except OSError as e:
        ans = Unknown(key, f"it could not start: {e}")
    else:
        ans = _parse_manifest(key, r)
    _ASKED[key] = ans
    return ans


def _parse_manifest(key: str, r: subprocess.CompletedProcess) -> "dict | Unknown":
    if r.returncode != 0:
        last = [ln for ln in (r.stderr or "").splitlines() if ln.strip()]
        why = last[-1].strip() if last else "no stderr"
        return Unknown(key, f"`version --json --cli` exited {r.returncode}: {why}; a release "
                            "from before CF2 cannot answer it")
    try:
        doc = json.loads(r.stdout)
    except ValueError as e:
        return Unknown(key, f"`version --json --cli` printed no JSON ({e})")
    if not isinstance(doc, dict) or not isinstance(doc.get("commands"), dict) \
            or "" not in doc["commands"]:
        return Unknown(key, "`version --json --cli` printed no command tree")
    return doc


def served_tools(project_root: Path) -> Served:
    """The `mcp__rmx__` tools the project's sessions are served (D2): when a settings scope
    loads the mod (`modctl.mod_configured`), the `modgen.tool_names` of that folder's
    `src/generated/verb-schema.json`, prefixed; `mod-off` when none does; `unknown` for an
    enabled marketplace install (a folder rmx does not know), a settings file that cannot be
    read, or a schema `tool_names` cannot read (never an empty set)."""
    cfg = modctl.mod_configured(Path(project_root))
    if cfg.unreadable:
        return Served("unknown", unknown=Unknown("the mod", "; ".join(cfg.unreadable)))
    if cfg.folder is None:
        if cfg.market is not None:
            return Served("unknown", unknown=Unknown(
                cfg.market, "an enabled marketplace install: rmx knows no folder for it"))
        return Served("mod-off")
    schema = cfg.folder / "src" / "generated" / "verb-schema.json"
    try:
        names = modgen.tool_names(json.loads(_read(schema)))
    except (OSError, ValueError) as e:
        return Served("unknown", folder=str(cfg.folder), unknown=Unknown(
            str(cfg.folder), f"{schema} cannot be read: {e}"))
    try:
        version = str(json.loads(_read(cfg.folder / ".claude-plugin" / "plugin.json"))
                      .get("version") or "?")
    except (OSError, ValueError, AttributeError):
        version = "?"
    return Served("served", frozenset(TOOL_PREFIX + n for n in names), str(cfg.folder),
                  version)


# ---- the judge (D2) ----------------------------------------------------------------------------

def _placeholder(word: str) -> bool:
    return any(m in word for m in PLACEHOLDER_MARKS)


class _Tree:
    """A manifest's command entries and each path's subcommand names."""

    def __init__(self, manifest: dict):
        self.cmds: "dict[str, dict]" = manifest["commands"]
        self.kids: "dict[str, set[str]]" = {}
        for path in self.cmds:
            if path:
                parent, _, name = path.rpartition(" ")
                self.kids.setdefault(parent, set()).add(name)


def _value_miss(call: str, value: str, choices, body: bool) -> bool:
    if choices is None or "$" in value or (body and _placeholder(value)):
        return False
    return value not in choices


def _resolve(words: "tuple[str, ...]", tree: _Tree, body: bool) -> "list[tuple[str, str]]":
    """[(class, call)] for each word of one `rmx` call the tree lacks, read as click reads it
    (task-cf2 D2): `--name` and `--name=value`; a short option; a cluster letter by letter, a
    letter that takes a value taking the rest of the word; the word after an option that takes
    a value is its value; `--` ends the options. A value is checked only against its option's
    choices, a positional only against a choice argument at its position (never in a body), a
    value holding `$` never. A passthrough command skips an unknown option."""
    return _walk([], list(words), tree, body)


def _walk(path: "list[str]", rest: "list[str]", tree: _Tree,
          body: bool) -> "list[tuple[str, str]]":
    key = " ".join(path)
    entry = tree.cmds[key]
    opts = entry.get("options") or {}
    args = entry.get("args") or []
    passthrough = bool(entry.get("passthrough"))
    kids = tree.kids.get(key, set())
    head = "rmx" + (" " + key if key else "")
    misses: "list[tuple[str, str]]" = []
    pos, i, dashdash = 0, 0, False
    while i < len(rest):
        w = rest[i]
        nxt = rest[i + 1] if i + 1 < len(rest) else None
        i += 1
        if not dashdash and w == "--":
            dashdash = True
            continue
        if not dashdash and w.startswith("-") and w != "-":
            if body and _placeholder(w.split("=", 1)[0]):
                continue
            form, eq, val = w.partition("=")
            if form in opts or (not w.startswith("--") and w in opts):
                if w in opts:
                    form, eq, val = w, "", ""
                o = opts[form]
                if o.get("value"):
                    if not eq:
                        if nxt is None:
                            continue
                        val, i = nxt, i + 1
                    if _value_miss(head, val, o.get("choices"), body):
                        misses.append(("cli-option", f"{head} {form}{'=' if eq else ' '}{val}"))
                continue
            if w.startswith("--"):
                if not passthrough:
                    misses.append(("cli-option", f"{head} {form}"))
                continue
            letters = w[1:]
            for j, ch in enumerate(letters):
                f = "-" + ch
                if f not in opts:
                    if not passthrough:
                        misses.append(("cli-option", f"{head} {f}"))
                    break
                if opts[f].get("value"):
                    v = letters[j + 1:].removeprefix("=")
                    if not v:
                        if nxt is None:
                            break
                        v, i = nxt, i + 1
                    if _value_miss(head, v, opts[f].get("choices"), body):
                        misses.append(("cli-option", f"{head} {f} {v}"))
                    break
            continue
        if kids and not dashdash:
            if body and _placeholder(w):
                return misses
            for name in (w.split("/") if body and "/" in w else [w]):
                if name in kids:
                    misses += _walk(path + [name], rest[i:], tree, body)
                else:
                    misses.append(("cli-command", f"{head} {name}"))
            return misses
        if not body and pos < len(args):
            if _value_miss(head, w, args[pos], body):
                misses.append(("cli-option", f"{head} {w}"))
        pos += 1
    return misses


def missing(needs: "list[Need]", manifest: dict, tools: "set[str] | frozenset[str]"
            ) -> "list[Miss]":
    """Every need `manifest` (a runtime's) or `tools` (the served `mcp__rmx__` names) lacks."""
    tree = _Tree(manifest)
    out: "list[Miss]" = []
    for n in needs:
        if n.kind == "tool":
            if n.name not in tools:
                out.append(Miss("tool-unserved", n.name, n))
            continue
        for cls, call in _resolve(n.words, tree, n.body):
            out.append(Miss(cls, call, n))
    return out


# ---- the lines ---------------------------------------------------------------------------------

def _where(n: Need) -> str:
    return ", ".join(n.events) if n.events else n.where


def _group(misses: "list[Miss]") -> "dict[tuple[str, str], list[str]]":
    """{(class, call): [where, ...]} in first-seen order, each where once."""
    out: "dict[tuple[str, str], list[str]]" = {}
    for m in misses:
        w = out.setdefault((m.cls, m.call), [])
        for part in _where(m.need).split(", "):
            if part not in w:
                w.append(part)
    return out


def cli_lines(misses: "list[Miss]", version: str, runtime: str, *,
              rejected: str = "", one_per_call: bool = True) -> "list[str]":
    """The `cli-command` / `cli-option` lines of `misses`: one per call (`--check`,
    `--apply`), or one per class listing every call (SessionStart, D4). `rejected` goes on the
    first line."""
    g = _group([m for m in misses if m.cls in ("cli-command", "cli-option")])
    items: "list[tuple[str, str]]" = [(cls, f"`{call}` ({', '.join(w)})")
                                     for (cls, call), w in g.items()]
    out: "list[str]" = []
    if one_per_call:
        groups = [(cls, [it]) for cls, it in items]
    else:
        groups = [(cls, [it for c, it in items if c == cls])
                  for cls in ("cli-command", "cli-option") if any(c == cls for c, _ in items)]
    for cls, its in groups:
        out.append(CAPABILITY_LINES[cls].format(version=version, runtime=runtime,
                                                calls="; ".join(its),
                                                rejected=rejected if not out else ""))
    return out


def tool_lines(misses: "list[Miss]", served: Served) -> "list[str]":
    g: "dict[str, list[str]]" = {}
    for m in misses:
        if m.cls == "tool-unserved":
            g.setdefault(m.need.events[0] if m.need.events else m.need.where, []).append(m.call)
    return [CAPABILITY_LINES["tool-unserved"].format(
        agents=agent, tools=", ".join(dict.fromkeys(tools)), mod=served.folder,
        version=served.version) for agent, tools in g.items()]


def mod_off_line(tool_needs: "list[Need]") -> str:
    agents = list(dict.fromkeys(n.events[0] if n.events else n.where for n in tool_needs))
    return CAPABILITY_LINES["mod-off"].format(n=len(agents), agents=", ".join(agents))


def unknown_line(u: Unknown) -> str:
    return CAPABILITY_LINES["runtime-unknown"].format(runtime=u.runtime, reason=u.reason)


@dataclass
class Leg:
    """`runtime_leg`'s answer: `ok`, the miss lines (each a `CAPABILITY_LINES` line), the
    problem lines (inputs that could not be read) and one summary line."""
    ok: bool
    lines: "list[str]"
    problems: "list[str]"
    summary: str
    misses: "list[Miss]"


def runtime_leg(project_root: Path, *, own: "Callable[[], dict] | None" = None,
                home: "Path | None" = None, path_env: "str | None" = None,
                bodies: bool = True) -> Leg:
    """`install-hooks --check`'s runtime leg (D3) and `--apply`'s lines: the installed config
    (and, with `bodies`, the route bodies, D3b) against the hook runtime's manifest and the
    served tools. Any miss fails it; an unknown runtime or mod fails it closed (Q-c); an input it
    cannot read is named and fails it."""
    project_root = Path(project_root)
    needs, problems = config_needs(project_root, home)
    if bodies:
        b, bp = installed_body_needs(project_root, home)
        needs += b
        problems += bp
    cli = [n for n in needs if n.kind == "cli"]
    tool = [n for n in needs if n.kind == "tool"]
    lines: "list[str]" = []
    misses: "list[Miss]" = []
    rt = hook_runtime(home, path_env)
    man = rt if isinstance(rt, Unknown) else runtime_manifest(rt, own)
    if isinstance(man, Unknown):
        lines.append(unknown_line(man))
        summary = f"runtime: {man.runtime} unknown; {len(cli)} rmx call(s) unchecked"
    else:
        m = missing(cli, man, set())
        misses += m
        lines += cli_lines(m, str(man.get("version") or "?"), str(rt))
        summary = (f"runtime: rmx {man.get('version')} at {rt}: {len(cli) - len(m)} of "
                   f"{len(cli)} rmx call(s) served")
    if tool:
        served = served_tools(project_root)
        if served.state == "mod-off":
            lines.append(mod_off_line(tool))
        elif served.state == "unknown" and served.unknown is not None:
            lines.append(unknown_line(served.unknown))
        else:
            m = missing(tool, {"commands": {"": {}}}, served.tools)
            misses += m
            lines += tool_lines(m, served)
            summary += (f"; {len({n.name for n in tool})} mcp__rmx__ tool(s) named, the mod at "
                        f"{served.folder} serves {len({n.name for n in tool} & served.tools)}")
    plines = [f"  unreadable {p}" for p in problems]
    return Leg(not lines and not problems, lines, plines, summary, misses)


# ---- SessionStart (D4) -------------------------------------------------------------------------

def session_reporter(project_root: Path, *, manifest: dict, runtime: str):
    """The SessionStart capability report (D4), as the callback `instructions.failure_report`
    takes: `(new skew rows, the state's capability_said) -> (lines, capability_said,
    problems)`. The hook runtime is this process, so its own `manifest` judges the project's
    installed config (`config_needs`; bodies are not walked) and `served_tools`. Each miss set
    is said once per change of the runtime's version or of the set (`capability_said`), and
    again with the calls rejected since when new `skew` rows arrive; with no miss, new rows are
    one usage-error line."""
    from refmatrix.instructions import usage_error_line

    def report(skew_rows: "list[dict]", said) -> "tuple[list[str], dict, list[str]]":
        version = str(manifest.get("version") or "?")
        try:
            needs, problems = config_needs(Path(project_root))
        except (OSError, ValueError) as e:
            return ([usage_error_line(skew_rows, version)] if skew_rows else [], said or {},
                    [f"the capability check could not read the config ({type(e).__name__}: "
                     f"{e})"])
        cli = [n for n in needs if n.kind == "cli"]
        tool = [n for n in needs if n.kind == "tool"]
        misses = missing(cli, manifest, set())
        extra: "list[str]" = []
        extra_keys: "list[str]" = []
        if tool:
            served = served_tools(Path(project_root))
            if served.state == "mod-off":
                extra.append(mod_off_line(tool))
                extra_keys.append("mod-off")
            elif served.state == "unknown" and served.unknown is not None:
                extra.append(unknown_line(served.unknown))
                extra_keys.append(f"runtime-unknown:{served.unknown.runtime}")
            else:
                tm = missing(tool, {"commands": {"": {}}}, served.tools)
                misses += tm
                extra += tool_lines(tm, served)
        key = {"runtime": version,
               "misses": sorted({f"{m.cls}:{m.call}" for m in misses} | set(extra_keys))}
        clines = cli_lines(misses, version, runtime, rejected=_rejected(skew_rows),
                           one_per_call=False)
        lines: "list[str]" = []
        if key != said:
            lines = clines + extra
        elif skew_rows and clines:
            lines = clines
        if skew_rows and not clines:
            lines.append(usage_error_line(skew_rows, version))
        return lines, key, problems

    return report


def _rejected(rows: "list[dict]") -> str:
    if not rows:
        return ""
    from refmatrix.instructions import _row_ts
    n = len(rows)
    return (f"; {n} call{'' if n == 1 else 's'} rejected since {_row_ts(rows[0])}, newest "
            f"{_row_ts(rows[-1])}")
