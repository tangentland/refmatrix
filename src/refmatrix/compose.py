"""Composition: one engine renders a project's agents, commands, packs and overlay skills
(task-H1.c D1, D3-D6; ADR-0007 #composition #roster #composition-rules).

task-H1.c1 (plan-32, 2026-11-26). Before this module `rmx init` copied every packaged agent and
command through a loop of its own (`init_agents`), `install-hooks --apply` installed neither,
and `--check` printed their drift without failing (task-I1.b1 #agents-leg); a project's overlay
reached its agent only through one sentence in the core asking the agent to read
`.claude/agents/<role>.local.md`. Now a project RECORDS its composition in
`.claude/rmx-hooks.json` beside the generator flags (D1):

    {"roster":    "all" | {"agents": [...], "commands": [...]},
     "stacks":    {"include": [], "exclude": [], "detected": {...}, "unmatched": [".x"]},
     "practices": ["tdd"]}

and `render` turns that record into every file the project holds: each rostered agent is its
core plus ONE generated `skills:` line (D3: the active practice's skills bound to the role, the
template skills whose SubagentStart bind names it, the cells of the selected stacks, the local
skills bound to it, `<role>-local`), each rostered command its core, the selected packs' rule
halves and the rostered roles' cells, the overlay of each rostered role as the skill
`<role>-local` (D4), and the compiled instruction file. `rmx init` and `install-hooks --apply`
both write it (`hooks.install`), and `--check` compares every file with it (`check`).

`roster` is the switch (L271): a project with none renders and checks exactly as I1.b1 left it
(the nine consumers until their H1.f window). The project's own lines (`roster`,
`stacks.include`, `stacks.exclude`, `practices`) are edited in the file and kept by every
`--apply`; `stacks.detected` and `stacks.unmatched` are rewritten by it. How `all` is recorded
(RED's trap T4, the lead's L281 ruling leaves it to GREEN): as the string `"all"`, so a packaged
agent added in a later release joins every project that chose `all`, and `rmx init` and
`--apply --roster all` write the same bytes (AC-10).

Refusals (ComposeRefused, nothing written): an unknown roster name, stack pin or practice; a
flags file that is not JSON; a preload list over PRELOAD_BUDGET_BYTES (D5) or a cell over
CELL_MAX_BYTES; a local file named like a pack the render did not write (D6). Nothing here calls
the daemon or opens the store.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path

FLAGS_REL = ".claude/rmx-hooks.json"
ROSTER_ALL = "all"
ROSTER_NONE = "none"
# D10 (c3): `practices` absent in a composed project is ["tdd"]; `rmx init` records it.
DEFAULT_PRACTICES = ("tdd",)
# D5: the 25k-token window at bug-318's 2.0 B per token. The knob is RED's name (trap T2).
PRELOAD_BUDGET_BYTES = 50_000
PRELOAD_BUDGET_ENV = "RMX_PRELOAD_BUDGET_BYTES"
CELL_MAX_BYTES = 6_000
# A preloaded skill body over this is printed: its tail may not survive compaction (D5).
BODY_NOTE_BYTES = 10_000
OVERLAY_SUFFIX = ".local.md"
# The generated overlay skill carries this frontmatter key: it tells a skill the render wrote
# (rewritten, and removed with its overlay) from a hand-written `<role>-local` (refused, D6).
OVERLAY_KEY = "generated-from"
# task-H1.c3 D11: the project file that holds the stance's second copy, between its markers
CLAUDE_MD = "CLAUDE.md"
D6_FIX = "add the stack to the template"
DESC_MAX = 120


class ComposeAtHome(Exception):
    """A composition asked for in the user's home directory (the global-root fallback), refused
    (bsd-h1c1 r1 M4, L332). Its own class so `rmx init` can name itself rather than the
    `--roster` the user never typed (c-M2, L334); `install-hooks` reports it as a refusal."""

    def __init__(self, where: Path):
        self.where = where
        super().__init__(f"--roster: {where} is not a project (no project .refmatrix/ here; the "
                         "global store's directory is the user's home). Run it in a project "
                         "after `rmx init`; a composition never writes ~/.claude/agents or "
                         "~/.claude/commands")


class ComposeRefused(Exception):
    """The composition was refused; nothing was written. `problems` are one-line causes, each
    naming the file or the name at fault. `message(command)` is the refusal as the command the
    user typed says it (bsd-h1c2 confirm MEH: `rmx init` printed `rmx install-hooks:`)."""

    def __init__(self, problems: "list[str]"):
        self.problems = list(problems)
        super().__init__(self.message("rmx install-hooks"))

    def message(self, command: str) -> str:
        lines = [f"{command}: refused {len(self.problems)} composition problem(s); "
                 "nothing was written:"]
        return "\n".join(lines + [f"  {p}" for p in self.problems])


# ---- what the package ships ------------------------------------------------------------------

def packaged_names() -> "tuple[list[str], list[str]]":
    """(agent names, command names) the package ships, file stems, sorted."""
    from refmatrix import init_agents
    return ([n[:-3] for n in init_agents.packaged_md("agents")],
            [n[:-3] for n in init_agents.packaged_md("commands")])


def known_practices() -> "list[str]":
    """The practice packs the package ships (L281 T1; no name is special): one place decides,
    `practices.packaged_names` (task-H1.c3: a pack directory holding files)."""
    from refmatrix import practices
    return practices.packaged_names()


def known_stacks(packaged=None) -> "set[str]":
    """Every stack a packaged pack file names (a rule half or a cell)."""
    from refmatrix import instructions
    packaged = instructions.packaged_files() if packaged is None else packaged
    return {s for pf in packaged if pf.installs
            for s in [instructions.pack_stack(pf.rel)] if s is not None}


# ---- the record ------------------------------------------------------------------------------

def read_record(project_root: Path) -> "dict | None":
    """The flags file as a dict; None when it is absent. A file that is not a JSON object is
    refused, naming it: guessing would drop the project's own lines."""
    fp = Path(project_root) / FLAGS_REL
    if not fp.exists():
        return None
    try:
        data = json.loads(fp.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError) as e:
        raise ComposeRefused([f"{fp}: cannot read it as JSON ({type(e).__name__}: "
                              f"{' '.join(str(e).split())}); fix or remove the file"]) from e
    if not isinstance(data, dict):
        raise ComposeRefused([f"{fp}: not a JSON object"])
    return data


def parse_roster_arg(arg: str) -> object:
    """The recorded form of `--roster all|none|<names>`. A comma-separated name that is both an
    agent and a command selects both (L281 T3). An unknown name is refused."""
    v = (arg or "").strip()
    if v == ROSTER_ALL:
        return ROSTER_ALL
    if v == ROSTER_NONE:
        return {"agents": [], "commands": []}
    names = [n.strip() for n in v.split(",") if n.strip()]
    agents, commands = packaged_names()
    unknown = [n for n in names if n not in agents and n not in commands]
    if unknown:
        raise ComposeRefused([f"--roster: unknown name(s) {', '.join(unknown)}: not a packaged "
                              f"agent or command (agents: {', '.join(agents)}; commands: "
                              f"{', '.join(commands)})"])
    return {"agents": sorted({n for n in names if n in agents}),
            "commands": sorted({n for n in names if n in commands})}


def _roster_names(value, problems: "list[str]") -> "tuple[list[str], list[str]]":
    agents, commands = packaged_names()
    if value == ROSTER_ALL:
        return list(agents), list(commands)
    if value == ROSTER_NONE:
        return [], []
    if isinstance(value, list):
        if not all(isinstance(n, str) for n in value):
            problems.append(f"{FLAGS_REL}: `roster` list holds a non-string")
            return [], []
        bad = [n for n in value if n not in agents and n not in commands]
        if bad:
            problems.append(f"{FLAGS_REL}: `roster` names unknown agent or command(s) "
                            f"{', '.join(bad)}")
        return ([n for n in agents if n in value], [n for n in commands if n in value])
    if isinstance(value, dict):
        extra = sorted(set(value) - {"agents", "commands"})
        if extra:
            problems.append(f"{FLAGS_REL}: `roster` has unknown key(s) {', '.join(extra)} "
                            "(agents, commands)")
        out = []
        for key, known in (("agents", agents), ("commands", commands)):
            names = value.get(key) or []
            if not (isinstance(names, list) and all(isinstance(n, str) for n in names)):
                problems.append(f"{FLAGS_REL}: `roster.{key}` must be a list of names")
                out.append([])
                continue
            bad = [n for n in names if n not in known]
            if bad:
                problems.append(f"{FLAGS_REL}: `roster.{key}` names unknown {key[:-1]}(s) "
                                f"{', '.join(bad)}")
            out.append([n for n in known if n in names])
        return out[0], out[1]
    problems.append(f"{FLAGS_REL}: `roster` must be \"all\", \"none\", a list of names or "
                    "{\"agents\": [...], \"commands\": [...]}")
    return [], []


@dataclass
class Composition:
    """A composed project's recorded choices, validated. `roster` is the value as recorded
    (kept byte for byte on `--apply`)."""
    roster: object
    agents: "list[str]"
    commands: "list[str]"
    include: "list[str]"
    exclude: "list[str]"
    practices: "list[str]"
    record: dict
    recorded_detected: dict = field(default_factory=dict)


def _name_list(v, where: str, problems: "list[str]") -> "list[str]":
    if v is None:
        return []
    if not (isinstance(v, list) and all(isinstance(x, str) and x for x in v)):
        problems.append(f"{FLAGS_REL}: `{where}` must be a list of names")
        return []
    return list(v)


def load(project_root: "Path | str", roster_arg: "str | None" = None) -> "Composition | None":
    """The project's composition, or None when no roster is recorded and none is given (the
    project is not composed: I1.b1's render). Every unknown name is refused together."""
    project_root = Path(project_root)
    rec = read_record(project_root) or {}
    roster = parse_roster_arg(roster_arg) if roster_arg is not None else rec.get("roster")
    if roster is None:
        return None
    refuse_user_level(project_root)
    problems: "list[str]" = []
    agents, commands = _roster_names(roster, problems)
    stacks = rec.get("stacks")
    if stacks is None:
        stacks = {}
    if not isinstance(stacks, dict):
        problems.append(f"{FLAGS_REL}: `stacks` must be a map")
        stacks = {}
    include = _name_list(stacks.get("include"), "stacks.include", problems)
    exclude = _name_list(stacks.get("exclude"), "stacks.exclude", problems)
    known = known_stacks()
    for key, names in (("include", include), ("exclude", exclude)):
        bad = [n for n in names if n not in known]
        if bad:
            problems.append(f"{FLAGS_REL}: `stacks.{key}` names unknown stack(s) "
                            f"{', '.join(bad)} (known: {', '.join(sorted(known)) or 'none'})")
    practices = rec.get("practices")
    # D10: absent is ["tdd"], where the release ships it (a release built with no practice pack
    # files has no default to select; a recorded name it lacks is still refused below)
    practices = ([p for p in DEFAULT_PRACTICES if p in known_practices()] if practices is None
                 else _name_list(practices, "practices", problems))
    # task-H1.c3 D9/D10: a name is a packaged pack or a local one (`.claude/practices/<name>/`);
    # a local pack named like a packaged one is refused
    from refmatrix import practices as practices_mod
    problems += practices_mod.selection_problems(Path(project_root), practices)
    if problems:
        raise ComposeRefused(problems)
    det = stacks.get("detected")
    return Composition(roster=roster, agents=agents, commands=commands, include=include,
                       exclude=exclude, practices=practices, record=rec,
                       recorded_detected=det if isinstance(det, dict) else {})


def refuse_user_level(project_root: Path) -> None:
    """bsd-h1c1 r1 M4 (L332): with no project store `rmx` falls back to the global root, whose
    project dir is the user's home, so a composition there would write every agent and command
    into `~/.claude/agents` and `~/.claude/commands`, at user level for every project. A
    composition never runs there: refused, naming the directory."""
    from refmatrix import taxonomy
    here = Path(project_root).resolve()
    homes = {Path.home().resolve(), taxonomy.user_home().resolve().parent}
    if here in homes:
        raise ComposeAtHome(here)


def init_roster(project_root: Path, *, agents: bool) -> "str | None":
    """What `rmx init` records: `all` (or `none` under `--no-agents`) in a project with no
    flags file (D1, AC-10); None (keep what is recorded) in one that has a flags file."""
    if (Path(project_root) / FLAGS_REL).exists():
        return None
    return ROSTER_ALL if agents else ROSTER_NONE


def record_keys(comp: Composition, detection) -> dict:
    """The three D1 keys `--apply` writes: the project's lines as recorded, the detection
    rewritten."""
    return {"roster": comp.roster,
            "stacks": {"include": list(comp.include), "exclude": list(comp.exclude),
                       "detected": detection.detected, "unmatched": detection.unmatched},
            "practices": list(comp.practices)}


# ---- the render ------------------------------------------------------------------------------

def preload_budget() -> int:
    raw = os.environ.get(PRELOAD_BUDGET_ENV)
    if raw is None or not raw.strip():
        return PRELOAD_BUDGET_BYTES
    try:
        v = int(raw)
    except ValueError as e:
        raise ComposeRefused([f"{PRELOAD_BUDGET_ENV}={raw!r} is not a number of bytes"]) from e
    if v <= 0:
        raise ComposeRefused([f"{PRELOAD_BUDGET_ENV}={raw!r} must be above 0"])
    return v


def overlay_path(role: str) -> str:
    return f".claude/agents/{role}{OVERLAY_SUFFIX}"


def overlay_skill_path(role: str) -> str:
    return f".claude/skills/{role}-local/SKILL.md"


def overlay_skill(role: str, overlay_text: str) -> bytes:
    """`.claude/skills/<role>-local/SKILL.md` rendered from the overlay (D4): generated
    frontmatter (a description of at most DESC_MAX characters that says to edit the overlay)
    and the overlay's body, its own frontmatter dropped."""
    body = overlay_text
    if body.startswith("---\n"):
        head, sep, rest = body[4:].partition("\n---\n")
        if sep:
            body = rest
    desc = f"Project overlay for {role}, preloaded (generated: edit the overlay, not this file)."
    if len(desc) > DESC_MAX:
        desc = "Project overlay, preloaded (generated: edit the overlay, not this file)."
    head = (f"---\nname: {role}-local\ndescription: \"{desc}\"\n"
            f"{OVERLAY_KEY}: {overlay_path(role)}\n---\n\n")
    return (head + body.strip("\n") + "\n").encode("utf-8")


def is_generated_overlay(data: bytes) -> bool:
    text = data.decode("utf-8", errors="replace")
    if not text.startswith("---\n"):
        return False
    head = text[4:].partition("\n---\n")[0]
    return any(ln.startswith(f"{OVERLAY_KEY}: .claude/agents/") for ln in head.splitlines())


def preload_fallback(names: "list[str]") -> str:
    """The one line that tells an agent to read each preloaded skill whose body it lacks
    (bug-642, 2026-12-07): Claude Code 2.1.337 gives a named teammate none of its definition's
    `skills:` bodies, while a plain subagent gets them all. Rendered from the same list as the
    `skills:` line, so the two cannot drift."""
    listed = ", ".join(f"`{n}`" for n in names)
    return ("If the body of any of these skills is not in your context, read "
            "`.claude/skills/<name>/SKILL.md` for each before your first other action: "
            f"{listed}.")


def with_skills(core: str, names: "list[str]", name: str = "?") -> str:
    """The core plus ONE `skills:` flow-list line before its frontmatter closes (D3), and, at
    the core's preloads marker, the fallback naming each of those skills (bug-642). No skill,
    no line and no fallback: the core byte for byte. A core that already has a `skills:` line
    is refused, and so is a core with skills to preload and no marker: its agent would get a
    list a teammate cannot read (`tests/test_hooks.py` `test_core_preamble` holds every packaged
    core to one marker)."""
    from refmatrix.instructions import PRELOADS_BEGIN, PRELOADS_END, PRELOADS_MARKER
    if not names:
        return core
    lines = core.splitlines(keepends=True)
    if not lines or lines[0].rstrip("\n") != "---":
        raise ComposeRefused(["an agent core has no frontmatter to carry its `skills:` line"])
    close = next((i for i in range(1, len(lines)) if lines[i].rstrip("\n") == "---"), None)
    if close is None:
        raise ComposeRefused(["an agent core's frontmatter is not closed"])
    # bsd-h1c1 r1 M5 (L332): a core that already carries `skills:` would get a second key, and
    # skills_line reads the last one, so --check would class the file generated. Refused.
    if any(ln.startswith("skills:") for ln in lines[1:close]):
        raise ComposeRefused([f"an agent core already has a `skills:` line (`{name}`); a core "
                              "carries none, the render writes it (task-H1.b D7)"])
    if PRELOADS_MARKER not in core:
        raise ComposeRefused([f"an agent core has no `{PRELOADS_MARKER}` marker (`{name}`): the "
                              f"render cannot name its preloaded skills ({', '.join(names)}) for "
                              "an agent that gets none of their bodies (bug-642)"])
    text = "".join(lines[:close] + [f"skills: [{', '.join(names)}]\n"] + lines[close:])
    return text.replace(PRELOADS_MARKER,
                        f"{PRELOADS_BEGIN}\n{preload_fallback(names)}\n{PRELOADS_END}", 1)


def skills_line(text: str) -> "list[str] | None":
    """The `skills:` list of an installed agent's frontmatter, or None when it has none or it
    cannot be read as a list."""
    import yaml
    if not text.startswith("---\n"):
        return None
    head = text[4:].partition("\n---\n")[0]
    try:
        fm = yaml.safe_load(head)
    except yaml.YAMLError:
        return None
    v = fm.get("skills") if isinstance(fm, dict) else None
    return [str(x) for x in v] if isinstance(v, list) else None


def _id_line(text: str) -> "str | None":
    if not text.startswith("---\n"):
        return None
    for ln in text[4:].partition("\n---\n")[0].splitlines():
        if ln.startswith("id:"):
            return ln
    return None


def keep_id(rendered: str, installed: str) -> str:
    """`rendered` with the installed copy's frontmatter `id:` line: a project's GMD id is its
    own (task-H1.a AC-2), so re-rendering an out-of-sync list never resets it."""
    a, b = _id_line(rendered), _id_line(installed)
    if a is None or b is None or a == b:
        return rendered
    return rendered.replace(a + "\n", b + "\n", 1)


# ---- task-H1.c2: the four classes and the one way to replace (D7, D8) --------------------------

CURRENT, OUT_OF_SYNC, STALE, LOCAL_EDIT = "current", "out of sync", "stale", "local edit"
# the classes `standing` returns
CLASSES = (CURRENT, OUT_OF_SYNC, STALE, LOCAL_EDIT)
# every class a user-level `--check` line can print (`user_level_lines`): the two it reads before
# classing, and D8's. The hint-following test runs one case per entry in a composed and an
# uncomposed project, so a class added here without a case fails it (bsd-h1c2 confirm-2, the
# PATTERN hint-route-not-followed: its hand list covered 2 of the 4 printed classes)
NOT_INSTALLED, UNREADABLE = "not installed", "unreadable"
USER_LEVEL_CLASSES = (NOT_INSTALLED, UNREADABLE) + CLASSES
# the writer kinds D8 classes by release rows: agents and commands of a composed project, and
# the packaged rules and skills of every project
VERSIONED = ("agent", "command", "packaged")

# ---- H1.c3 AC-40 (bug-414): every line of the install path that names a route ----------------
#
# PATTERN hint-route-not-followed (#class-fix): a printed remedy is a claim, so a test follows
# it. Every line `install-hooks --check` / `--apply` prints that names an `rmx` command is a
# class here, (template, the project kinds it prints in), printed only through `install_line`:
# `tests/test_composition.py::test_every_install_hint_works` plants each class in each kind and
# follows its route literally until the line turns current, and the census ratchet
# (`tests/test_hooks_reproducible.py::test_hint_census_ratchet`) fails a hint printed anywhere
# else. The `user-level` classes take their route from `USER_ROUTES` and are followed by
# `tests/test_install_commands_user_level.py::test_every_user_level_hint_works`.
_BOTH, _COMPOSED, _UNCOMPOSED = ("uncomposed", "composed"), ("composed",), ("uncomposed",)
INSTALL_LINES: "dict[str, tuple[str, tuple[str, ...]]]" = {
    # the wholly generated files: the compiled table and the prefilter sidecar
    "generated-missing": ("  missing   {rel}: run `rmx install-hooks --apply` to write it", _BOTH),
    "generated-drift": ("  drift     {rel} is out of sync with its units: run "
                        "`rmx install-hooks --apply`", _BOTH),
    "sidecar-stale": ("  drift     {rel}: no unit delivers on a tool event, so it is stale: run "
                      "`rmx install-hooks --apply`", _BOTH),
    # a project's copy of a packaged rule or skill, agent or command, by D8 class
    "out-of-sync": ("  out of sync {rel}: {what}: run `rmx install-hooks --apply`{dropped}", _BOTH),
    "stale": ("  stale     {rel} {versions}: an older release's copy; `rmx install-hooks --apply` "
              "replaces it", _BOTH),
    "local-edit": ("  local edit {rel}: it equals no released version of its template ({want}); "
                   "`rmx install-hooks --apply --force` backs it up, then replaces it (a "
                   "project's own change goes in a unit of its own):", _BOTH),
    # a composed project
    "detected-out-of-sync": ("  out of sync stacks.detected: recorded {have}; detected now "
                             "{want}: run `rmx install-hooks --apply`", _COMPOSED),
    "file-missing": ("  missing   {rel}: run `rmx install-hooks --apply`", _COMPOSED),
    "overlay-out-of-sync": ("  out of sync {rel}: not the render of {overlay} (edit the overlay, "
                            "then run `rmx install-hooks --apply`)", _COMPOSED),
    # H1.c3 AC-40: a hand-written file at an overlay skill's path printed the line above, and
    # `--apply` keeps a file that is not the generated skill (D8), so the route left it
    "overlay-local-edit": ("  local edit {rel}: not the generated skill of {overlay}; `rmx "
                           "install-hooks --apply --force` backs it up, then writes the render "
                           "(put the text in {overlay})", _COMPOSED),
    "orphan-stale": ("  out of sync {rel}: {why}; `rmx install-hooks --apply` removes it",
                     _COMPOSED),
    "orphan-edited": ("  out of sync {rel}: {why}; edited: `rmx install-hooks --apply --force` "
                      "removes it", _COMPOSED),
    # a project that is not composed: `roster-none` is `--apply`'s line, the rest `--check`'s
    "roster-none": ("roster: none recorded in {flags}; agents and commands are not composed "
                    "(`rmx install-hooks --apply --roster all` composes them)", _UNCOMPOSED),
    "roster-none-check": ("  roster    none recorded in {flags}: agents and commands are not "
                          "composed (`rmx install-hooks --apply --roster all` composes them)",
                          _UNCOMPOSED),
    "packaged-missing": ("  missing   {rel}: a packaged file; run `rmx install-hooks --apply`",
                         _UNCOMPOSED),
    "core-drift": ("  drift     {rel} differs from its template (an uncomposed project: printed, "
                   "not failed; `rmx init --force` backs it up, then replaces it):", _UNCOMPOSED),
    "no-flags": ("no {rel} — run `rmx install-hooks --apply` (this records the generator flags "
                 "--check needs)", _UNCOMPOSED),
    # bug-740 (L625): a root CLAUDE.md that still imports the primer, which Claude Code read
    # before the SessionStart regen rewrote it (sent twice); `--force`, since a plain `--apply`
    # skips the settings write that carries the entry replacing it (`hooks._remove_primer_import`)
    "primer-import": ("  drift     {rel} imports `@.refmatrix/PRIMER.md`: the primer reaches a "
                      "session through the SessionStart hook (bug-740); `rmx install-hooks "
                      "--apply --force` backs it up, then removes the line", _BOTH),
    # `rmx init` in a home directory that is no project (bsd-h1c1 c-M2, L334): refused, naming
    # the route to user-level hooks (`cli/ingest_cmds.py` `init`, after 29.5's move). H1.c3
    # AC-40: it said the route "installs the user-level hooks"; user scope never merges into
    # the user's settings by itself (`hooks._install_claude_hooks` prints the block), with or
    # without `--apply`
    "init-at-home": ("rmx init: {where} is the user's home directory, not a project: rmx init "
                     "composes a project's agents and commands and never writes them into "
                     "~/.claude/agents or ~/.claude/commands. Run rmx init in a project "
                     "directory; `rmx install-hooks --scope user` prints the user-level hook "
                     "block to merge into ~/.claude/settings.json", ("home",)),
    # the user-level pair, printed (never failed) in both kinds, the route by kind
    "user-not-installed": ("  not installed {rel} (user-level; {route} installs it)",
                           ("user-level",)),
    "user-out-of-sync": ("  out of sync {rel}: {what}: {route} rewrites it{dropped} (user-level: "
                         "printed, not failed)", ("user-level",)),
    "user-stale": ("  stale     {rel} {versions}: an older release's copy; {route} backs it up "
                   "and replaces it (user-level: printed, not failed)", ("user-level",)),
    "user-local-edit": ("  local edit {rel}: it equals no released version of its template "
                        "({want}); {route} backs it up, then replaces it (a project's own change "
                        "goes in a unit of its own) (user-level: printed, not failed):",
                        ("user-level",)),
}
INSTALL_CLASSES = tuple(INSTALL_LINES)
# (composed, force): the commands that write the user-level pair (bsd-h1c2 confirm B3 and
# confirm-2): a composed project's `install-hooks --apply` and `rmx init` both do; an uncomposed
# project's `install-hooks` writes no command, so `rmx init` is the one route there
USER_ROUTES: "dict[tuple[bool, bool], str]" = {
    (True, False): "`rmx install-hooks --apply` or `rmx init`",
    (True, True): "`rmx install-hooks --apply --force` or `rmx init --force`",
    (False, False): "`rmx init`",
    (False, True): "`rmx init --force`",
}


def install_line(cls: str, **fields: str) -> str:
    """The line of install-path class `cls` (INSTALL_LINES), its fields filled."""
    return INSTALL_LINES[cls][0].format(**fields)


def adopt(rendered: str, installed: str) -> str:
    """`rendered` as THIS copy's render: the project's own `id:` kept (task-H1.a AC-2, bug-387),
    and the copy's stamp kept when it names the same source (`installed_from` records the
    release that wrote the copy; a later release that ships the same body does not rewrite
    it, so no consumer's tree changes at a release that did not change its file)."""
    from refmatrix import instructions
    out = keep_id(rendered, installed)
    have, want = instructions.stamp_of(installed), instructions.stamp_of(out)
    if have and want and have != want and have.rpartition("+")[2] == want.rpartition("+")[2]:
        out = out.replace(f'{instructions.STAMP_KEY}: "{want}"',
                          f'{instructions.STAMP_KEY}: "{have}"', 1)
    return out


@dataclass
class Standing:
    """An installed copy against its render (task-H1.c D8). `cls` is CURRENT, OUT_OF_SYNC (the
    source is current, a generated part differs), STALE (the source equals an older
    VERSIONS.json row: `have` -> `want`, `major` when the pending version is a higher major) or
    LOCAL_EDIT (it equals no row). `dropped` names the `skills:` entries a rewrite of an
    out-of-sync agent drops (bsd-h1c1 r1 S2, L332 (3))."""
    cls: str
    want: "str | None" = None
    have: "str | None" = None
    major: bool = False
    dropped: "list[str]" = field(default_factory=list)

    def versions(self) -> str:
        # bsd-h1c2 r1 S2: an earlier body released at the version the template still has
        have = f"{self.have} (an earlier body)" if self.have == self.want else self.have
        return f"{have} -> {self.want}" + (" (pending major)" if self.major else "")


class Versions:
    """The release rows of the package this process imports (`instructions.versions_table`)
    and the template file each installed path comes from."""

    def __init__(self):
        from refmatrix import instructions
        self.files = instructions.versions_table()
        self.by_installed = {pf.installed: pf.rel for pf in instructions.packaged_files()
                             if pf.installs}

    def source(self, rel: str) -> "str | None":
        parts = rel.split("/")
        if len(parts) == 3 and parts[0] == ".claude" and parts[1] in ("agents", "commands"):
            return f"{parts[1]}/{parts[2]}"
        if rel.startswith("~/.claude/commands/"):
            return f"commands/{rel.rsplit('/', 1)[1]}"
        return self.by_installed.get(rel)

    def rows(self, source: "str | None") -> "list[dict]":
        rows = self.files.get(source) if source else None
        return rows if isinstance(rows, list) else []


def standing(installed: str, want: str, rows: "list[dict]") -> Standing:
    """The class of an installed copy whose render (already `adopt`ed) is `want`, by the
    release rows of its template (task-H1.c D8). The ONE classifier: `decide` (the writer and
    its preflight), `--check` and the orphan sweep all call it."""
    from refmatrix import instructions
    wv = instructions.file_version(want)
    if installed == want:
        return Standing(CURRENT, want=wv)
    have_sha = instructions.source_sha(installed)
    if have_sha == instructions.source_sha(want):
        dropped = [n for n in (skills_line(installed) or [])
                   if n not in (skills_line(want) or [])]
        return Standing(OUT_OF_SYNC, want=wv, dropped=dropped)
    for row in rows:
        if isinstance(row, dict) and row.get("sha") == have_sha:
            hv = str(row.get("version"))
            hk, wk = instructions.version_key(hv), instructions.version_key(wv)
            # a 0.x row is a body released before the file carried a version (0.0.0): no
            # contract is pending in moving it to 1.0.0, so only a 1.x-or-later copy is
            # `pending major`
            return Standing(STALE, want=wv, have=hv,
                            major=bool(hk and wk and hk[0] >= 1 and wk[0] > hk[0]))
    return Standing(LOCAL_EDIT, want=wv)


def _bind_hint(role: str, names: "list[str] | None" = None, *, composed: bool = True) -> str:
    """How to keep a dropped preload (bsd-h1c2 confirm MEH). In an uncomposed project the
    `skills:` line is hand-written: re-adding it from the backup is the route (a copy that
    differs from its core only in `id:` and `skills:` stays current). In a composed one the
    render writes the line from SubagentStart binds: a project skill under `.claude/skills/`
    binds itself; a packaged skill is never edited in place (that is a local edit), so the route
    is a project skill of the project's own that binds to the role."""
    if not composed:
        return ("an uncomposed project's preloads are hand-written: re-add the line from the "
                "backup (a copy that differs from its core only in `id:` and `skills:` stays "
                "current)")
    packaged = _packaged_skill_names()
    own = [n for n in names or [] if n not in packaged]
    shipped = [n for n in names or [] if n in packaged]
    parts = []
    if own or not names:
        parts.append(f"bind {', '.join(own) or 'each'} in its .claude/skills/<name>/SKILL.md "
                     f"(`unit:` with a SubagentStart bind, `who: agent:{role}`) to keep it "
                     "preloaded")
    if shipped:
        parts.append(f"{', '.join(shipped)} ship with refmatrix and are never edited in place: "
                     f"keep a project skill of your own under .claude/skills/ that binds to "
                     f"agent:{role}")
    return "; ".join(parts)


def _drop_hint(rel: str, names: "list[str]", kind: str) -> str:
    """How to keep the `skills:` entries `names` that a rewrite of `rel` drops, by the kind of
    copy: the ONE route per kind, for `--check` (`class_lines`) and the writer (`_forced`).
    bsd-h1c2 confirm-2 h1c2-c2-S1: `_forced` chose by `kind != 'core'`, so a user-level command
    (and a composed project's command) got the agent bind route, `who: agent:<command>`.

    - a composed agent: its line is the render of SubagentStart binds (`_bind_hint`);
    - an uncomposed agent or command core: its preloads are hand-written, and a copy differing
      from its core only in `id:` and `skills:` stays current, so the line is re-added from the
      backup (`_bind_hint(composed=False)`);
    - every other copy (the user-level pair, a composed project's command, a packaged rule or
      skill, an overlay skill): its render has no `skills:` line and no bind writes one
      (SubagentStart binds name agents). Re-adding the line would only make the copy out of
      sync again, so the route is the backup the rewrite makes first."""
    if kind == "agent":
        return _bind_hint(Path(rel).stem, names)
    if kind == "core":
        return _bind_hint(Path(rel).stem, names, composed=False)
    who = ("a user-level command is refmatrix's own copy, shared by every project"
           if kind == USER_COMMAND else
           "its render has no `skills:` line and no bind writes one (binds name agents)")
    return f"{who}: the rewrite backs the copy up first, and the line is kept in that backup"


def _user_route(composed: bool, *, force: bool = False) -> str:
    """The commands that write the user-level pair in a project of this kind, as a hint names
    them (bsd-h1c2 confirm B3 and confirm-2): a composed project's `install-hooks --apply` and
    `rmx init` both do; an uncomposed project's `install-hooks` writes no command, so `rmx init`
    is the one route there. Every user-level `--check` hint takes its route from here
    (`tests/test_install_commands_user_level.py::test_every_user_level_hint_works` follows each,
    one case per class in `USER_LEVEL_CLASSES`). H1.c3 AC-40: read from `USER_ROUTES`."""
    return USER_ROUTES[(bool(composed), bool(force))]


def _packaged_skill_names() -> "set[str]":
    from refmatrix import instructions
    return {pf.installed.split("/")[2] for pf in instructions.packaged_files()
            if pf.installs and pf.installed.startswith(".claude/skills/")}


class BackupFailed(ComposeRefused, OSError):
    """A copy that `--force` would replace could not be backed up first; nothing was replaced
    (task-H1.c D8). A ComposeRefused, so every caller that refuses a composition (exit 1,
    stderr naming the cause) refuses this the same way; and an OSError, the class a failed
    user-level backup raised before it went through the preflight (bsd-h1c2 r1 B2, bug-392)."""

    def __init__(self, rel: str, where: Path, err: OSError):
        self.problems = [f"{rel}: cannot back it up to {where} ({type(err).__name__}: "
                         f"{err.strerror or err}); nothing was replaced"]
        Exception.__init__(self, self.message("rmx install-hooks"))

    def message(self, command: str) -> str:
        return (f"{command}: a backup failed, so nothing was replaced:"
                + "".join(f"\n  {p}" for p in self.problems))


def backup_root() -> Path:
    """`<user home>/backups/instructions/` (task-H1.c D8): beside the user-level commands'
    `backups/commands/`, outside every `.claude/`, so a backup is never itself an instruction."""
    from refmatrix import taxonomy
    return taxonomy.user_home() / "backups" / "instructions"


class Backup:
    """One run's backups of a project: `<backup_root>/<project>-<stamp>/<path>`, or, for a target
    that names its own backup directory (the user-level pair: `<user home>/backups/commands/`,
    as before H1.c2), `<that dir>/<name>.<stamp>`. `save` is idempotent for the same bytes, so
    the preflight (which backs up before any write) and the writer (which checks it is backed
    up before it replaces) share it."""

    def __init__(self, project_root: Path):
        self.project_root = Path(project_root)
        self.dir: "Path | None" = None
        self.saved: "dict[str, tuple[str, Path]]" = {}

    @staticmethod
    def _stamp() -> str:
        from datetime import datetime
        return datetime.now().strftime("%Y%m%dT%H%M%S%f")

    def save(self, rel: str, data: bytes, backup_dir: "Path | None" = None,
             mode: "int | None" = None) -> Path:
        """Back `data` up. `mode` (bug-566): the source's permission bits, kept on the copy, so a
        0600 settings file is never copied readable by every user; None keeps the umask default
        (the project instruction files, which hold nothing private)."""
        import hashlib
        digest = hashlib.sha256(data).hexdigest()
        had = self.saved.get(rel)
        if had is not None and had[0] == digest:
            return had[1]
        if backup_dir is not None:
            where = Path(backup_dir)
            target = where / f"{Path(rel).name}.{self._stamp()}"
        else:
            if self.dir is None or had is not None:
                self.dir = backup_root() / f"{self.project_root.name}-{self._stamp()}"
            where = self.dir
            target = self.dir / rel.lstrip("/")
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            if mode is None:
                target.write_bytes(data)
            else:
                # created at `mode` (no window at the umask default), then chmod for a umask that
                # cleared bits of it
                fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, mode)
                with os.fdopen(fd, "wb") as f:
                    f.write(data)
                os.chmod(target, mode)
        except OSError as e:
            raise BackupFailed(rel, where, e) from e
        self.saved[rel] = (digest, target)
        return target

    def has(self, rel: str, data: bytes) -> "Path | None":
        import hashlib
        had = self.saved.get(rel)
        return had[1] if had is not None and had[0] == hashlib.sha256(data).hexdigest() else None


_BACKUPS: "dict[str, Backup]" = {}


def backup_session(project_root: Path) -> Backup:
    """This process's Backup of `project_root` (one CLI run is one process: its preflight and
    its writers share one backup directory)."""
    key = str(Path(project_root).resolve())
    if key not in _BACKUPS:
        _BACKUPS[key] = Backup(Path(project_root))
    return _BACKUPS[key]


def _role_of_skill_dir(d: str, roles: "list[str]") -> "str | None":
    hits = [r for r in roles if d.startswith(r + "-") and len(d) > len(r) + 1]
    return max(hits, key=len) if hits else None


def _bound(u, role: str) -> bool:
    return u.kind == "skill" and any(
        isinstance(b, dict) and b.get("event") == "SubagentStart"
        and b.get("who") == f"agent:{role}" for b in u.bind)


@dataclass
class Orphan:
    """An installed copy the render no longer holds: a pack file of a stack not selected, a
    cell of a role not rostered, a file of a practice not active, or a generated overlay skill
    whose overlay is gone. `stale` (equal to what was rendered) is removed by `--apply`; an
    edited one only by `--apply --force`."""
    rel: str
    why: str
    stale: bool


@dataclass
class Render:
    comp: Composition
    detection: object
    layers: object
    files: "dict[str, bytes]" = field(default_factory=dict)
    kinds: "dict[str, str]" = field(default_factory=dict)
    lists: "dict[str, list[str]]" = field(default_factory=dict)
    orphans: "list[Orphan]" = field(default_factory=list)
    refusals: "list[str]" = field(default_factory=list)
    notes: "list[str]" = field(default_factory=list)
    refused_local: "set[str]" = field(default_factory=set)
    user_commands: "list[str]" = field(default_factory=list)
    compiled: "bytes | None" = None
    compile_error: object = None
    unselected_packs: "list" = field(default_factory=list)
    unrostered_cells: "list" = field(default_factory=list)
    # task-H1.c3 D11: the active practice's stance (None: no practice, or none filled)
    stance: "str | None" = None

    def record(self) -> dict:
        return record_keys(self.comp, self.detection)


def _ours(have: bytes, pf, versions: "Versions") -> bool:
    """Is an orphan's installed copy refmatrix's own (task-H1.c D8: current, out of sync or a
    stale release of `pf`), so `--apply` may remove it with no backup? A local edit is removed
    only under `--force`, backed up first."""
    from refmatrix import instructions
    want = instructions.stamp_bytes(pf.data)
    if have == want:
        return True
    try:
        have_t = have.decode("utf-8")
    except UnicodeDecodeError:
        return False
    st = standing(have_t, adopt(want.decode("utf-8"), have_t), versions.rows(pf.rel))
    return st.cls != LOCAL_EDIT


def render(project_root: "Path | str", comp: Composition, *, strict: bool = True,
           option: "list[str] | tuple[str, ...] | None" = None) -> Render:
    """Every file of the composed project (D3). `strict` (the `--apply` path) raises
    ComposeRefused, `stacks.DetectionError` or `instructions.CompileRefused` before anything is
    written; `--check` passes strict=False and reads `refusals` and `compile_error` instead
    (a failed detection always raises: nothing can be rendered without it).

    task 1m D8: `option` is the `instructions` option the render is for (the recorded one when
    None); the sidecar's PreToolUse line exists only when it lists PreToolUse."""
    from refmatrix import init_agents, instructions, stacks
    from refmatrix.hooks import sidecar_events
    try:
        side_events = sidecar_events(Path(project_root), option)
    except ValueError:
        side_events = []        # an unreadable flags file: `--check` names it (check_all)
    project_root = Path(project_root)
    detection = stacks.detect(project_root, include=comp.include, exclude=comp.exclude,
                              known=known_stacks())
    selected = set(detection.selected)
    agents, practices = set(comp.agents), list(comp.practices)
    roles = sorted(packaged_names()[0], key=lambda n: (-len(n), n))

    def keep(pf) -> bool:
        parts = pf.rel.split("/")
        if parts[0] == "practices":
            return len(parts) > 1 and parts[1] in practices
        stack = instructions.pack_stack(pf.rel)
        if stack is None:
            return True
        if stack not in selected:
            return False
        if parts[0] == "skills":
            return _role_of_skill_dir(parts[1], roles) in agents
        return True

    # D4: the overlay of each rostered role, as its `<role>-local` skill
    generated: "dict[str, bytes]" = {}
    unreadable: "list[str]" = []
    for role in sorted(agents):
        op = project_root / overlay_path(role)
        if op.is_file():
            try:
                generated[overlay_skill_path(role)] = overlay_skill(
                    role, op.read_bytes().decode("utf-8"))
            except (OSError, UnicodeDecodeError) as e:
                # an overlay the render cannot read is refused by name, never preloaded half
                # read or with replaced bytes (SELF_AUDIT q7)
                unreadable.append(f"{overlay_path(role)}: cannot read the overlay "
                                  f"({type(e).__name__}: {e}); fix its permissions or encoding")
    packaged = instructions.packaged_files()
    all_installed = {pf.installed: pf for pf in packaged if pf.installs}
    kept = {pf.installed for pf in packaged if pf.installs and keep(pf)}
    rendered_paths = kept | set(generated)

    # D6: a local file named like a pack that the render did not write
    refusals: "list[str]" = list(unreadable)
    refused_local: "set[str]" = set()
    orphans: "list[Orphan]" = []
    rules_dir = project_root / ".claude" / "rules"
    if rules_dir.is_dir():
        for p in sorted(rules_dir.glob("stack-*.md")):
            rel = f".claude/rules/{p.name}"
            if rel in rendered_paths or rel in all_installed or not p.is_file():
                continue
            refused_local.add(rel)
            refusals.append(f"{rel}: a local rule named like a stack pack's rule half; "
                            f"{D6_FIX} (a stack pack ships with refmatrix), or rename the rule")
    skills_dir = project_root / ".claude" / "skills"
    if skills_dir.is_dir():
        for d in sorted(skills_dir.iterdir(), key=lambda c: c.name):
            sk = d / "SKILL.md"
            if not d.is_dir() or not sk.is_file():
                continue
            rel = f".claude/skills/{d.name}/SKILL.md"
            role = _role_of_skill_dir(d.name, roles)
            if role is None or rel in rendered_paths or rel in all_installed:
                continue
            if d.name == f"{role}-local":
                try:
                    marked = is_generated_overlay(sk.read_bytes())
                except OSError as e:
                    refused_local.add(rel)
                    refusals.append(f"{rel}: cannot read it ({type(e).__name__}: {e})")
                    continue
                if marked:
                    if role in agents and (project_root / overlay_path(role)).is_file():
                        continue        # its overlay exists but is unreadable: refused above
                    why = ("its overlay " + overlay_path(role) + " is gone" if role in agents
                           else f"{role} is not in the roster")
                    orphans.append(Orphan(rel, f"a generated overlay skill: {why}", True))
                    continue
                refused_local.add(rel)
                refusals.append(f"{rel}: a hand-written {role}-local skill; the render writes "
                                f"it from {overlay_path(role)} (put the text in that overlay "
                                "and remove this skill)")
                continue
            refused_local.add(rel)
            refusals.append(f"{rel}: a local skill named like a pack cell ({role}-"
                            f"{d.name[len(role) + 1:]}); {D6_FIX} (a cell ships with its "
                            "stack pack), or rename the skill")
    versions = Versions()
    for pf in packaged:
        if not pf.installs or keep(pf):
            continue
        target = project_root / pf.installed
        if not target.is_file():
            continue
        parts = pf.rel.split("/")
        stack = instructions.pack_stack(pf.rel)
        if parts[0] == "practices":
            why = f"a file of practice {parts[1]}, which is not active"
        elif stack not in selected:
            why = f"a pack file of {stack}, which is not selected"
        else:
            why = (f"a cell of {stack} for {_role_of_skill_dir(parts[1], roles)}, which is "
                   "not in the roster")
        try:
            have = target.read_bytes()
        except OSError as e:
            refusals.append(f"{pf.installed}: {why}, and it cannot be read "
                            f"({type(e).__name__}: {e})")
            continue
        orphans.append(Orphan(pf.installed, why, _ours(have, pf, versions)))

    # task-H1.c3: the active packs and the selected stacks' `supplies:` (D10, D13)
    pack_map = stacks.packs()
    supplies = {s: dict((pack_map.get(s).supplies if pack_map.get(s) else None) or {})
                for s in sorted(selected)}
    layers = instructions.load_layers(project_root, keep=keep,
                                      skip_local=set(generated) | refused_local,
                                      practices=practices, stacks=supplies)
    rend = Render(comp=comp, detection=detection, layers=layers, refusals=refusals,
                  orphans=orphans, refused_local=refused_local)
    from refmatrix import practices as practices_mod
    rend.stance = layers.practice.stance if layers.practice is not None else None
    # task-H1.c3 D11: the stance's second copy, `CLAUDE.md`'s region (a composed project only;
    # an uncomposed project's CLAUDE.md is never touched: bsd-h1c3-early S1)
    cm = project_root / CLAUDE_MD
    current: "str | None" = None
    if cm.exists():
        try:
            current = cm.read_bytes().decode("utf-8")
        except (OSError, UnicodeDecodeError) as e:
            refusals.append(f"{CLAUDE_MD}: cannot read it ({type(e).__name__}: {e}), so its "
                            "practice stance region cannot be rendered")
            current = None
            cm = None
    if cm is not None:
        want = practices_mod.claude_md(current, rend.stance)
        if want is not None:
            rend.files[CLAUDE_MD] = want.encode("utf-8")
            rend.kinds[CLAUDE_MD] = "claude-md"
    rend.notes = list(detection.lines)
    rend.unselected_packs = [pf for pf in layers.unselected
                             if instructions.pack_stack(pf.rel) not in selected
                             and instructions.pack_stack(pf.rel) is not None]
    rend.unrostered_cells = [pf for pf in layers.unselected
                             if instructions.pack_stack(pf.rel) in selected]
    for pf in layers.packaged:
        if pf.installs:
            # task-H1.c D7: every installed copy carries the stamp of the release that wrote it
            rend.files[pf.installed] = instructions.stamp_bytes(pf.data)
            rend.kinds[pf.installed] = "packaged"
    for rel, data in generated.items():
        rend.files[rel] = data
        rend.kinds[rel] = "overlay"

    # D5: a cell over CELL_MAX_BYTES is refused
    for pf in layers.packaged:
        parts = pf.rel.split("/")
        if (parts[0] == "skills" and parts[-1] == "SKILL.md" and pf.installs
                and instructions.pack_stack(pf.rel) is not None
                and len(pf.data) > CELL_MAX_BYTES):
            refusals.append(f"{pf.installed}: the cell {parts[1]} is {len(pf.data):,} B, over the "
                            f"{CELL_MAX_BYTES:,} B cell limit (task-H1.c D5)")

    # D3: each rostered agent's list
    practice_skills, template_skills, local_skills = [], [], []
    for u in layers.units:
        if u.kind != "skill":
            continue
        parts = u.rel.split("/")
        if u.layer == "local":
            local_skills.append(u)
        elif parts[0] == "practices":
            practice_skills.append(u)
        elif instructions.pack_stack(u.rel) is None:
            template_skills.append(u)
    cells: "dict[str, list[tuple[str, str]]]" = {}
    for pf in layers.packaged:
        parts = pf.rel.split("/")
        if parts[0] == "skills" and parts[-1] == "SKILL.md":
            stack = instructions.pack_stack(pf.rel)
            if stack is not None:
                cells.setdefault(_role_of_skill_dir(parts[1], roles), []).append(
                    (stack, parts[1]))
    budget = preload_budget()
    cores = init_agents.packaged_md("agents")
    for role in comp.agents:
        names: "list[str]" = []
        for p in practices:
            names += sorted(u.rel.split("/")[-2] for u in practice_skills
                            if u.rel.split("/")[1] == p and _bound(u, role))
        names += sorted(u.rel.split("/")[-2] for u in template_skills if _bound(u, role))
        names += [d for _, d in sorted(cells.get(role, []))]
        names += sorted(u.rel.split("/")[-2] for u in local_skills if _bound(u, role))
        if overlay_skill_path(role) in generated:
            names.append(f"{role}-local")
        seen: "set[str]" = set()
        names = [n for n in names if not (n in seen or seen.add(n))]
        rend.lists[role] = names
        sizes = []
        for n in names:
            rel = f".claude/skills/{n}/SKILL.md"
            data = rend.files.get(rel)
            if data is None:
                try:
                    data = (project_root / rel).read_bytes()
                except OSError as e:
                    refusals.append(f"{rel}: listed for {role} but unreadable ({e})")
                    data = b""
            sizes.append((n, len(data)))
            body = data.decode("utf-8", errors="replace")
            if body.startswith("---\n"):
                body = body[4:].partition("\n---\n")[2]
            nbody = len(body.encode("utf-8"))
            if nbody > BODY_NOTE_BYTES:
                rend.notes.append(f"note: {role} preloads {n}, whose body is {nbody:,} B, over "
                                  f"{BODY_NOTE_BYTES:,} B: its tail may not survive compaction")
        total = sum(b for _, b in sizes)
        if total > budget:
            refusals.append(
                f"{role}: its preload list is {total:,} B, over the {budget:,} B budget "
                f"(PRELOAD_BUDGET_BYTES, {PRELOAD_BUDGET_ENV}); the list:"
                + "".join(f"\n    {role}: {n} {b:,} B" for n, b in sizes))
        rel = f".claude/agents/{role}.md"
        # task-H1.c3 D11: the active practice's stance at the core's marker
        rend.files[rel] = instructions.stamp(practices_mod.with_stance(with_skills(
            cores[f"{role}.md"], names, f"templates/agents/{role}.md"),
            rend.stance)).encode("utf-8")
        rend.kinds[rel] = "agent"
    cmds = init_agents.packaged_md("commands")
    for name in comp.commands:
        if f"{name}.md" in init_agents.USER_LEVEL_COMMANDS:
            rend.user_commands.append(f"{name}.md")
            continue
        rel = f".claude/commands/{name}.md"
        rend.files[rel] = instructions.stamp(cmds[f"{name}.md"]).encode("utf-8")
        rend.kinds[rel] = "command"

    try:
        rend.compiled = instructions.compile_layers(layers)
        rend.files[instructions.COMPILED_REL] = rend.compiled
        rend.kinds[instructions.COMPILED_REL] = "compiled"
        # task-I1.b3 #d2: the dispatcher's prefilter sidecar, from the same compile, only when
        # some unit delivers on a tool event (merged with I1.c, 2026-11-27)
        side = instructions.render_sidecar(rend.compiled, side_events)
        if side is not None:
            rend.files[instructions.SIDECAR_REL] = side
            rend.kinds[instructions.SIDECAR_REL] = "generated"
    except instructions.CompileRefused as e:
        if strict and not refusals:
            raise
        rend.compile_error = e
    if strict and refusals:
        raise ComposeRefused(refusals)
    return rend


def summary(comp: Composition) -> str:
    shown = comp.roster if isinstance(comp.roster, str) else "names"
    return (f"roster {shown}: {len(comp.agents)} agent(s), {len(comp.commands)} command(s); "
            f"practices: {', '.join(comp.practices) or 'none'}")


# ---- the one writer ---------------------------------------------------------------------------

@dataclass
class Decision:
    """What the writer does with one target (task-H1.c D8). `action` is `ok` (current), `none`
    (a compiled file with no unit and no copy), `write` or `skip` (a local edit kept without
    `--force`). `backup`: the copy is backed up before it is replaced (a local edit under
    `--force`, or an out-of-sync agent whose rewrite drops a hand-written preload). `note` is
    the plan line's tail; `standing` the class of a versioned copy."""
    action: str
    data: bytes
    note: str = ""
    backup: bool = False
    standing: "Standing | None" = None


_FORCE_HINT = "`--force` backs it up, then replaces it"
# the kinds whose rendered bytes are refmatrix's own when they equal a release row; `core` (an
# uncomposed project's agent or command) is classed by `template_copy_class` instead, and
# `user-command` (the user-level pair) by the rows of `commands/<name>`
USER_COMMAND = "user-command"


def _dropped(have: str, want: str) -> "list[str]":
    """The `skills:` entries of `have` that a write of `want` drops."""
    return [n for n in (skills_line(have) or []) if n not in (skills_line(want) or [])]


def _forced(data: bytes, current: bytes, note: str, *, rel: str, kind: str = "",
            standing: "Standing | None" = None) -> Decision:
    """The ONE replace that backs the copy up first (bsd-h1c2 r1 B1, bug-391): a local edit
    under `--force`, a stale user-level command, an out-of-sync agent whose rewrite drops a
    preload. Whatever the kind, the written bytes keep the copy's own generated parts (`adopt`:
    its GMD `id:` and a stamp naming the same source; bug-387's fix for every kind with an
    `id:`, the uncomposed core and the overlay included), and every `skills:` entry the write
    drops is named with the route of its kind (h1c1-r1-S2; `_drop_hint`, h1c2-c2-S1). Every
    `Decision(..., backup=True)` is built here:
    `tests/test_hooks_reproducible.py::test_every_install_writer_is_preflighted` fails one built
    anywhere else."""
    try:
        cur_t, want_t = current.decode("utf-8"), data.decode("utf-8")
    except UnicodeDecodeError:
        return Decision("write", data, note, backup=True, standing=standing)
    want_t = adopt(want_t, cur_t)
    dropped = _dropped(cur_t, want_t)
    if dropped:
        note += (f"; it drops {', '.join(dropped)} from the `skills:` line: "
                 f"{_drop_hint(rel, dropped, kind)}")
    return Decision("write", want_t.encode("utf-8"), note, backup=True, standing=standing)


def decide(kind: str, current: "bytes | None", data: bytes, force: bool, *,
           rel: str = "", versions: "Versions | None" = None) -> Decision:
    """The ONE decision for every file `rmx init` and `install-hooks --apply` write (task-H1.c
    D8): agents, commands, rules and skills by their release rows (`standing`); the user-level
    pair by the rows of its command; a generated overlay skill, the compiled file and the
    sidecar rewritten; an uncomposed project's agent or command core by `template_copy_class`
    (the class its `--check` prints: one classifier, bug-391); and the files with no release
    rows (a git hook, the briefing CLAUDE.md), whose differing copy is a local edit.
    `write_files`, `place` and `preflight_targets` act on it (bsd-h1c1 c-M1, L334).

    - missing: written; current: left alone (its own `id:` and stamp kept, `adopt`);
    - out of sync and stale: written, no backup (refmatrix's own copy); an out-of-sync agent
      whose `skills:` rewrite drops an entry, and a stale user-level command, are backed up
      first;
    - local edit: skipped unless `force`, and then backed up first. Every backed-up write goes
      through `_forced`."""
    if current == data:
        return Decision("ok", data, " (current)")
    if kind == "compiled" and current is None and not json.loads(data)["units"]:
        return Decision("none", data)
    if current is None:
        return Decision("write", data)
    if kind in VERSIONED or kind == USER_COMMAND:
        cur_t = current.decode("utf-8", errors="replace")
        want_t = adopt(data.decode("utf-8"), cur_t)
        want = want_t.encode("utf-8")
        versions = versions if versions is not None else Versions()
        st = standing(cur_t, want_t, versions.rows(versions.source(rel)))
        if st.cls == CURRENT:
            own = " (current; its own `id:` kept)" if _id_line(cur_t) != _id_line(
                data.decode("utf-8")) else " (current)"
            return Decision("ok", want, own, standing=st)
        if st.cls == OUT_OF_SYNC:
            if skills_line(cur_t) != skills_line(want_t):
                note = " (out of sync: generated `skills:` line rewritten)"
            else:
                note = " (out of sync: generated stamp rewritten)"
            if st.dropped:
                return _forced(data, current, note + ", backed up first", rel=rel,
                               kind=kind, standing=st)
            return Decision("write", want, note, standing=st)
        if st.cls == STALE:
            if kind == USER_COMMAND:
                # M2: refmatrix's own older copy, shared by every project: replaced by a plain
                # --apply or `rmx init`, backed up as a differing user-level copy always was
                return _forced(data, current, f" (stale {st.versions()}: replaced)", rel=rel,
                               kind=kind, standing=st)
            return Decision("write", want, f" (stale {st.versions()}: replaced)", standing=st)
        if not force:
            return Decision("skip", want, f" (local edit: it equals no released version; "
                                          f"{_FORCE_HINT})", standing=st)
        return _forced(data, current, " (local edit, replaced under --force)", rel=rel,
                       kind=kind, standing=st)
    if kind == "overlay":
        if is_generated_overlay(current):
            return Decision("write", data, " (out of sync with its overlay)")
        if not force:
            return Decision("skip", data, f" (not the generated overlay skill; {_FORCE_HINT})")
        return _forced(data, current, " (replaced under --force)", rel=rel, kind=kind)
    if kind in ("compiled", "generated"):
        return Decision("write", data)
    if kind == "primer-import":
        # bug-740 (L625): the project's CLAUDE.md without its `@.refmatrix/PRIMER.md` line
        # (`hooks.primer_import_target`, rendered only when the settings write that carries the
        # entry replacing it happens): the project's own file, so backed up first
        return _forced(data, current, " (its `@.refmatrix/PRIMER.md` line removed: the "
                       "SessionStart hook prints the primer, bug-740)", rel=rel, kind=kind)
    if kind == "claude-md":
        # task-H1.c3 D11: the render keeps every byte outside the stance region, so a copy
        # that holds the pair only has its region rewritten; inserting the pair changes the
        # project's own file, and is backed up first (`_forced`)
        from refmatrix.instructions import STANCE_BEGIN, STANCE_END
        cur_t = current.decode("utf-8", errors="replace")
        if STANCE_BEGIN in cur_t and STANCE_END in cur_t:
            return Decision("write", data, " (the practice stance region rewritten)")
        return _forced(data, current, " (the practice stance pair inserted under the first "
                       "heading)", rel=rel, kind=kind)
    if kind == "core":
        from refmatrix import init_agents
        cur_t = current.decode("utf-8", errors="replace")
        if init_agents.template_copy_class(cur_t, data.decode("utf-8")) == "generated":
            return Decision("ok", current, " (current; its own `id:` and `skills:` kept)")
    # `core`, `githook`, `briefing`: no release rows, so a differing copy is a local edit
    if not force:
        what = {"githook": "the generated hook", "briefing": "the generated briefing"}.get(
            kind, "the packaged copy")
        return Decision("skip", data, f" (differs from {what}; {_FORCE_HINT})")
    return _forced(data, current, " (replaced under --force)", rel=rel, kind=kind)


def _shown(project_root: Path, target: Path) -> str:
    """A target's path as plan lines and the backup directory name it: relative to the
    project when inside it, else its absolute path."""
    try:
        return target.resolve().relative_to(Path(project_root).resolve()).as_posix()
    except ValueError:
        return target.resolve().as_posix()


class WriteOutsidePreflight(RuntimeError):
    """A writer of `install` / `rmx init` wrote, or was about to write, a target that no
    `preflight_targets` call checked and backed up first (PATTERN write-outside-the-preflight,
    bsd-h1c2 r1 B2, bug-392). A defect in the caller, refused before the write."""


# Every target a `preflight_targets` call in this process saw (resolved path -> whether it was
# checked under `--force`): `place` and the orphan sweep write nothing else, and a forced write
# only what a forced preflight checked (H1.c3 AC-41, bug-415). Read only through `_preflighted`.
_PREFLIGHTED: "dict[str, bool]" = {}


def _key(target: Path) -> str:
    return str(Path(target).resolve())


def _preflighted(target: Path, force: bool) -> bool:
    """Did a `preflight_targets` call in this process check `target` for a write under `force`?
    The one check `place` and `remove_orphans` make (bug-392, bug-413). A preflight without
    `--force` skips a local edit and an edited orphan (no writability check, no backup), so it
    covers only a write without `--force`; a forced one covers both, since `decide` writes a
    superset under `--force` (bug-415: a skipped edited orphan was swept by a later forced call
    in the same process with neither)."""
    seen = _PREFLIGHTED.get(_key(target))
    return seen is not None and (seen or not force)


def preflight_targets(project_root: Path, targets: list, *, force: bool,
                      orphans: "list[Orphan] | None" = None,
                      versions: "Versions | None" = None) -> None:
    """bsd-h1c1 r1 M2 (L332): every target the writer will read must be readable, and every
    one it will WRITE or remove must be writable, checked BEFORE any write; each problem is
    named in one ComposeRefused (exit 1). c-M1 (L334): writability is checked only where
    `decide` says `write`. task-H1.c D8: then every copy the writers will replace with a backup
    is backed up (`backup_session`), so a failed backup (BackupFailed, exit 1) leaves every
    file as it was; and each target is recorded, so `place` refuses one no preflight saw
    (bug-392). `targets` are (shown path, absolute path, bytes, kind[, backup dir])."""
    import os
    problems: "list[str]" = []
    to_save: "list[tuple[str, bytes, Path | None]]" = []
    seen: "list[Path]" = []
    for t in sorted(targets, key=lambda x: x[0]):
        shown, target, data, kind = t[:4]
        bdir = t[4] if len(t) > 4 else None
        seen.append(target)
        current = None
        if target.exists():
            try:
                current = target.read_bytes()
            except OSError as e:
                problems.append(f"{shown}: cannot read it ({type(e).__name__}: "
                                f"{e.strerror or e}); fix its permissions")
                continue
        d = decide(kind, current, data, force, rel=shown, versions=versions)
        if d.action != "write":
            continue
        if d.backup and current is not None:
            to_save.append((shown, current, bdir))
        if current is not None:
            if not os.access(target, os.W_OK):
                problems.append(f"{shown}: cannot write it (not writable); fix its permissions")
            continue
        p = target.parent
        while not p.exists() and p != p.parent:
            p = p.parent
        if not os.access(p, os.W_OK | os.X_OK):
            problems.append(f"{shown}: cannot create it ({p} is not writable); fix its "
                            "permissions")
    for o in orphans or []:
        target = Path(project_root) / o.rel
        seen.append(target)
        if not o.stale and not force:
            continue
        parent = target.parent
        if not os.access(parent, os.W_OK | os.X_OK):
            problems.append(f"{o.rel}: cannot remove it ({parent} is not writable)")
        elif not o.stale:
            try:
                to_save.append((o.rel, target.read_bytes(), None))
            except OSError as e:
                problems.append(f"{o.rel}: cannot read it ({type(e).__name__}: "
                                f"{e.strerror or e}); fix its permissions")
    if problems:
        raise ComposeRefused(problems)
    session = backup_session(project_root)
    for shown, data, bdir in to_save:
        session.save(shown, data, bdir)
    for p in seen:
        k = _key(p)
        _PREFLIGHTED[k] = _PREFLIGHTED.get(k, False) or force


def preflight(project_root: Path, files: "dict[str, bytes]",
              kinds: "dict[str, str] | None" = None, *, force: bool = False,
              orphans: "list[Orphan] | None" = None) -> None:
    """`preflight_targets` for project files `{project path: bytes}` of `kinds`."""
    kinds = kinds or {}
    root = Path(project_root)
    preflight_targets(root, [(rel, root / rel, data, kinds.get(rel, "packaged"))
                             for rel, data in files.items()],
                      force=force, orphans=orphans, versions=_versions_for(kinds))


def _versions_for(kinds: "dict[str, str]") -> "Versions | None":
    """The release rows, read once, when some target is classed by them."""
    return Versions() if any(k in VERSIONED for k in kinds.values()) else None


def place(project_root: Path, shown: str, target: Path, data: bytes, kind: str, *,
          apply: bool, force: bool, versions: "Versions | None" = None,
          mode: "int | None" = None, backup_dir: "Path | None" = None) -> str:
    """Write ONE target through `decide` (task-H1.c D8): the one way any installed file is
    replaced. With `apply`, the target must have been through `preflight_targets` in this
    process (WriteOutsidePreflight otherwise, before anything is written: bug-392); a copy that
    needs a backup is backed up before it is written (already, by that preflight); a failed
    backup raises BackupFailed and the file is unchanged. `mode`: permission bits to add after
    a write (a git hook's execute bits); `backup_dir`: the target's own backup directory (the
    user-level pair). Returns the plan line."""
    if apply and not _preflighted(target, force):
        raise WriteOutsidePreflight(f"{shown}: `place` was asked to write {target}"
                                    f"{' under --force' if force else ''}, which no preflight "
                                    "checked and backed up first (a writer outside "
                                    "compose.preflight_targets, or one under another --force)")
    current = target.read_bytes() if target.exists() else None
    d = decide(kind, current, data, force, rel=shown, versions=versions)
    if d.action == "ok":
        return f"[green]ok[/] {target}{d.note}"
    if d.action == "none":
        return f"[dim]none[/] {target} (no instruction units; nothing to compile)"
    if d.action == "skip":
        return f"[yellow]skip[/] {target}{d.note}"
    note = d.note
    if d.backup and current is not None:
        if apply:
            session = backup_session(project_root)
            saved = session.has(shown, current) or session.save(shown, current, backup_dir)
            note += f"; the previous copy is backed up to {saved}"
        else:
            note += "; the previous copy is backed up first"
    if apply:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(d.data)
        if mode is not None:
            target.chmod(target.stat().st_mode | mode)
    return f"[green]write[/] {target}{note}"


def user_level_targets(names, *, user_dir: "Path | None" = None,
                       backup_dir: "Path | None" = None) -> list:
    """The user-level commands `names` (`save-state.md`, ...) as writer targets, kind
    `user-command`, each with its own backup directory (`<user home>/backups/commands/`, as
    before H1.c2): what `install`, `install_commands` and `rmx init` preflight with every other
    target, so a failed user-level backup replaces nothing (bsd-h1c2 r1 B2, bug-392)."""
    from refmatrix import init_agents
    user_dir = user_dir if user_dir is not None else init_agents.user_commands_dir()
    backup_dir = backup_dir if backup_dir is not None else init_agents.command_backup_dir()
    templates = init_agents.packaged_md("commands")
    return [(f"~/.claude/commands/{n}", Path(user_dir) / n, templates[n].encode("utf-8"),
             USER_COMMAND, Path(backup_dir)) for n in sorted(names)]


def write_files(project_root: Path, files: "dict[str, bytes]", kinds: "dict[str, str]", *,
                apply: bool, force: bool, orphans: "list[Orphan] | None" = None) -> "list[str]":
    """Write `files` into the project and remove `orphans`: the one copy loop (`rmx init`,
    `install-hooks --apply`, `init_agents.install_agents` / `install_commands`), each file
    through `place` (task-H1.c D8):

    - `compiled`, `generated` (the prefilter sidecar, task-I1.b3 #d2): wholly generated,
      rewritten whenever it differs; a project with no unit gets no compiled file (bsd-i1b1 r1
      #s-1);
    - `agent`, `command`, `packaged` (rules and skills): by their release rows; missing, out of
      sync and stale copies are written, a local edit only under `--force`, backed up first;
    - `overlay`: a generated overlay skill is rewritten; a hand-written file at its path only
      under `--force`, backed up first;
    - `core` (an uncomposed project's agent or command): a copy that differs beyond its own
      `id:` and `skills:` only under `--force`, backed up first.

    A stale orphan is removed (and its emptied skill directory); an edited one only under
    `--force`, backed up first. Every target is checked and backed up first (`preflight`): an
    unreadable or unwritable one, or a failed backup, refuses the whole write, named."""
    if apply:
        preflight(project_root, files, kinds, force=force, orphans=orphans)
    versions = _versions_for(kinds)
    root = Path(project_root)
    out = [place(root, rel, root / rel, data, kinds.get(rel, "packaged"), apply=apply,
                 force=force, versions=versions)
           for rel, data in sorted(files.items())]
    return out + remove_orphans(root, orphans or [], apply=apply, force=force)


def remove_orphans(project_root: Path, orphans: "list[Orphan]", *, apply: bool,
                   force: bool) -> "list[str]":
    """Remove each orphan (an installed copy the render no longer holds): a stale one always,
    an edited one only under `--force`, backed up first; each target must have been through
    `preflight_targets` in this process. The one sweep for `write_files` and the git hooks
    (`hooks.git_hook_orphans`, bsd-0900 r1 B2, bug-406)."""
    root = Path(project_root)
    out: "list[str]" = []
    for o in orphans:
        target = root / o.rel
        if not o.stale and not force:
            out.append(f"[yellow]skip[/] {target} ({o.why}; `--force` backs it up, then removes "
                       "it)")
            continue
        note = ""
        if apply and not _preflighted(target, force):
            raise WriteOutsidePreflight(f"{o.rel}: the orphan sweep was asked to remove it"
                                        f"{' under --force' if force else ''}, and no "
                                        "preflight checked it for that")
        if not o.stale:
            if apply:
                data = target.read_bytes()
                session = backup_session(root)
                note = f"; backed up to {session.has(o.rel, data) or session.save(o.rel, data)}"
            else:
                note = "; backed up first"
        out.append(f"[green]remove[/] {target} ({o.why}{note})")
        if apply:
            target.unlink()
            parent = target.parent
            if (parent.parent.name == "skills" and parent.is_dir()
                    and not any(parent.iterdir())):
                parent.rmdir()
    return out


def uncomposed_init_targets(project_root: Path) -> list:
    """Every target `rmx init` writes in an UNCOMPOSED project beside `install()`'s: the
    packaged agent and command cores and the user-level pair, preflighted (checked and backed
    up) before `install()` writes anything (bsd-h1c1 c-S1, bsd-h1c2 r1 B2)."""
    from refmatrix import init_agents
    root = Path(project_root)
    out = []
    for kind in ("agents", "commands"):
        files, kinds = core_files(kind)
        out += [(rel, root / rel, data, kinds[rel]) for rel, data in files.items()]
    return out + user_level_targets(init_agents.USER_LEVEL_COMMANDS)


def install_cores(project_root: Path, kind: str, *, force: bool) -> "list[str]":
    """`init_agents.install_agents` / `install_commands` (L281 T13): every packaged core of
    `kind` (`agents`, or the project-level `commands`) written through `write_files`. A core
    is rendered with no `skills:` line: these callers compose nothing else. `rmx init` calls
    them in an uncomposed project only (a composed one gets the full render)."""
    files, kinds = core_files(kind)
    if not files:
        return [f"[yellow]no packaged {kind} found[/]"]
    return write_files(Path(project_root), files, kinds, apply=True, force=force)


def core_files(kind: str) -> "tuple[dict[str, bytes], dict[str, str]]":
    """({project path: bytes}, {project path: kind}) of every packaged core of `kind` that
    `install_cores` writes: what `rmx init`'s uncomposed branch preflights before it installs
    anything (bsd-h1c1 c-S1, L334)."""
    from refmatrix import init_agents
    files, kinds = {}, {}
    for name, text in init_agents.packaged_md(kind).items():
        if kind == "commands" and name in init_agents.USER_LEVEL_COMMANDS:
            continue
        rel = f".claude/{kind}/{name}"
        files[rel] = text.encode("utf-8")
        # `core`: a missing core is written, an existing one that differs is kept unless
        # `force` (the old copy loop's contract), and backed up first (task-H1.c D8). An
        # uncomposed project's installed agent may carry a hand-written `skills:` line (I1.d
        # #preloads) that an `agent`-kind rewrite would drop, and D8 classes agents and
        # commands by release rows in a composed project only.
        kinds[rel] = "core"
    return files, kinds


# ---- --check ----------------------------------------------------------------------------------

def _version_tail(data: bytes) -> str:
    from refmatrix import instructions
    v = instructions.file_version(data.decode("utf-8", errors="replace"))
    return f" ({v}, current)" if v else ""


def class_lines(rel: str, have: str, want: str, versions: "Versions", *, kind: str,
                render_list: "list[str] | None" = None,
                composed: bool = True) -> "tuple[bool, list[str]]":
    """(passes, lines) of `--check` for one versioned copy that differs from its render bytes
    (task-H1.c D8): `generated` (only its own `id:` or the stamp's release differs: current),
    `out of sync` (the source is current, a generated part differs; the `skills:` entries a
    rewrite drops are named with the route of `kind`, `_drop_hint`), `stale A -> B` (`pending
    major` when B is a higher major) or `local edit` with the diff. Everything but current
    fails, except a user-level command (`kind` `user-command`), shared by every project: it is
    printed, never failed, as before H1.c2 (AC-14), and each of its hints names the commands
    that write it in a project of this kind (`_user_route`; `composed` says which kind). `kind`
    is required: the drop hint's route depends on it (h1c2-c2-S1)."""
    from refmatrix.hooks import _diff_lines
    user_level = kind == USER_COMMAND
    want = adopt(want, have)
    st = standing(have, want, versions.rows(versions.source(rel)))
    if st.cls == CURRENT:
        return True, [f"  generated {rel}{_version_tail(want.encode('utf-8'))}"]
    fail = not user_level
    # bsd-h1c2 confirm B3 and confirm-2: a user-level hint names the route of THIS project kind
    # on every branch (`_user_route`); a project's own copy is written by `install-hooks --apply`
    # in both kinds (packaged rules and skills) or in the composed one only (agents, commands:
    # `check` classes them only there)
    # H1.c3 AC-40: every line below is an INSTALL_LINES class, a user-level one by kind
    pre = "user-" if user_level else ""
    if st.cls == OUT_OF_SYNC:
        if skills_line(have) != skills_line(want):
            what = (f"its `skills:` line is {skills_line(have)}, the render's is "
                    f"{render_list if render_list is not None else skills_line(want)}")
        else:
            what = (f"its stamp `installed_from` is {instructions_stamp(have)!r}, the render's "
                    f"{instructions_stamp(want)!r}")
        dropped = (f"; the rewrite drops {', '.join(st.dropped)}: "
                   f"{_drop_hint(rel, st.dropped, kind)}" if st.dropped else "")
        return not fail, [install_line(pre + "out-of-sync", rel=rel, what=what, dropped=dropped,
                                       route=_user_route(composed))]
    if st.cls == STALE:
        # bsd-h1c2 r1 M1, M2: one hint; a stale user-level copy is replaced, backed up
        return not fail, [install_line(pre + "stale", rel=rel, versions=st.versions(),
                                       route=_user_route(composed))]
    return not fail, ([install_line(pre + "local-edit", rel=rel, want=str(st.want),
                                    route=_user_route(composed, force=True))]
                      + _diff_lines(rel, want, have))


def instructions_stamp(text: str) -> "str | None":
    from refmatrix import instructions
    return instructions.stamp_of(text)


def user_level_lines(names, *, composed: bool = True) -> "list[str]":
    """`--check`'s lines for the user-level commands `names` (`save-state.md`, ...), each classed
    by its release rows and printed, never failed (`class_lines`, AC-14). Both `--check` paths
    call it."""
    from refmatrix import init_agents
    from refmatrix.hooks import _read_text
    templates = init_agents.packaged_md("commands")
    user_dir = init_agents.user_commands_dir()
    versions = Versions()
    lines: "list[str]" = []
    for name in sorted(names):
        p = user_dir / name
        shown = f"~/.claude/commands/{name}"
        if not p.exists():
            lines.append(install_line("user-not-installed", rel=shown,
                                      route=_user_route(composed)))
            continue
        text, err = _read_text(p)
        if text is None:
            lines.append(f"  {UNREADABLE} {shown}: {err} (user-level: printed, not failed)")
            continue
        if text == templates[name]:
            lines.append(f"  generated {shown}{_version_tail(text.encode('utf-8'))}")
            continue
        lines += class_lines(shown, text, templates[name], versions, kind=USER_COMMAND,
                             composed=composed)[1]
    return lines


def check(project_root: "Path | str", comp: Composition, *, out: "dict | None" = None,
          announce_hooks: "dict | None" = None) -> "tuple[bool, list[str]]":
    """The composed project's artifact legs of `--check` (D3-D6): every file the render holds
    is generated, or the line says what it is and names `--apply`; a pack of a stack no
    longer selected, a list or an overlay skill out of sync, a refusal, a failed detection
    and a detection record that differs (names and what detected each, never counts) each
    fail. Returns (ok, lines)."""
    from refmatrix import init_agents, instructions, stacks
    from refmatrix import practices as practices_mod
    project_root = Path(project_root)
    lines = [f"  {summary(comp)}"]
    try:
        rend = render(project_root, comp, strict=False)
    except stacks.DetectionError as e:
        return False, lines + [f"  refused   {e}"]
    except ComposeRefused as e:
        return False, lines + [f"  refused   {p}" for p in e.problems]
    ok = True
    if out is not None:
        out["compiled"] = rend.compiled
    lines += [f"  {ln}" for ln in rend.notes]
    if rend.layers.practice is not None:
        # task-H1.c3 D14: the active practice and its source, each empty slot, each amended or
        # superseded unit, each inert one; `practice: none` (and whether it is announced)
        lines += rend.layers.practice.lines(composed=True)
        if not comp.practices and not practices_mod.announced(announce_hooks or {}):
            lines.append(practices_mod.practice_line("not-announced"))
    want = rend.detection.signature()
    have = {k: str((v or {}).get("by")) for k, v in comp.recorded_detected.items()
            if isinstance(v, dict) or v is None}
    if want != have:
        ok = False

        def fmt(d):
            return ", ".join(f"{k} ({v})" for k, v in sorted(d.items())) or "none"
        lines.append(install_line("detected-out-of-sync", have=fmt(have), want=fmt(want)))
    for p in rend.refusals:
        ok = False
        lines.append(f"  refused   {p}")
    if rend.compile_error is not None:
        ok = False
        lines += [f"  refused   {err}" for err in rend.compile_error.errors]
    crel = instructions.COMPILED_REL
    cpath = project_root / crel
    if rend.compiled is not None:
        n_units = len(json.loads(rend.compiled)["units"])
        if not cpath.exists() and n_units == 0:
            lines.append(f"  generated {crel} (0 units: not written, none needed)")
        elif not cpath.exists():
            ok = False
            lines.append(install_line("generated-missing", rel=crel))
        elif cpath.read_bytes() == rend.compiled:
            lines.append(f"  generated {crel} ({n_units} unit(s))")
        else:
            ok = False
            lines.append(install_line("generated-drift", rel=crel))
    from refmatrix.hooks import _diff_lines, check_sidecar
    if rend.compiled is not None:
        ok_side, side_lines = check_sidecar(project_root, rend.compiled)
        ok = ok and ok_side
        lines += side_lines
    versions = Versions()
    for rel in sorted(rend.files):
        kind = rend.kinds.get(rel)
        if kind in ("compiled", "generated"):
            continue
        data = rend.files[rel]
        target = project_root / rel
        if kind == "claude-md" and not target.exists():
            ok = False
            lines.append(practices_mod.practice_line("stance-missing-file"))
            continue
        if kind == "claude-md" and target.is_file():
            # task-H1.c3 D11: `--check` compares the region only
            try:
                have_t = target.read_bytes().decode("utf-8", errors="replace")
            except OSError as e:
                ok = False
                lines.append(f"  unreadable {rel}: {e}")
                continue
            if (practices_mod.regions(have_t)
                    and practices_mod.regions(have_t) == practices_mod.regions(
                        data.decode("utf-8"))):
                lines.append(practices_mod.practice_line("stance-current"))
                continue
        if not target.exists():
            ok = False
            lines.append(install_line("file-missing", rel=rel))
            continue
        try:
            have_b = target.read_bytes()
        except OSError as e:
            ok = False
            lines.append(f"  unreadable {rel}: {e}")
            continue
        if have_b == data:
            lines.append(f"  generated {rel}{_version_tail(data)}")
            continue
        have_t = have_b.decode("utf-8", errors="replace")
        want_t = data.decode("utf-8", errors="replace")
        if kind == "claude-md":
            ok = False
            cls = ("stance-no-pair" if not practices_mod.regions(have_t)
                   else "stance-differs")
            lines.append(practices_mod.practice_line(cls))
            continue
        if kind == "overlay":
            ok = False
            role = Path(rel).parent.name[:-len("-local")]
            # H1.c3 AC-40: `--apply` rewrites the generated skill only (D8, `decide`); a
            # hand-written file at its path is replaced under `--force`, backed up first
            lines.append(install_line("overlay-out-of-sync" if is_generated_overlay(have_b)
                                      else "overlay-local-edit", rel=rel,
                                      overlay=overlay_path(role)))
            continue
        line_ok, more = class_lines(rel, have_t, want_t, versions, kind=kind,
                                    render_list=rend.lists.get(Path(rel).stem)
                                    if kind == "agent" else None)
        ok = ok and line_ok
        lines += more
    for o in rend.orphans:
        ok = False
        lines.append(install_line("orphan-stale" if o.stale else "orphan-edited", rel=o.rel,
                                  why=o.why))
    if rend.unselected_packs:
        names = sorted({instructions.pack_stack(pf.rel) for pf in rend.unselected_packs})
        lines.append(f"  not selected {len(rend.unselected_packs)} pack file(s) of stack(s) "
                     f"{', '.join(names)}: not detected or included")
    if rend.unrostered_cells:
        lines.append(f"  not rostered {len(rend.unrostered_cells)} cell(s) of selected "
                     "stack(s): their roles are not in the roster")
    inert = {w for _u, w, _k in (rend.layers.practice.inert
                                  if rend.layers.practice is not None else [])}
    for lf in sorted(rend.layers.local, key=lambda f: f.where):
        if lf.error is not None:
            lines.append(f"  local     {lf.where} (refused: {lf.error})")
            continue
        if lf.where in inert:
            lines.append(f"  local     {lf.where} (inert: not compiled, its fixtures not run)")
            continue
        if lf.unit is None:
            lines.append(f"  local     {lf.where} (native: no unit map; not compiled)")
            continue
        results = instructions.run_fixtures(lf.unit)
        bad = [r for r in results if not r.ok]
        lines.append(f"  local     {lf.where} ({lf.unit.kind} `{lf.unit.id}`; fixtures "
                     f"{len(results) - len(bad)}/{len(results)} ok)")
        for r in bad:
            ok = False
            lines.append(f"  fixture FAILED {lf.unit.id} {r.side}[{r.index}] ({lf.where}): "
                         f"{r.reason}")
    agents_set, packaged_agents = set(comp.agents), set(packaged_names()[0])
    for kind, names in (("agents", agents_set), ("commands", set(comp.commands))):
        d = project_root / ".claude" / kind
        if not d.is_dir():
            continue
        shipped = set(packaged_agents if kind == "agents" else packaged_names()[1])
        for p in sorted(d.glob("*.md")):
            rel = f".claude/{kind}/{p.name}"
            if rel in rend.files:
                continue
            if kind == "agents" and p.name.endswith(OVERLAY_SUFFIX):
                role = p.name[:-len(OVERLAY_SUFFIX)]
                if role in agents_set:
                    lines.append(f"  overlay   {rel} (preloaded as {role}-local)")
                else:
                    lines.append(f"  overlay   {rel} ({role} is not rostered; not preloaded)")
                continue
            if p.stem in shipped:
                if kind == "commands" and p.name in init_agents.USER_LEVEL_COMMANDS:
                    lines.append(f"  drift     {rel}: a project copy of the user-level "
                                 f"/{p.stem}; remove it so the command is defined once "
                                 "(the project's own file: printed, never failed or removed)")
                else:
                    lines.append(f"  unrostered {rel} (packaged, not in the roster; not "
                                 "compared)")
                continue
            lines.append(f"  local     {rel}")
    lines += user_level_lines(rend.user_commands, composed=True)
    return ok, lines

