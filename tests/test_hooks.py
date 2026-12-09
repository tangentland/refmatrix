"""Hook installer tests. Focused on the ADR-0001 Phase C3 addition —
SessionStart/UserPromptSubmit/PreCompact memory hooks land in
.claude/settings.json when `rmx init` runs with default flags,
and stay out when `--no-memory-hooks` is passed."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from refmatrix.hooks import _claude_hook_block, install
from tests import instruction_units_support as _iu


def test_memory_hooks_default_on(tmp_path):
    block = _claude_hook_block(tmp_path / ".refmatrix")
    cmds = {
        ev: " ".join(
            h.get("command", "")
            for entry in entries for h in entry.get("hooks", [])
        )
        for ev, entries in block["hooks"].items()
    }
    # Memory commands explicitly route to the intuition partition;
    # the bound daemon partition shouldn't determine where recall
    # looks.
    assert "rmx memory recall --session-start" in cmds["SessionStart"]
    # The memory bridge catch-up is a loud, detached SessionStart entry:
    # memory files written outside `rmx save-state` still reach the store.
    # It targets the project's curated-memory dir, as memory.
    assert "rmx ingest-gmd --as-memory --detach '" in cmds["SessionStart"]
    assert "/.claude/projects/" in cmds["SessionStart"]
    assert "/memory'" in cmds["SessionStart"]
    # UserPromptSubmit reads the prompt from stdin (Claude Code's hook
    # envelope), not from an env var -- the old `--prompt $ENV` pattern
    # was broken because the env var doesn't exist in the hook context.
    assert "rmx memory recall --stdin-json" in cmds["UserPromptSubmit"]
    assert "PreCompact" in block["hooks"]
    # task-compaction-as-handoff R1/R2 (L195, 2026-11-24): PreCompact saves state and prints
    # only the one-line summary instruction; the `--recent` recall left it (its pack would
    # become summary instructions too).
    assert "rmx save-state" in cmds["PreCompact"]
    assert "memory recall" not in cmds["PreCompact"]
    # Memory hooks must NOT silently swallow errors -- per-project
    # convention is to surface failures so a broken store can't quietly
    # rot. Check only the memory-recall commands (the file-sync SessionStart
    # hook above intentionally uses 2>/dev/null on rmx sync because the
    # sync queue is best-effort by design).
    memory_cmds = []
    for ev in ("SessionStart", "UserPromptSubmit", "PreCompact"):
        for entry in block["hooks"].get(ev, []):
            for h in entry.get("hooks", []):
                cmd = h.get("command", "")
                if "memory recall" in cmd:
                    memory_cmds.append(cmd)
    assert memory_cmds, "no memory hooks emitted"
    for cmd in memory_cmds:
        assert "2>/dev/null" not in cmd, f"memory hook masks stderr: {cmd}"
        assert "|| true" not in cmd, f"memory hook suppresses exit: {cmd}"


def test_memory_hooks_opt_out(tmp_path):
    block = _claude_hook_block(tmp_path / ".refmatrix", memory_hooks=False)
    assert "PreCompact" not in block["hooks"]
    # SessionStart + UserPromptSubmit still exist for the file-sync side,
    # but must not reference the memory CLI.
    for ev in ("SessionStart", "UserPromptSubmit"):
        cmds = " ".join(
            h.get("command", "")
            for entry in block["hooks"].get(ev, [])
            for h in entry.get("hooks", [])
        )
        assert "rmx memory recall" not in cmds
        assert "ingest-gmd --as-memory" not in cmds


def test_install_writes_memory_hooks_into_settings(tmp_path):
    """Default-flag install drops the memory hook commands into
    .claude/settings.json."""
    project = tmp_path / "proj"
    rmx_root = project / ".refmatrix"
    project.mkdir()
    rmx_root.mkdir()
    install(project_root=project, refmatrix_root=rmx_root,
            git=False, claude=True, briefing=False, scope="project",
            apply=True, force=True, memory_hooks=True)
    settings = json.loads((project / ".claude" / "settings.json").read_text())
    rendered = json.dumps(settings)
    assert "rmx memory recall --session-start" in rendered
    assert "rmx memory recall --stdin-json" in rendered
    assert "PreCompact" in settings["hooks"]


def test_install_respects_no_memory_hooks(tmp_path):
    project = tmp_path / "proj"
    rmx_root = project / ".refmatrix"
    project.mkdir()
    rmx_root.mkdir()
    install(project_root=project, refmatrix_root=rmx_root,
            git=False, claude=True, briefing=False, scope="project",
            apply=True, force=True, memory_hooks=False)
    settings = json.loads((project / ".claude" / "settings.json").read_text())
    rendered = json.dumps(settings)
    assert "rmx memory recall" not in rendered
    assert "PreCompact" not in settings.get("hooks", {})


def test_force_reinstall_overwrites_not_duplicates(tmp_path):
    """`--force` re-install must replace rmx hooks, not append duplicates,
    while preserving user-authored hooks."""
    from refmatrix.hooks import _install_claude_hooks
    proj = tmp_path / "proj"
    (proj / ".claude").mkdir(parents=True)
    settings = proj / ".claude" / "settings.json"
    # Seed a user hook that rmx must never touch.
    user_hook = {"type": "command", "command": "echo my-own-hook"}
    settings.write_text(json.dumps({"hooks": {"Stop": [{"hooks": [user_hook]}]}}))

    rroot = proj / ".refmatrix"
    for _ in range(2):  # install twice with force
        _install_claude_hooks(proj, rroot, "project", apply=True, force=True)

    data = json.loads(settings.read_text())
    all_cmds = [h["command"] for blks in data["hooks"].values()
                for blk in blks for h in blk.get("hooks", [])]
    # rmx say-hook present exactly once despite two force installs
    assert sum("focus hook --event say" in c for c in all_cmds) == 1
    # Exact-match the event name: `--event tool` is a PREFIX of `--event
    # tool-pre`, so a bare substring count conflates the two hooks.
    def _n(event):
        return sum(f"rmx focus hook --event {event} " in c for c in all_cmds)

    assert _n("tool") == 1
    assert _n("tool-pre") == 1, "PreToolUse focus capture missing"
    # user hook survived
    assert "echo my-own-hook" in all_cmds


def test_install_commands_writes_stash_slash_commands(tmp_path):
    from refmatrix.init_agents import install_commands
    out = install_commands(tmp_path, force=True, user_dir=tmp_path / "user-commands",
                           backup_dir=tmp_path / "backups")
    cmds_dir = tmp_path / ".claude" / "commands"
    names = {p.name for p in cmds_dir.glob("*.md")}
    assert {"stash.md", "stash-list.md", "stash-pop.md",
            "detour.md", "return.md", "commit-state.md"} <= names
    # 2026-11-10: the handoff pair is user-level, never a project copy
    assert not {"save-state.md", "recall-state.md"} & names
    # the stash command pairs git + focus
    body = (cmds_dir / "stash.md").read_text()
    assert "git stash push" in body and "rmx task push" in body


# ---- H1.a AC-1: the packaged agents and commands are project-neutral (bug-319) ------------
#
# `rmx init` ships these files into every project and, for /save-state and /recall-state, into
# ~/.claude/commands/ for every project at once. A path or a name from this one workstation in
# them is an instruction that is wrong everywhere else: at 8c4c9eb3 commit-state.md and
# save-state.md told any project to fast-forward `~/refmatrix`, and gmd-curator.md linted with
# `~/claude_tools/gmd/lint.py` (task-H1.a-reconcile-shipped-files, AC-1).

# One workstation's paths and names. `/Users/` and `/Volumes/` catch any absolute home or volume
# path; the rest are the forms this repo's own text uses.
_PROJECT_SPECIFIC = ("~/claude_tools", "~/refmatrix", ".venv-eval", "/Users/", "/Volumes/",
                     "tholley", "Todd Holley")


def _packaged_markdown(templates: "Path | None" = None) -> "list[tuple[str, str]]":
    """(package-relative name, text) for every agent and command `rmx init` installs, read
    through `importlib.resources`; or, given `templates`, from that copy of the templates dir
    (a must-fail case's sandboxed package)."""
    from importlib import resources
    from refmatrix.init_agents import COMMANDS_PKG, TEMPLATE_PKG
    out = []
    for pkg in (TEMPLATE_PKG, COMMANDS_PKG):
        kind = pkg.rsplit(".", 1)[1]
        root = resources.files(pkg) if templates is None else Path(templates) / kind
        for p in sorted(root.iterdir(), key=lambda q: q.name):
            if p.is_file() and p.name.endswith(".md"):
                out.append((f"{kind}/{p.name}", p.read_text(encoding="utf-8")))
    return out


# task-H1.b AC-2's one new pattern: a role line ("You are ...") that names a project. At ff16ad49
# `ch-security-auditor.md:29` read "You are a security auditor for refmatrix"; a core that says
# so is wrong in every other project. Only the ROLE line is read for the name: the read-only
# refmatrix MCP tools a core lists are the package's own, never a project fact.
_PROJECT_NAMES = ("refmatrix", "cat-herder")
_ROLE_LINE = re.compile(r"^[\s>*_-]*You are\b")
_NAMES_A_PROJECT = re.compile(r"(?i)\b(" + "|".join(map(re.escape, _PROJECT_NAMES)) + r")\b")
ROLE_NAMES_A_PROJECT = "a role line that names a project"
# ch-bsd h1b-r1 S-2: a ruling or question id of THIS repo's ledger (`L216`, `Q92`) is a
# dangling citation in every other project. Two to four digits, standing alone.
_LQ_ID = re.compile(r"(?<![\w-])[LQ]\d{2,4}(?![\w-])")
LQ_ID = "a ruling or question id (L-row / Q-row)"
# No exemption since bsd-pass r4 (2026-11-29): the one the r1 fold ruled (ch-bsd's
# `#severity-levels`, held byte-identical to base for its `L213`) went when I1.d moved the table
# to `bsd-pass` and r4 made that section a pointer with no L/Q id.


def section_line_numbers(text: str, anchor: str) -> "set[int]":
    """1-based line numbers of the section whose heading carries `{#anchor}`: the heading and
    every line up to the next heading of the same or a higher level (fenced code skipped)."""
    lines = text.splitlines()
    out: "set[int]" = set()
    level = None
    fence = False
    for i, ln in enumerate(lines, 1):
        if ln.lstrip().startswith("```"):
            fence = not fence
        m = None if fence else re.match(r"^(#{1,6})[ \t]", ln)
        if level is None:
            if m and ln.rstrip().endswith("{#" + anchor + "}"):
                level = len(m.group(1))
                out.add(i)
            continue
        if m and len(m.group(1)) <= level:
            break
        out.add(i)
    return out


def project_specifics(name: str, text: str) -> "list[str]":
    """`name:line: pattern` for every line of `text` that carries a project-specific form, and
    `name:line: a role line that names a project` for a `You are ...` line naming one."""
    out = []
    for i, line in enumerate(text.splitlines(), 1):
        out += [f"{name}:{i}: {pat}" for pat in _PROJECT_SPECIFIC if pat in line]
        if _ROLE_LINE.match(line) and _NAMES_A_PROJECT.search(line):
            out.append(f"{name}:{i}: {ROLE_NAMES_A_PROJECT}")
        if _LQ_ID.search(line):
            out.append(f"{name}:{i}: {LQ_ID}")
    return out


def _required_packaged() -> "set[str]":
    """Every agent and command `rmx init` must ship after H1.b (H1.a's nine; H1.b's 12 + 13)."""
    return ({"agents/gmd-curator.md"} | {f"agents/{r}.md" for r in _iu.CORE_ROLES}
            | {f"commands/{c}.md" for c in _iu.SDD_COMMANDS + _iu.SESSION_COMMANDS
               + _iu.USER_COMMANDS})


def _packaged_skills() -> "list[tuple[str, str]]":
    """(path under templates/, text) for every packaged skill: `skills/<name>/SKILL.md` and a
    practice's `practices/<p>/skills/<name>/SKILL.md`, read through `importlib.resources`.

    agent-defs fold (the lead's diff read, 2026-11-29): the project-specifics guard read agents
    and commands only, so the brief skill shipped a ruling id (L362) and this repo's agent table
    to every consumer unseen. A packaged skill is as project-neutral as a core."""
    tree = _iu.packaged_tree(("skills", "practices"))
    return sorted((rel, data.decode("utf-8")) for rel, data in tree.items()
                  if rel.endswith("/SKILL.md"))


# The skills every install ships (an empty skill set would pass the guard vacuously).
_REQUIRED_SKILLS = ("skills/brief/SKILL.md", "skills/bsd-pass/SKILL.md",
                    "skills/self-audit/SKILL.md",
                    "practices/tdd/skills/dispatch-red-green/SKILL.md")


@pytest.mark.repo_guard("code", "process")
def test_packaged_templates_hold_no_project_specifics():
    files = _packaged_markdown() + _packaged_skills()
    names = {n for n, _ in files}
    # the nine files both installers ship (H1.a), the cores and the SDD commands (H1.b AC-2),
    # and the packaged skills (agent-defs fold); an empty package would pass vacuously
    missing = sorted((_required_packaged() | set(_REQUIRED_SKILLS)) - names)
    hits = [h for n, t in files for h in project_specifics(n, t)]
    assert not missing and not hits, (
        f"packaged files missing: {missing}\n"
        "packaged agent/command/skill text names one workstation or project; write it neutrally "
        "or move it to the project's overlay or profile:\n" + "\n".join(hits))


@pytest.mark.repo_guard("code", "process")
@pytest.mark.parametrize("line,pattern", [
    ("Effort by role, as ruled in L362.", None),
    ("Deploy: see ~/refmatrix/somewhere.", "~/refmatrix")])
def test_project_specifics_guard_reads_packaged_skills(line, pattern):
    """The fold's must-fail case: a line planted in a real packaged skill (the brief) is
    reported on that line, as in a core; the guard's file set holds the skills."""
    files = dict(_packaged_skills())
    name = "skills/brief/SKILL.md"
    assert name in files, f"{name} is not read as a packaged skill: {sorted(files)}"
    planted = files[name] + f"\n{line}\n"
    n = len(planted.splitlines())
    want = f"{name}:{n}: {pattern or LQ_ID}"
    assert want in project_specifics(name, planted), project_specifics(name, planted)


_PLANTED_SPECIFICS = (
    [pytest.param(f"Deploy: see {p}/somewhere.", p, id=p) for p in _PROJECT_SPECIFIC]
    # H1.b AC-2: the role line, in the three shapes the repo's files had at ff16ad49, and the
    # two lines that must NOT be reported (a neutral role line; the package's own MCP tools)
    + [pytest.param("You are a security auditor for refmatrix — assessing the full surface.",
                    ROLE_NAMES_A_PROJECT, id="role-for-project"),
       pytest.param("You are a test engineer for the **refmatrix** project.",
                    ROLE_NAMES_A_PROJECT, id="role-bold-project"),
       pytest.param("You are the gap-master — enforcer of completeness for `refmatrix`.",
                    ROLE_NAMES_A_PROJECT, id="role-code-project"),
       pytest.param("You are a test engineer for the project.", None, id="role-neutral"),
       pytest.param("Use the read-only refmatrix MCP tools (`rmx_context`, `rmx_query`).", None,
                    id="mcp-tools-line"),
       # S-2: the L-row / Q-row id, and what must not read as one
       pytest.param("no unaddressed finding is lost between runs (L216, 2026-11-24).", LQ_ID,
                    id="l-row"),
       pytest.param("write a Prior knowledge line (Q92 = a; the value sets).", LQ_ID,
                    id="q-row"),
       pytest.param("A warm L2 cache and a Q1 review; HL216 is a part number.", None,
                    id="lq-lookalikes")])


@pytest.mark.parametrize("line,pattern", _PLANTED_SPECIFICS)
def test_project_specifics_guard_fails_on_a_planted_line(line, pattern):
    """AC-1's must-fail case (H1.a; H1.b AC-2 adds the role line): one planted line in a packaged
    file's real text is reported, for every form the guard claims to check; the two lines a
    neutral core may carry are not."""
    name, text = _packaged_markdown()[0]
    planted = text + f"\n{line}\n"
    n = len(planted.splitlines())
    on_planted_line = [h for h in project_specifics(name, planted)
                       if h.startswith(f"{name}:{n}: ")]
    assert on_planted_line == ([f"{name}:{n}: {pattern}"] if pattern else [])


@pytest.mark.parametrize("where,reported", [("before-the-section", True),
                                             ("inside-the-section", True),
                                             ("after-the-section", True)])
def test_lq_row_is_reported_in_and_around_ch_bsds_severity_section(where, reported):
    """S-2 with no exemption (bsd-pass r4): ch-bsd's `#severity-levels` section is a pointer,
    so an L-row planted inside it is reported like one on the line before its heading or on
    the first line of the next section (the r1 fold's exemption is gone)."""
    files = dict(_packaged_markdown())
    name = "agents/ch-bsd.md"
    assert name in files, f"{name} is not packaged"
    text = files[name]
    sec = section_line_numbers(text, "severity-levels")
    assert sec, f"{name} has no {{#severity-levels}} section"
    lines = text.splitlines()
    at = {"before-the-section": min(sec) - 1,          # 0-based index of the heading line
          "inside-the-section": min(sec) + 1,          # after the heading and one more line
          "after-the-section": max(sec) + 1}[where]    # just after the next section's heading
    lines.insert(at, "Planted: decided in L999, 2026-11-26.")
    planted = "\n".join(lines) + "\n"
    hits = [h for h in project_specifics(name, planted) if h == f"{name}:{at + 1}: {LQ_ID}"]
    assert bool(hits) is reported, (where, project_specifics(name, planted))


# ---- H1.b AC-1: no packaged agent or command names a stack (ADR-0007 #composition-rules) ----
#
# A core holds the role's method, its rubric and its outputs; a passage that names a stack goes
# to a pack cell (task-H1.b #d2, #d4). The seed list is the spec's 19-pattern measurement
# (#m-stack): over this repo's unedited agent files and SDD commands at 71e343df it reads 86
# lines (65 in 10 agent files, 21 in 3 commands; AC-1's RED). Each entry: (pattern, a word it
# matches, planted by the must-fail case). Every packaged pack name joins the list
# (`pack:<name>`, a whole word in any case): a stack with a pack is a stack word by definition.

STACK_TERM_SEED = (
    (r"[Dd]ocker", "Docker"), (r"[Cc]ontainer", "container"), (r"pytest", "pytest"),
    (r"[Vv]itest", "Vitest"), (r"[Pp]laywright", "Playwright"), (r"jsdom", "jsdom"),
    (r"FastAPI|fastapi", "FastAPI"), (r"JWT|jwt_", "JWT"), (r"\bnpm\b", "npm"),
    (r"pip-audit", "pip-audit"), (r"\bPython\b", "Python"), (r"[Pp]ostgres", "Postgres"),
    (r"\.tsx", "App.tsx"), (r"monkeypatch", "monkeypatch"), (r"unittest", "unittest"),
    (r"cProfile", "cProfile"), (r"\.venv", ".venv"), (r"useQuery", "useQuery"),
    (r"GraphQL|resolver", "GraphQL"),
    # ch-bsd h1b-r1 S-1: the mock forms moved out of ch-bsd into the python and node cells
    (r"@patch", "@patch"), (r"MagicMock", "MagicMock"),
    (r"dependency_overrides", "dependency_overrides"), (r"vi\.mock", "vi.mock"),
)


def packaged_pack_names() -> "list[str]":
    """The stack of every packaged pack file (`rules/stack-<x>.md`, `skills/<role>-<x>/`)."""
    roles = _iu.packaged_agent_names()
    return sorted({stack for _, stack in _iu.pack_files(_iu.packaged_tree(), roles).values()})


# Lead ruling (2026-11-26, on build-h1b's report): a pack name that is also ordinary vocabulary
# is not itself a term. Each pack has a term list: its name by default, or the forms it
# declares here. `node` is GMD's word for a graph node ("Node ID", "a new GMD node",
# "pseudocode/ node"), so the node pack is read by its stack forms. H1.d owns the pack names
# and may move a pack's forms into its rule half's frontmatter.
PACK_TERM_FORMS = {"node": ("Node.js", "node_modules", "package.json", "npm")}


def pack_terms(name: str) -> "tuple[str, ...]":
    """The forms that name pack `name`'s stack in text: its declared forms, else its name."""
    return PACK_TERM_FORMS.get(name, (name,))


def stack_terms(pack_names: "list[str] | None" = None) -> "list[tuple[str, re.Pattern]]":
    """(label, regex): the seed list, then `pack:<name>` for each form of every packaged pack
    (`pack_names` replaces the packaged set: the ruling's own must-fail case). A form is a whole
    word in any case."""
    names = packaged_pack_names() if pack_names is None else pack_names
    terms = [(pat, re.compile(pat)) for pat, _ in STACK_TERM_SEED]
    terms += [(f"pack:{n}", re.compile(r"(?i)(?<![\w-])" + re.escape(form) + r"(?![\w-])"))
              for n in names for form in pack_terms(n)]
    return terms


def stack_term_hits(name: str, text: str, terms) -> "list[str]":
    """`name:line: label` for every line of `text` and every term it matches."""
    return [f"{name}:{i}: {label}" for i, line in enumerate(text.splitlines(), 1)
            for label, rx in terms if rx.search(line)]


def missing_cores_and_commands(names) -> "list[str]":
    """The twelve cores and thirteen SDD commands (H1.b) absent from the packaged `names`."""
    return sorted(({f"agents/{r}.md" for r in _iu.CORE_ROLES}
                   | {f"commands/{c}.md" for c in _iu.SDD_COMMANDS}) - set(names))


@pytest.mark.repo_guard("code", "process")
def test_packaged_agents_and_commands_hold_no_stack_term():
    files = _packaged_markdown()
    names = {n for n, _ in files}
    missing = missing_cores_and_commands(names)
    terms = stack_terms()
    hits = [h for n, t in files for h in stack_term_hits(n, t, terms)]
    assert not missing and not hits, (
        f"packaged cores/commands missing: {missing}\n"
        f"{len(hits)} stack-term line(s) in packaged agents and commands; move each passage to "
        "a pack cell (templates/skills/<role>-<stack>/) or the project's overlay "
        "(task-H1.b #d2):\n" + "\n".join(hits))


@pytest.mark.parametrize("absent", ["agents/ch-builder.md", "agents/general-purpose.md",
                                    "commands/ch-test-gen.md"])
def test_missing_core_guard_fails_on_a_planted_omission(absent, tmp_path):
    """The missing-file half of AC-1, shown to fail (bug-330: the `|`/`-` precedence bug
    reported every core missing, so the check had only ever failed by that bug). A sandboxed
    copy of the real templates dir reads complete; with ONE core or command file deleted from
    it, the guard names exactly that file."""
    import shutil
    templates = tmp_path / "templates"
    shutil.copytree(_iu.TEMPLATES, templates,
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    names = {n for n, _ in _packaged_markdown(templates)}
    assert missing_cores_and_commands(names) == [], "the unplanted package is incomplete"
    (templates / absent).unlink()
    names = {n for n, _ in _packaged_markdown(templates)}
    assert absent not in names, f"{absent} is still read after its file was deleted"
    assert missing_cores_and_commands(names) == [absent]


# ---- bsd-0900 S3 (bug-409): the dispatch graph the packaged texts form ------------------------
#
# agent-defs' census (`ccc8b9f1`) swapped every `general-purpose` dispatch to a ch-* type, and
# inside ch-doc-writer the swap was its own type: each instance, told "You MUST leverage
# sub-agents aggressively", fired more of itself, bounded only by the harness depth. The guard
# reads every packaged instruction text (agents, commands, skills, triggers, checks, rules and
# the practice packs; the body, not the frontmatter's test fixtures), builds who-dispatches-whom,
# and fails a type that dispatches itself, a cycle (a recursion through two or more types), and
# a named type that does not exist. A dispatch is named by `Task(<type>`, `subagent_type:
# <type>`, an `@<kebab-type>` mention, "dispatch(es|ing) [a|the|...] **<type>**", or the first
# cell of a row in a table headed `Sub-Agent Type` / `Subagent` / `Agent`. The dispatcher is the
# agent file's `name:`, a skill's or trigger's bound agents (`who: agent:<x>`), else the lead
# (which no agent dispatches, so the lead never closes a cycle). A type exists when it is a
# packaged agent or one of Claude Code's own (`Explore`, `Plan`).

_BUILTIN_AGENT_TYPES = ("Explore", "Plan")
_TYPE_NAME = r"[A-Za-z][A-Za-z0-9_-]*"
_DISPATCH_FORMS = (
    ("Task(", re.compile(rf"\bTask\(\s*({_TYPE_NAME})")),
    ("subagent_type", re.compile(rf"\bsubagent_type\b[\"']?\s*[:=]\s*[\"']?({_TYPE_NAME})")),
    ("@", re.compile(r"(?<![\w.@/])@([a-z][a-z0-9]*(?:-[a-z0-9]+)+)")),
    ("dispatch", re.compile(rf"\b[Dd]ispatch(?:es|ing)?\s+(?:(?:an?|the|one|each|every|more|"
                            rf"another|background)\s+)*[*`]+@?({_TYPE_NAME})[*`]+")),
)
_DISPATCH_TABLE_HEADS = ("sub-agent type", "subagent", "subagent type", "agent")
_DISPATCH_TABLE_ROW = re.compile(rf"^\|\s*\*\*@?({_TYPE_NAME})\*\*")
_AGENT_FILE = re.compile(r"(^|/)agents/[^/]+\.md$")


def _packaged_instruction_texts() -> "dict[str, str]":
    """{path under templates/: text} of every packaged instruction file (`.md`)."""
    tree = _iu.packaged_tree(("agents", "commands", "skills", "triggers", "checks", "rules",
                              "practices"))
    return {rel: data.decode("utf-8") for rel, data in tree.items() if rel.endswith(".md")}


def _split_frontmatter(text: str) -> "tuple[str, str, int]":
    """(frontmatter, body, the body's first line number)."""
    if text.startswith("---\n"):
        end = text.find("\n---\n", 4)
        if end != -1:
            head = text[: end + 5]
            return head, text[end + 5:], head.count("\n") + 1
    return "", text, 1


def _dispatchers(rel: str, head: str) -> "list[str]":
    if _AGENT_FILE.search(rel):
        m = re.search(r"^name:\s*[\"']?([A-Za-z0-9_-]+)", head, re.M)
        return [m.group(1) if m else Path(rel).stem]
    return sorted(set(re.findall(r"who:\s*[\"']?agent:([A-Za-z0-9_-]+)", head))) or ["lead"]


def _dispatch_graph(files: "dict[str, str]") -> "tuple[set[str], list[tuple[str, str, str]]]":
    """(the types that exist, [(dispatcher, named type, `rel:line (form)`)])."""
    known = set(_BUILTIN_AGENT_TYPES)
    edges = []
    for rel, text in sorted(files.items()):
        head, body, first = _split_frontmatter(text)
        srcs = _dispatchers(rel, head)
        if _AGENT_FILE.search(rel):
            known.update(srcs)
        table = False
        for i, line in enumerate(body.splitlines(), first):
            named = [(m.group(1), form) for form, rx in _DISPATCH_FORMS for m in rx.finditer(line)]
            if line.startswith("|"):
                cell = line.strip("|").split("|")[0].strip().strip("*").lower()
                if not table and cell in _DISPATCH_TABLE_HEADS:
                    table = True
                elif table and _DISPATCH_TABLE_ROW.match(line):
                    named.append((_DISPATCH_TABLE_ROW.match(line).group(1), "table"))
            else:
                table = False
            edges += [(s, t, f"{rel}:{i} ({form})") for s in srcs for t, form in named]
    return known, edges


def dispatch_problems(files: "dict[str, str]") -> "list[str]":
    """Every self-dispatch, cycle and unknown type of the packaged texts' dispatch graph."""
    known, edges = _dispatch_graph(files)
    out = [f"{w}: {s} names unknown type {t!r}" for s, t, w in edges if t not in known]
    out += [f"{w}: {t} dispatches itself" for s, t, w in edges if s == t]
    adj: "dict[str, dict[str, str]]" = {}
    for s, t, w in edges:
        if s != t and s != "lead" and t in known:
            adj.setdefault(s, {}).setdefault(t, w)
    said: set = set()

    def walk(node: str, path: "list[str]") -> None:
        for nxt in sorted(adj.get(node, {})):
            if nxt in path:
                cyc = path[path.index(nxt):] + [nxt]
                if frozenset(cyc) not in said:
                    said.add(frozenset(cyc))
                    out.append("cycle: " + " -> ".join(cyc) + " ("
                               + "; ".join(adj[a][b] for a, b in zip(cyc, cyc[1:])) + ")")
            else:
                walk(nxt, path + [nxt])

    for n in sorted(adj):
        walk(n, [n])
    return out


@pytest.mark.repo_guard("code", "process")
def test_packaged_dispatch_graph_has_no_self_dispatch_cycle_or_unknown_type():
    """bsd-0900 S3 (bug-409), the class: no packaged type dispatches itself, no dispatch cycle,
    every named type exists. The graph is read from the real package and is not empty (the
    census reads ch-doc-writer's Explore dispatch and ch-work-summary's subagent table).
    ch-doc-writer 1.1.0 (`ccc8b9f1`): it dispatches itself (`Task(ch-doc-writer, ...)`, its
    tables), names four types that do not exist (`code-reviewer`, `security-auditor`,
    `test-engineer`, `docs-writer`), and ch-code-reviewer and ch-security-auditor each invoke
    the other (`@...` in their Collaboration tables)."""
    files = _packaged_instruction_texts()
    assert {"agents/ch-doc-writer.md", "skills/brief/SKILL.md",
            "practices/tdd/skills/dispatch-red-green/SKILL.md"} <= set(files), sorted(files)
    _known, edges = _dispatch_graph(files)
    pairs = {(s, t) for s, t, _w in edges}
    assert {("ch-doc-writer", "Explore"), ("ch-work-summary", "ch-doc-writer")} <= pairs, (
        f"the census reads too little of the package: {sorted(pairs)}")
    problems = dispatch_problems(files)
    assert not problems, (
        f"{len(problems)} dispatch-graph problem(s) in the packaged texts (a self-dispatch or a "
        "cycle recurses until the harness depth limit; an unknown type fails at dispatch):\n"
        + "\n".join(problems))


_DISPATCH_PLANTS = [
    pytest.param({"agents/ch-architect.md": 'Task(ch-architect, run_in_background=true): "x"'},
                 "agents/ch-architect.md:{n} (Task(): ch-architect dispatches itself", id="self"),
    pytest.param({"agents/ch-architect.md": 'Task(ch-alignment, run_in_background=true): "x"',
                  "agents/ch-alignment.md": "When stuck, dispatch **ch-architect**."},
                 "cycle: ch-alignment -> ch-architect -> ch-alignment", id="cycle"),
    *[pytest.param({"agents/ch-builder.md": line},
                   f"agents/ch-builder.md:{{n}} ({form}): ch-builder names unknown "
                   "type 'docs-writer'", id=f"unknown-{form}")
      for form, line in (("Task(", 'Task(docs-writer, run_in_background=true): "x"'),
                         ("subagent_type", "Launch it with `subagent_type: docs-writer`."),
                         ("@", "Ask @docs-writer for a prose pass."),
                         ("dispatch", "Then dispatch a **docs-writer** for the prose."),
                         ("table", "| Agent | Why |\n|---|---|\n| **docs-writer** | prose |"))],
    pytest.param({"skills/brief/SKILL.md": 'Task(docs-writer, run_in_background=true): "x"'},
                 "skills/brief/SKILL.md:{n} (Task(): lead names unknown type 'docs-writer'",
                 id="unknown-in-a-lead-skill"),
]


@pytest.mark.repo_guard("code", "process")
@pytest.mark.parametrize("plants,want", _DISPATCH_PLANTS)
def test_dispatch_graph_guard_fails_on_a_planted_dispatch(plants, want):
    """The guard's must-fail cases, planted in the real packaged texts: a self-dispatch, a
    two-type cycle, and an unknown type in each form the guard reads (and in a skill the lead
    runs). Each planted line is reported, at its line, under its form."""
    files = _packaged_instruction_texts()
    n = None
    for rel, line in plants.items():
        assert rel in files, rel
        files[rel] = files[rel].rstrip("\n") + "\n\n" + line + "\n"
        n = len(files[rel].splitlines())
    problems = dispatch_problems(files)
    assert want.format(n=n) in problems or any(p.startswith(want.format(n=n))
                                               for p in problems), (
        f"the planted dispatch was not reported: want {want.format(n=n)!r}\n" + "\n".join(problems))


_PLANT_CORE = "agents/ch-builder.md"
_TERM_PLANTS = ([pytest.param(pat, sample, id=pat) for pat, sample in STACK_TERM_SEED]
                + [pytest.param(f"pack:{n}", form, id=f"pack:{n}={form}")
                   for n in packaged_pack_names() for form in pack_terms(n)])


@pytest.mark.repo_guard("code", "process")
@pytest.mark.parametrize("label,sample", _TERM_PLANTS)
def test_stack_term_guard_fails_on_a_planted_line(label, sample):
    """AC-1's must-fail case: each term, planted on one line in the middle of a real core, is
    reported on that line; the core is otherwise clean, so nothing else is."""
    files = dict(_packaged_markdown())
    assert _PLANT_CORE in files, f"{_PLANT_CORE} is not packaged; it has {sorted(files)}"
    lines = files[_PLANT_CORE].splitlines()
    at = len(lines) // 2
    lines.insert(at, f"Planted: the {sample} step runs first.")
    hits = stack_term_hits(_PLANT_CORE, "\n".join(lines) + "\n", stack_terms())
    on_line = [h for h in hits if h.startswith(f"{_PLANT_CORE}:{at + 1}: ")]
    assert f"{_PLANT_CORE}:{at + 1}: {label}" in on_line, (label, hits)
    assert set(hits) == set(on_line), f"the core carries stack terms off the planted line: {hits}"


_PACK_FORM_PLANTS = [
    ("Run `rm -rf node_modules` first.", "pack:node"),
    ("The service is a Node.js app.", "pack:node"),
    ("Read package.json for its scripts.", "pack:node"),
    ("Build the docker image.", "pack:docker"),
    ("Node ID. Stable address. Don't rename casually.", None),
    ("File a new GMD node for the synthesis.", None),
    ("Read the pseudocode/ node for the ADR.", None),
]


@pytest.mark.repo_guard("code", "process")
@pytest.mark.parametrize("line,label", _PACK_FORM_PLANTS,
                         ids=[c[0][:28] for c in _PACK_FORM_PLANTS])
def test_stack_term_guard_reads_a_pack_by_its_forms(line, label):
    """The lead's ruling on `node`: with the node and docker packs shipped, a real node stack
    form is reported as `pack:node`, a bare pack name with no declared forms is its own term,
    and GMD's "node" is not a stack word. Independent of what is packaged today."""
    labels = {lab for lab, rx in stack_terms(pack_names=["docker", "node"]) if rx.search(line)
              and lab.startswith("pack:")}
    assert labels == ({label} if label else set()), (line, labels)


# ---- H1.b AC-3: one preamble per core (#d5) ------------------------------------------------
#
# Each core keeps `#project-profile` as its preamble: the marker line where H1.c renders the
# practice stance and the profile pointer. Since task-H1.c D4 the overlay arrives by preload (the
# `<role>-local` skill), so no core names `.local.md` at all (AC-7; ADR-0007 #removal-order). `skills:` is generated (H1.c) and written by
# hand only in installed files (I1.d #preloads), never in a core.

STANCE_MARKER = "<!-- rmx:practice-stance -->"
# bug-642: the marker where the render writes the fallback naming each preloaded skill
PRELOADS_MARKER = "<!-- rmx:preloads -->"
_HEADING = re.compile(r"^(#{1,6})[ \t]")
_PREAMBLE_AGENTS = ("gmd-curator",) + _iu.CORE_ROLES


def overlay_line(role: str) -> str:
    """L332 (1): the canonical overlay line, verbatim, for `role`."""
    return (f"If your preloaded skills do not include `{role}-local` and "
            f"`.claude/agents/{role}.local.md` exists, read it first.")



# L332 (1), F2 as ruled (lead, 2026-11-29): the ch-bsd core names `bsd-pass/SKILL.md` exactly
# once, in I1.d's pointer sentence with the uncomposed fallback folded in (closes i1d-r1-S2's
# uncomposed half). The fallback may wrap, so it is matched with whitespace collapsed.
BSD_PASS_PATH = "bsd-pass/SKILL.md"
BSD_PASS_FALLBACK = "if it is not preloaded, Read `.claude/skills/bsd-pass/SKILL.md` first"


def preamble_problems(role: str, text: str) -> "list[str]":
    """What is wrong with `text`'s preamble as the core of `role` (empty when it is right)."""
    lines = text.splitlines()
    fm_end = 0
    if lines and lines[0] == "---":
        fm_end = next((i for i in range(1, len(lines)) if lines[i] == "---"), 0)
    problems = []
    if any(re.match(r"skills\s*:", ln) for ln in lines[1:fm_end]):
        problems.append("a `skills:` key in the frontmatter")
    start = level = None
    in_fence = False
    end = len(lines)
    for i in range(fm_end + 1 if fm_end else 0, len(lines)):
        if lines[i].lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        m = None if in_fence else _HEADING.match(lines[i])
        if not m:
            continue
        if start is None and lines[i].rstrip().endswith("{#project-profile}"):
            start, level = i, len(m.group(1))
        elif start is not None and len(m.group(1)) <= level:
            end = i
            break
    section = range(start + 1, end) if start is not None else range(0)
    if start is None:
        problems.append("no `{#project-profile}` section")
    marks = [i for i, ln in enumerate(lines) if "rmx:practice-stance" in ln]
    if len(marks) != 1 or lines[marks[0]].strip() != STANCE_MARKER:
        problems.append(f"{len(marks)} practice-stance marker line(s); want exactly one "
                        f"`{STANCE_MARKER}`")
    elif marks[0] not in section:
        problems.append("the practice-stance marker is outside #project-profile")
    # bug-642: a named teammate gets no preloaded skill body, so every core carries ONE preloads
    # marker in its preamble, where the render names each skill of its `skills:` line
    pre = [i for i, ln in enumerate(lines) if "rmx:preloads" in ln]
    if len(pre) != 1 or lines[pre[0]].strip() != PRELOADS_MARKER:
        problems.append(f"{len(pre)} preloads marker line(s); want exactly one "
                        f"`{PRELOADS_MARKER}`")
    elif pre[0] not in section:
        problems.append("the preloads marker is outside #project-profile")
    # L332 (1), amending task-H1.c AC-7 (bsd-h1c1 r1 B1): until H1.f composes the last
    # consumer, every core carries ONE canonical overlay line, right in both modes (a composed
    # agent has `<role>-local` preloaded and skips it; an uncomposed one reads the file). Any
    # other `.local.md` mention is a problem, and so is a missing or reworded canonical line.
    want = overlay_line(role)
    local = [i for i, ln in enumerate(lines) if ".local.md" in ln]
    canonical = [i for i in local if want in lines[i] and lines[i].count(".local.md") == 1]
    other = [i for i in local if i not in canonical]
    if other:
        problems.append(f"`.local.md` named on {len(other)} line(s) other than the canonical "
                        f"overlay line (L332): {[lines[i].strip()[:60] for i in other]}")
    if len(canonical) != 1:
        problems.append(f"{len(canonical)} canonical overlay line(s); want exactly one: {want!r}")
    if role == "ch-bsd":
        n = text.count(BSD_PASS_PATH)
        if n != 1:
            problems.append(f"`{BSD_PASS_PATH}` named {n} time(s) in the ch-bsd core; want one "
                            "sentence (L332 F2)")
        elif BSD_PASS_FALLBACK not in " ".join(text.split()):
            problems.append(f"the ch-bsd core lacks the bsd-pass fallback: {BSD_PASS_FALLBACK!r}")
    if start is not None and not any("PROJECT_PROFILE.md" in lines[i] for i in section):
        problems.append("#project-profile does not point at `.claude/PROJECT_PROFILE.md`")
    return problems


@pytest.mark.parametrize("role", _PREAMBLE_AGENTS)
def test_core_preamble(role):
    files = dict(_packaged_markdown())
    name = f"agents/{role}.md"
    assert name in files, f"{name} is not packaged"
    problems = preamble_problems(role, files[name])
    assert not problems, f"{name}: " + "; ".join(problems)


# L362 (effort by role) and L363 (agent-defs): the effort a packaged core starts at, from its
# frontmatter (a subagent does not inherit the session's effort), and the tools a role must not
# hold. L390 (2026-11-30): every packaged core states its effort (the ones unset before are
# `high`); ch-bsd, ch-architect, ch-performance-tuner and ch-security-auditor run at xhigh, the
# builder at high, the runner at medium. The runner changes no file but its copied log, so it
# holds no editing tool and dispatches no agent.
_CORE_EFFORT = {"ch-alignment": "high", "ch-architect": "xhigh", "ch-bsd": "xhigh",
                "ch-builder": "high", "ch-code-reviewer": "high", "ch-doc-writer": "high",
                "ch-performance-tuner": "xhigh", "ch-runner": "medium",
                "ch-security-auditor": "xhigh",
                "ch-work-summary": "high", "general-purpose": "high", "gmd-curator": "high"}
_CORE_NO_TOOLS = {"ch-runner": ("Write", "Edit", "MultiEdit", "NotebookEdit", "Task", "Agent")}


def effort_problems(role: str, text: str) -> "list[str]":
    """What is wrong with `text`'s frontmatter `effort:` and `tools:` for `role` (L362)."""
    fm = text.split("\n---\n", 1)[0] if text.startswith("---\n") else ""
    m = re.search(r"^effort:\s*(\S+)\s*$", fm, re.M)
    out = []
    if (m.group(1) if m else None) != _CORE_EFFORT[role]:
        out.append(f"effort {m.group(1) if m else None!r}; want {_CORE_EFFORT[role]!r}")
    t = re.search(r"^tools:\s*\[?(.*?)\]?\s*$", fm, re.M)   # a flow list or a bare one
    tools = {x.strip().strip("'\"") for x in t.group(1).split(",")} if t else set()
    if not tools:
        out.append("no `tools:` list")
    held = sorted(tools & set(_CORE_NO_TOOLS.get(role, ())))
    if held or ("*" in tools and role in _CORE_NO_TOOLS):
        out.append(f"holds {held or ['*']}, which this role must not")
    return out


@pytest.mark.parametrize("role,plant", [(r, None) for r in sorted(_CORE_EFFORT)]
                         + [("ch-bsd", "effort-high"), ("ch-runner", "tool-edit")])
def test_core_effort_by_role(role, plant):
    files = dict(_packaged_markdown())
    name = f"agents/{role}.md"
    assert name in files, f"{name} is not packaged"
    text = files[name]
    if plant == "effort-high":
        text = re.sub(r"(?m)^effort:.*$", "effort: high", text, count=1)
    elif plant == "tool-edit":
        text = text.replace("tools: [Read,", "tools: [Read, Edit,", 1)
    problems = effort_problems(role, text)
    assert bool(problems) is (plant is not None), f"{name}: {problems}"


def _plant_preamble(text: str, plant: str) -> str:
    lines = text.splitlines()
    role = _PLANT_CORE[7:-3]
    if plant == "local-md-at-end":
        lines.append("Project specifics go in the `.local.md` overlay.")
    elif plant == "canonical-removed":
        lines = [ln for ln in lines if overlay_line(role) not in ln]
    elif plant == "bsd-pass-twice":
        lines.append(f"If it is not preloaded, Read `.claude/skills/{BSD_PASS_PATH}` first.")
    elif plant == "bsd-pass-fallback-reworded":
        # the path stays named once; only the fallback's words go (it may wrap: match across
        # line breaks)
        joined = re.sub(r"if\s+it\s+is\s+not\s+preloaded,\s+Read", "you may read",
                        "\n".join(lines), flags=re.IGNORECASE)
        lines = joined.split("\n")
    elif plant == "bsd-pass-removed":
        lines = [ln.replace(f"`.claude/skills/{BSD_PASS_PATH}`", "the skill").replace(
            BSD_PASS_PATH, "the skill") for ln in lines]
    elif plant == "canonical-twice":
        at = next(i for i, ln in enumerate(lines) if overlay_line(role) in ln)
        lines.insert(at + 1, overlay_line(role))
    elif plant == "local-md-in-preamble":
        at = next(i for i, ln in enumerate(lines) if ln.strip() == STANCE_MARKER)
        lines.insert(at + 1, f"If `.claude/agents/{_PLANT_CORE[7:-3]}.local.md` exists, read it.")
    elif plant == "local-md-in-frontmatter":
        lines.insert(1, "overlay: .claude/agents/x.local.md")
    elif plant == "missing-marker":
        lines = [ln for ln in lines if ln.strip() != STANCE_MARKER]
    elif plant == "marker-outside":
        lines = [ln for ln in lines if ln.strip() != STANCE_MARKER] + ["", STANCE_MARKER]
    elif plant == "missing-preloads-marker":
        lines = [ln for ln in lines if ln.strip() != PRELOADS_MARKER]
    elif plant == "skills-line":
        close = lines.index("---", 1)
        lines.insert(close, "skills: [self-audit, lane-verify]")
    else:
        raise AssertionError(plant)
    return "\n".join(lines) + "\n"


_PREAMBLE_PLANTS = {
    # task-H1.c AC-7: a `.local.md` line anywhere in a core fails the guard
    # task-H1.c AC-7 as amended by L332 (1): any `.local.md` line other than the canonical
    # overlay line fails the guard; the canonical line is required exactly once
    "local-md-at-end": "`.local.md` named on 1 line(s) other than the canonical",
    "local-md-in-preamble": "`.local.md` named on 1 line(s) other than the canonical",
    "local-md-in-frontmatter": "`.local.md` named on 1 line(s) other than the canonical",
    "canonical-removed": "0 canonical overlay line(s)",
    "canonical-twice": "2 canonical overlay line(s)",
    # L332 F2: on the ch-bsd core, one bsd-pass sentence; a second copy and a removal both fail
    "bsd-pass-twice": "`bsd-pass/SKILL.md` named 2 time(s)",
    "bsd-pass-removed": "`bsd-pass/SKILL.md` named 0 time(s)",
    "bsd-pass-fallback-reworded": "the ch-bsd core lacks the bsd-pass fallback",
    "missing-marker": "0 practice-stance marker line(s)",
    "marker-outside": "the practice-stance marker is outside #project-profile",
    "skills-line": "a `skills:` key in the frontmatter",
    # bug-642: a core without the preloads marker renders no fallback for a teammate
    "missing-preloads-marker": "0 preloads marker line(s)",
}


@pytest.mark.parametrize("plant", sorted(_PREAMBLE_PLANTS))
def test_core_preamble_fails_on_a_planted_input(plant):
    """AC-3's must-fail cases on a real core: a `.local.md` line (at the end, in the preamble or
    in the frontmatter: task-H1.c AC-7), a missing marker (and one moved out of the preamble), a
    `skills:` line. Each is the one problem reported."""
    files = dict(_packaged_markdown())
    name = "agents/ch-bsd.md" if plant.startswith("bsd-pass") else _PLANT_CORE
    assert name in files, f"{name} is not packaged"
    role = name.split("/")[1][:-3]
    assert preamble_problems(role, files[name]) == [], "the unplanted core is not clean"
    problems = preamble_problems(role, _plant_preamble(files[name], plant))
    assert len(problems) == 1 and _PREAMBLE_PLANTS[plant] in problems[0], problems


def test_briefing_names_the_mcp_tool_first():
    """task-I1.d AC-6 (C12), moved by task 24.8 R3 (AC-3, red-list row 11): after `rmx
    install-hooks --apply` in a sandbox project, the generated `.refmatrix/CLAUDE.md` names the
    mod's tool `mcp__rmx__focus_note` first (the plugin `rmx`, L364: the verb's name without
    `rmx_`), and the Bash form `rmx focus note` only after it, as the fallback
    (feedback_mcp_first_agent_stm: the model as caller uses the tool). It names no "refmatrix MCP
    server": Claude Code reaches rmx through the mod (24.8 d1). HEAD: the briefing names the MCP
    server's `rmx_focus_note`."""
    from tests import instruction_units_support as u
    root, proj = u.sandbox()
    args = [a for a in u.APPLY_ARGS if a != "--no-briefing"]
    args.insert(1, "--no-git")
    r = u.rmx(root, *args)
    assert r.returncode == 0, u.out_of(r)
    briefing = root / "CLAUDE.md"
    assert briefing.is_file(), f"--apply wrote no briefing at {briefing}"
    text = briefing.read_text(encoding="utf-8")
    assert "mcp__rmx__focus_note" in text, (
        "the briefing does not name the mod tool mcp__rmx__focus_note")
    at = text.find("refmatrix MCP server")
    assert at == -1, f"the briefing still names a refmatrix MCP server: {text[at - 60:at + 60]!r}"
    mcp_at, bash_at = text.index("mcp__rmx__focus_note"), text.find("rmx focus note")
    assert bash_at != -1, "the briefing dropped the Bash form; it stays as the fallback"
    assert mcp_at < bash_at, "the briefing names the Bash form before the mod tool"
    between = text[mcp_at:bash_at].lower()
    assert any(w in between for w in ("connected", "fallback", "fall back", "not loaded",
                                      "unavailable")), (
        "the Bash form is not introduced as the fallback when the mod's tool is unavailable:\n"
        + text[mcp_at:bash_at + 40])


# ---- task-H1.c2 AC-11: the version guard (D7, L241) -----------------------------------------
#
# Every packaged agent, command, skill, rule and unit carries `metadata.version`, and
# `templates/VERSIONS.json` keeps every released (version, source_sha) per file. `--check`
# classes an installed copy by the row its source_sha equals, so the guard is: each template's
# version and source_sha equal its LAST row, and stamping a copy never changes its source_sha.
# The guard is `scripts/template-versions.py` (the one writer of the rows), run as a child on
# this checkout's templates and on planted copies of them, each of which it must fail.

_VERSION_PLANTS = ["body-edit-no-bump", "bump-no-row", "lowered-version"]


def _packaged_texts() -> "dict[str, str]":
    from importlib import resources
    root = resources.files("refmatrix.templates")
    out = {}
    for top in ("agents", "commands", "triggers", "checks", "rules", "skills", "practices"):
        def walk(node, prefix):
            for c in sorted(node.iterdir(), key=lambda q: q.name):
                if c.name in ("__init__.py", "__pycache__"):
                    continue
                if c.is_dir():
                    walk(c, f"{prefix}/{c.name}")
                elif c.name.endswith(".md"):
                    out[f"{prefix}/{c.name}"] = c.read_text(encoding="utf-8")
        if (root / top).is_dir():
            walk(root / top, top)
    return out


# bsd-h1c2 r1 S2 (bug-393): the 1.0.0 bodies 0.88.0 shipped that the current 1.0.0 replaced
# with no bump. Each has a non-last 1.0.0 row, so a pristine 0.88.0 copy reads stale.
_SEEDED_0880 = ("practices/tdd/triggers/commit-before-mutation.md",
                "practices/tdd/triggers/no-skipped-groups.md",
                "practices/tdd/triggers/test-output-to-file.md", "skills/brief/SKILL.md",
                "triggers/brief-gate.md", "triggers/find-from-root.md", "triggers/hub-start.md")
# The plants' file. They are relative to its own version (`_iu.version_above`): agent-defs
# (L363) bumped self-audit to 1.1.0 and the plants, written at its 1.0.0, failed on the version,
# not on the guard.
_PLANT_REL = "skills/self-audit/SKILL.md"
_version_above = _iu.version_above


@pytest.mark.repo_guard("code", "process")
@pytest.mark.parametrize("case", ["repo", "stamp-keeps-sha", "unreadable-table",
                                  "seeded-0880", "history-row"] + _VERSION_PLANTS)
def test_template_versions(case, tmp_path):
    """AC-11 (M12). `repo`: the script passes on this checkout, and, a second hand, every
    packaged file's (version, source_sha) is its last row, read here; the table ships as package
    data. `stamp-keeps-sha`: the stamp is `<rmx version>+<source_sha, 12 hex>` after the version
    line, and the stamped text has the template's source_sha. The plants, each on a copy of the
    templates: a body edited with no bump, a bump with no row, a lowered version; the script
    exits 1 naming the file, and `--append` refuses the first and the last, writing nothing."""
    import json as _json
    import shutil
    import tomllib

    from refmatrix import __version__, instructions
    if case == "unreadable-table":
        return _unreadable_table(tmp_path)
    if case == "seeded-0880":
        table = _json.loads((_iu.TEMPLATES / "VERSIONS.json").read_text())["files"]
        # two 1.0.0 rows: 0.88.0's body and the later one (0.89.1 then bumped five of them to
        # 1.0.1, so the 1.0.0 pair need not be the last rows)
        bad = [rel for rel in _SEEDED_0880
               if len({r["sha"] for r in table.get(rel) or [] if r["version"] == "1.0.0"}) < 2]
        assert not bad, f"S2: no earlier same-version row for 0.88.0's bodies: {bad}"
        return
    if case == "history-row":
        return _history_row(tmp_path)
    texts = _packaged_texts()
    assert len(texts) >= 60, f"only {len(texts)} packaged files were read"
    if case == "repo":
        r = _iu.versions_script()
        assert r.returncode == 0, f"the version guard fails on this checkout:\n{r.stderr}"
        table = _json.loads((_iu.TEMPLATES / "VERSIONS.json").read_text())["files"]
        bad = []
        for rel, text in texts.items():
            last = (table.get(rel) or [None])[-1]
            want = {"version": instructions.file_version(text),
                    "sha": instructions.source_sha(text)}
            if last != want:
                bad.append(f"{rel}: last row {last}, the template {want}")
        assert not bad, "templates that disagree with their last row:\n" + "\n".join(bad)
        data = tomllib.loads((_iu.REPO / "pyproject.toml").read_text())
        assert "templates/VERSIONS.json" in data["tool"]["setuptools"]["package-data"][
            "refmatrix"], "VERSIONS.json is not package data: a wheel would ship no rows"
        return
    if case == "stamp-keeps-sha":
        bad = []
        for rel, text in texts.items():
            stamped = instructions.stamp(text)
            sha = instructions.source_sha(text)
            if stamped == text:
                bad.append(f"{rel}: not stamped")
            elif instructions.stamp_of(stamped) != f"{__version__}+{sha[:12]}":
                bad.append(f"{rel}: stamp {instructions.stamp_of(stamped)!r}")
            elif instructions.source_sha(stamped) != sha:
                bad.append(f"{rel}: stamping changed its source_sha")
            elif instructions.stamp(stamped) != stamped:
                bad.append(f"{rel}: a second stamp changed the text")
        assert not bad, "\n".join(bad)
        return
    copy = tmp_path / "templates"
    shutil.copytree(_iu.TEMPLATES, copy, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    rel = _PLANT_REL
    f = copy / rel
    text = f.read_text(encoding="utf-8")
    v = instructions.file_version(text)
    assert instructions.version_key(v) is not None, f"the plant needs a semver {rel}, not {v!r}"
    if case == "body-edit-no-bump":
        f.write_text(text + "\nPLANTED: a body edit with no version bump.\n", encoding="utf-8")
        need = "no version bump"
    elif case == "bump-no-row":
        bumped = text.replace(f"  version: {v}", f"  version: {_version_above(v, 'patch')}", 1)
        assert bumped != text, f"the plant found no `  version: {v}` line in {rel}"
        f.write_text(bumped, encoding="utf-8")
        need = "has no row"
    else:
        rows = _json.loads((copy / "VERSIONS.json").read_text())
        rows["files"][rel].append({"version": _version_above(v, "minor"), "sha": "0" * 64})
        (copy / "VERSIONS.json").write_text(_json.dumps(rows, indent=2))
        need = "lower than its last row"
    table_before = (copy / "VERSIONS.json").read_bytes()
    r = _iu.versions_script("--templates", copy)
    assert r.returncode == 1, f"the guard passed a planted {case}:\n{r.stdout}{r.stderr}"
    hit = [ln for ln in r.stderr.splitlines() if rel in ln]
    assert hit and need in hit[0], f"the guard does not name {rel} and `{need}`:\n{r.stderr}"
    r = _iu.versions_script("--templates", copy, "--append")
    if case == "bump-no-row":
        assert r.returncode == 0, r.stderr
        assert _iu.versions_script("--templates", copy).returncode == 0, (
            "--append wrote the bump's row and the guard still fails")
    else:
        assert r.returncode == 1, f"--append accepted a planted {case}:\n{r.stdout}"
        assert (copy / "VERSIONS.json").read_bytes() == table_before, (
            "--append refused but rewrote VERSIONS.json")


def _unreadable_table(tmp_path) -> None:
    """`unreadable-table` (SA-7, a failure outside the parser's class): a release whose
    VERSIONS.json is not JSON. `--check` exits 1 with a `refused` line naming the file, never a
    traceback; `--apply` exits 1 naming it and writes nothing."""
    site = _iu.build_overlay_site(tmp_path / "site", ships=())
    (site / "refmatrix" / "templates" / "VERSIONS.json").write_text('{"files": [', "utf-8")
    pp = dict(PYTHONPATH=_iu.overlay_pythonpath(site))
    root, proj = _iu.sandbox()
    c = _iu.check(root, **pp)
    out = _iu.out_of(c)
    assert "Traceback" not in out, f"an unreadable VERSIONS.json is a traceback:\n{out}"
    assert c.returncode == 1 and [ln for ln in out.splitlines()
                                  if "refused" in ln and "VERSIONS.json" in ln], out
    args = [a for a in _iu.APPLY_ARGS if a != "--force"]
    args.insert(1, "--no-git")
    r = _iu.rmx(root, *args, **pp)
    out = _iu.out_of(r)
    assert r.returncode == 1 and "VERSIONS.json" in out and "Traceback" not in out, out
    assert not (proj / ".claude" / "settings.json").exists(), (
        "an --apply refused for an unreadable VERSIONS.json wrote settings.json")


def _history_row(tmp_path) -> None:
    """`history-row` (S2, bug-393): `--history` records an older body at a version the file
    already has, before its last row, so the guard still reads the template's own row last; a
    body above the last version is refused there (that is `--append`'s), and so is a history
    row the table already holds."""
    import json as _json
    import shutil

    from refmatrix import instructions
    copy = tmp_path / "templates"
    shutil.copytree(_iu.TEMPLATES, copy, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    rel = _PLANT_REL
    text = (copy / rel).read_text(encoding="utf-8")
    v = instructions.file_version(text)
    old = tmp_path / "old" / rel
    old.parent.mkdir(parents=True)
    old.write_text(text + "\nAN OLDER BODY AT THE SAME VERSION.\n", encoding="utf-8")
    table = copy / "VERSIONS.json"
    before = _json.loads(table.read_text())["files"][rel]
    last = before[-1]
    assert last["version"] == v, f"fixture: {rel}'s last row {last} is not its own {v}"
    r = _iu.versions_script("--templates", tmp_path / "old", "--versions", table, "--history")
    assert r.returncode == 0, r.stderr
    rows = _json.loads(table.read_text())["files"][rel]
    held = {"version": v, "sha": instructions.source_sha(old.read_text(encoding="utf-8"))}
    assert rows[-1] == last and len(rows) == len(before) + 1 and held in rows[:-1], rows
    assert _iu.versions_script("--templates", copy).returncode == 0, (
        "the guard fails after a history row")
    r = _iu.versions_script("--templates", tmp_path / "old", "--versions", table, "--history")
    assert r.returncode == 0 and len(_json.loads(table.read_text())["files"][rel]) == len(
        before) + 1, "a second --history duplicated the row"
    above = old.read_text().replace(f"  version: {v}", f"  version: {_version_above(v, 'major')}",
                                    1)
    assert above != old.read_text(), f"the plant found no `  version: {v}` line in {rel}"
    old.write_text(above)
    r = _iu.versions_script("--templates", tmp_path / "old", "--versions", table, "--history")
    assert r.returncode == 1 and "--append" in r.stderr, r.stderr


# ---- task 24.4 a6 (L443): the hook-argument table follows the recorded flags ---------------

HOOK_ARG_COMMANDS = {"rmx_scan_prompt": "rmx scan-prompt ",
                     "rmx_memory_recall": "rmx memory recall ",
                     "rmx_save_state": "rmx save-state --precompact ",
                     "rmx_focus": "rmx focus summarize --promote "}


@pytest.mark.parametrize("flags", [
    {}, {"scan_prompt": False}, {"memory_hooks": False}, {"stop_promote": False},
    {"precompact_checkpoint": False}, {"scan_prompt": False, "memory_hooks": False,
                                       "stop_promote": False}], ids=lambda f: "-".join(f) or "defaults")
def test_hook_args_has_a_row_for_exactly_the_commands_render_managed_renders(tmp_path, flags):
    """`hooks.hook_args(flags)` is the table `modgen` emits as the mod's `hookargs.ts`; under any
    recorded flags it names a verb exactly when `render_managed` (the one generator of the shell
    entries) renders that verb's command, so the mod never passes arguments for a hook the
    project switched off."""
    from refmatrix import hooks
    block = hooks.render_managed(tmp_path, {"enforce": False, "search": False, **flags})
    rendered = " ".join(h.get("command", "") for entries in block["hooks"].values()
                        for e in entries for h in e.get("hooks", []))
    rows = [r for rs in hooks.hook_args(flags)["events"].values() for r in rs]
    for verb, cmd in HOOK_ARG_COMMANDS.items():
        assert (cmd in rendered) == any(r["verb"] == verb for r in rows), (verb, flags)


# ---- task 24.6 R7 (AC-6, red-246): the stand-down guard, `rmx install-hooks --mod-guard` ---------
#
# `--mod-guard <classes>` records `flags.mod_guard` in `.claude/rmx-hooks.json` (as `--instructions`
# records its event list) and `MOD_GUARD(class)` prefixes exactly the moved entries of each listed
# class (d9). The classes and the entries that move (the plan's event map): `prompt` the
# UserPromptSubmit scan, curator, recall and `input` capture; `tool` the PreToolUse / PostToolUse
# capture pair and the edit enqueue; `stop` the Stop and SubagentStop flush, `say` and summarize;
# `rules` the compiled dispatcher `rules fire` (PreToolUse, PostToolUse). Every other entry
# (SessionStart's, the handoff nudge, the launch ledger, the failure report) is not moved and has
# no guard.

_MOVED = {
    "prompt": (("UserPromptSubmit",), (r"rmx scan-prompt", r"rmx curator status",
                                       r"focus hook --event input", r"memory recall --stdin-json")),
    "tool": (("PreToolUse", "PostToolUse"), (r"focus hook --event tool-pre",
                                             r"focus hook --event tool(?![-\w])",
                                             r"--enqueue-only")),
    "stop": (("Stop", "SubagentStop"), (r"sync --flush-queue", r"focus hook --event say",
                                        r"focus summarize")),
    "rules": (("PreToolUse", "PostToolUse"), (r"rules fire",)),
}


_SPEC_GUARD = ('[ -n "${RMX_MOD_LIVE:-}" ] && [ $(( $(/bin/date +%s) - RMX_MOD_LIVE )) -lt 45 ] '
               '&& case ",${RMX_MOD_EVENTS:-}," in *,<class>,*) exit 0;; esac; ')


def _prefixed(hooks: dict, classes) -> dict:
    """`hooks` with R7's guard text in front of every moved entry of a listed class: what a
    correct `--mod-guard` render holds, built by hand so the census and the run machinery below
    are SEEN to pass a right render before the option exists (they are then seen to fail it)."""
    out = {}
    for event, entries in hooks.items():
        out[event] = [{**e, "hooks": [
            {**hk, "command": (_SPEC_GUARD.replace("<class>", cls) + hk["command"])
             if (cls := _entry_class(event, hk["command"])) in classes else hk["command"]}
            for hk in e["hooks"]]} for e in entries]
    return out


def _apply_guard(root, classes, *extra):
    args = list(_iu.APPLY_ARGS)
    args.insert(1, "--no-git")
    return _iu.rmx(root, *args, "--mod-guard", ",".join(classes), *extra, timeout=180)


def _entry_class(event: str, cmd: str) -> "str | None":
    """The class an entry of the generated block belongs to, None when it is not moved."""
    for cls, (events, needles) in _MOVED.items():
        if event in events and any(re.search(n, cmd) for n in needles):
            return cls
    return None


def _guard_of(cmd: str) -> "str | None":
    """The class a command's stand-down guard names (`*,<class>,*)` in its `case`), or None.
    The agent check's own stand-down (`hooks.AGENT_CHECK_STANDDOWN`, 0930-B1, L525) is no
    class guard: the entry moves with no class, so it is read past at the command's front."""
    from refmatrix.hooks import AGENT_CHECK_STANDDOWN
    if cmd.startswith(AGENT_CHECK_STANDDOWN()):
        cmd = cmd[len(AGENT_CHECK_STANDDOWN()):]
    if "RMX_MOD_LIVE" not in cmd:
        return None
    m = re.search(r"\*,([a-z]+),\*\)", cmd)
    return m.group(1) if m else "?"


def _guard_problems(hooks: dict, classes) -> "list[str]":
    out = []
    for event, entries in hooks.items():
        for e in entries:
            for hk in e.get("hooks", []):
                cmd = hk.get("command", "")
                cls = _entry_class(event, cmd)
                want = cls if cls in classes else None
                got = _guard_of(cmd)
                if got != want:
                    out.append(f"{event}: {cmd[-70:]!r} guard {got!r}, want {want!r}")
                elif got is not None:
                    first = min((i for i in (cmd.find("rmx "), cmd.find("python3 "),
                                             cmd.find("exec 3>&1")) if i >= 0), default=len(cmd))
                    if cmd.index("RMX_MOD_LIVE") > first:
                        out.append(f"{event}: the guard is not before the first process: {cmd[:90]!r}")
    return out


@pytest.mark.parametrize("classes", [["prompt"], ["prompt", "tool", "stop"], ["rules"]],
                         ids=["prompt", "prompt-tool-stop", "rules"])
def test_mod_guard_prefixes_exactly_the_moved_entries_of_the_listed_classes(classes):
    """AC-6, R7, d9: after `rmx install-hooks --apply --mod-guard <classes>` every moved entry of a
    listed class starts with its class guard (before the first process, and outside `_counted`),
    no moved entry of an unlisted class and no other entry has one, and the list is recorded in
    `.claude/rmx-hooks.json` `flags.mod_guard`. The census sees a planted bypass (a listed class's
    entry with its guard stripped; an unmoved entry with one). HEAD:
    `Error: No such option: --mod-guard`."""
    root, proj = _iu.sandbox()
    extra = ("--instructions", ",".join(_iu.DISPATCH_EVENTS)) if "rules" in classes else ()
    # the census passes a hand-prefixed render and fails the unprefixed one (it can fire)
    plain = _iu.render_hooks(proj, instructions=_iu.DISPATCH_EVENTS if "rules" in classes else None)
    assert _guard_problems(_prefixed(plain, classes), classes) == [], \
        _guard_problems(_prefixed(plain, classes), classes)
    assert _guard_problems(plain, classes), "the census passed a render with no guard"
    r = _apply_guard(root, classes, *extra)
    assert r.returncode == 0, f"fixture: --apply --mod-guard failed: {_iu.out_of(r)[-1500:]}"
    hooks = _iu.settings_hooks(proj)
    assert json.loads((proj / ".claude" / "rmx-hooks.json").read_text())["flags"]["mod_guard"] \
        == classes
    seen = {_entry_class(ev, hk["command"]) for ev, es in hooks.items() for e in es
            for hk in e["hooks"]} - {None}
    assert seen >= set(classes), f"the census walks too little: {seen}"
    assert _guard_problems(hooks, classes) == [], _guard_problems(hooks, classes)

    # the planted bypasses: the census must fire on each
    some = next(hk for es in hooks.values() for e in es for hk in e["hooks"]
                if _guard_of(hk["command"]))
    stripped = {ev: [{**e, "hooks": [{**hk, "command": hk["command"].replace(
        "RMX_MOD_LIVE", "RMX_X") if hk is some else hk["command"]} for hk in e["hooks"]]}
        for e in es] for ev, es in hooks.items()}
    assert _guard_problems(stripped, classes), "the census passed a stripped guard"
    unmoved = {**hooks, "SessionStart": hooks["SessionStart"] + [{"hooks": [{
        "type": "command", "command": some["command"]}]}]}
    assert _guard_problems(unmoved, classes), "the census passed a guard on an unmoved entry"


def _shim_world(tmp_path):
    """A HOME whose `bin/rmx` records that it was started, so `exits 0 without starting rmx` is
    seen on the file system (a real process boundary faked, registered in the mock registry)."""
    home = tmp_path / "home"
    (home / "bin").mkdir(parents=True)
    log = tmp_path / "rmx-started.log"
    shim = home / "bin" / "rmx"
    shim.write_text(f'#!/bin/sh\necho "$@" >> "{log}"\nexit 0\n', encoding="utf-8")
    shim.chmod(0o755)
    return home, log


def _run_guarded(cmd, home, env_in, *, live=None, events=None):
    import subprocess
    env = {"HOME": str(home), "PATH": "/usr/bin:/bin:/usr/sbin:/sbin"}
    if live is not None:
        env["RMX_MOD_LIVE"] = str(int(live))
    if events is not None:
        env["RMX_MOD_EVENTS"] = events
    return subprocess.run(["/bin/bash", "-c", cmd], input=json.dumps(env_in).encode(), env=env,
                          capture_output=True, timeout=60)


_GUARD_CASES = [("prompt", "UserPromptSubmit", r"focus hook --event input"),
                ("tool", "PostToolUse", r"focus hook --event tool(?![-\w])"),
                ("stop", "Stop", r"focus hook --event say")]


def _run_cases(hooks: dict, cls: str, event: str, needle: str, base, proj) -> str:
    """Run the `cls` entry of `event` matching `needle` under `bash -c` against the shim `rmx` in
    five marker states; `"ok"` or the first state that went wrong."""
    import time
    cmd = next(hk["command"] for e in hooks[event] for hk in e["hooks"]
               if re.search(needle, hk["command"]))
    start = next(hk["command"] for e in hooks["SessionStart"] for hk in e["hooks"]
                 if "focus hook --event session-start" in hk["command"])
    env_in = {"session_id": "s-guard", "hook_event_name": event, "prompt": "p", "cwd": str(proj),
              "tool_name": "Read", "tool_input": {}, "transcript_path": ""}
    now = time.time()
    everything = ("prompt", "tool", "stop")
    n = [0]

    def ran(live, events, c=cmd):
        home, log = _shim_world(base / f"w{n[0]}")
        n[0] += 1
        res = _run_guarded(c, home, env_in, live=live, events=events)
        assert res.returncode == 0, res.stderr[-400:]
        return log.exists()

    if ran(now, ",".join(everything)):
        return "a fresh marker with the class listed still started rmx"
    if not ran(now - 60, ",".join(everything)):
        return "a 60 s old marker stood down"
    if not ran(now, ",".join(c for c in everything if c != cls)):
        return "a class not in RMX_MOD_EVENTS stood down"
    if not ran(None, None):
        return "no marker at all stood down"
    if not ran(now, ",".join(everything), start):
        return "an unmoved entry stood down"
    return "ok"


@pytest.mark.parametrize("cls,event,needle", _GUARD_CASES, ids=[c[0] for c in _GUARD_CASES])
def test_a_guarded_entry_exits_0_on_a_fresh_marker_and_runs_on_a_60s_old_one(
        cls, event, needle, tmp_path):
    """AC-6, R7, d8: under `bash -c` with a fresh marker and the class listed a guarded entry exits
    0 without starting `rmx`; with a 60 s old marker (the window is 45 s), with the class not in
    `RMX_MOD_EVENTS`, or with no marker at all it runs `rmx`. A moved entry the option does not
    list, and an unmoved entry, run whatever the marker. The run machinery is first seen on the
    spec's own guard text put in front of the unguarded render by hand. HEAD:
    `Error: No such option: --mod-guard`. (The two timings of R7 are GREEN's measurement.)"""
    root, proj = _iu.sandbox()
    synthetic = _prefixed(_iu.render_hooks(proj, instructions=None), ["prompt", "tool", "stop"])
    assert _guard_of(next(hk["command"] for e in synthetic[event] for hk in e["hooks"]
                          if re.search(needle, hk["command"]))) == cls
    fixed = _run_cases(synthetic, cls, event, needle, tmp_path / "synthetic", proj)
    assert fixed == "ok", f"fixture: the run machinery fails on the spec's own guard text: {fixed}"
    r = _apply_guard(root, ["prompt", "tool", "stop"])
    assert r.returncode == 0, f"fixture: --apply --mod-guard failed: {_iu.out_of(r)[-1500:]}"
    got = _run_cases(_iu.settings_hooks(proj), cls, event, needle, tmp_path / "real", proj)
    assert got == "ok", got


def test_mod_guard_on_a_project_that_already_has_rmx_hooks_records_nothing_without_force():
    """bug-562 (task 24.6 A2, the lead's AC-9 run): on a project whose `.claude/settings.json`
    already holds rmx hooks, `rmx install-hooks --apply --mod-guard <classes>` without `--force`
    skipped the settings write yet recorded `flags.mod_guard`, so the mod worked every listed
    class while the unguarded shell entries ran too. The flag and the guarded entries land
    together or not at all: the call exits non-zero naming `--force`, writes nothing (the flags
    file and the settings are byte-identical) and no entry is guarded. Twin: the same call with
    `--force` records the flag and guards the entries."""
    root, proj = _iu.sandbox()
    plain = ("install-hooks", "--no-git", "--no-briefing", "--no-agent-env", "--no-search",
             "--apply")
    first = _iu.rmx(root, *plain, timeout=180)
    assert first.returncode == 0, f"fixture: the first --apply failed: {_iu.out_of(first)[-1500:]}"
    settings, flags_p = proj / ".claude" / "settings.json", proj / ".claude" / "rmx-hooks.json"
    assert "RMX_INVOCATION_SOURCE=hook" in settings.read_text(), "fixture: no rmx hooks written"
    before = (settings.read_bytes(), flags_p.read_bytes())

    r = _iu.rmx(root, *plain, "--mod-guard", "prompt,tool,stop", timeout=180)
    out = _iu.out_of(r)
    assert r.returncode != 0, f"bug-562: --mod-guard without --force exited 0:\n{out[-1500:]}"
    assert "--force" in out and "already has rmx hooks" in out, (
        f"the refusal does not say why or name --force:\n{out[-1500:]}")
    assert (settings.read_bytes(), flags_p.read_bytes()) == before, (
        "bug-562: the refused call wrote the settings or the flags")
    assert "mod_guard" not in json.loads(flags_p.read_text())["flags"], "the flag was recorded"
    assert not [hk["command"] for es in _iu.settings_hooks(proj).values() for e in es
                for hk in e["hooks"] if _guard_of(hk["command"])], "an entry was guarded"

    forced = _iu.rmx(root, *plain, "--force", "--mod-guard", "prompt,tool,stop", timeout=180)
    assert forced.returncode == 0, f"twin: --force failed: {_iu.out_of(forced)[-1500:]}"
    assert json.loads(flags_p.read_text())["flags"]["mod_guard"] == ["prompt", "tool", "stop"]
    assert _guard_problems(_iu.settings_hooks(proj), ["prompt", "tool", "stop"]) == []


def test_check_is_clean_after_apply_with_the_mod_guard():
    """AC-6, d9: `rmx install-hooks --check` re-renders from the recorded flags, so it is clean
    after `--apply --mod-guard`, a later plain `--apply` KEEPS the recorded list (as it keeps
    `instructions`), and a hand edit that drops a guard from the installed settings is reported.
    HEAD: `Error: No such option: --mod-guard`."""
    root, proj = _iu.sandbox()
    r = _apply_guard(root, ["prompt", "stop"])
    assert r.returncode == 0, f"fixture: --apply --mod-guard failed: {_iu.out_of(r)[-1500:]}"
    c = _iu.check(root)
    assert c.returncode == 0, f"--check after --apply --mod-guard: {_iu.out_of(c)[-1500:]}"
    again = _iu.apply(root)
    assert again.returncode == 0, _iu.out_of(again)[-1500:]
    flags = json.loads((proj / ".claude" / "rmx-hooks.json").read_text())["flags"]
    assert flags["mod_guard"] == ["prompt", "stop"], "a plain --apply dropped the recorded list"
    assert _guard_problems(_iu.settings_hooks(proj), ["prompt", "stop"]) == []
    assert _iu.check(root).returncode == 0

    settings = proj / ".claude" / "settings.json"
    text = settings.read_text()
    assert "RMX_MOD_LIVE" in text, "fixture: no guard in the installed settings"
    settings.write_text(text.replace("RMX_MOD_LIVE", "RMX_NOT_THE_MARKER"), encoding="utf-8")
    assert _iu.check(root).returncode != 0, "--check passed settings with the guards stripped"


# ---- task 24.8 R4 (AC-2, AC-3): no Claude Code caller of `rmx mcp` -----------------------------
#
# `rmx mcp` stays a command for every MCP client other than Claude Code (24.8 d1); Claude Code
# reaches rmx through the mod. R4's walk: the hook render, every file under
# `src/refmatrix/templates/`, `install.sh`, the repo root (its rsync branch copies the root into a
# new project, bug-560), `rmx mcp --help` (and `mcp.py`'s docstring, R3), and `CLAUDE.md`,
# `README.md`, `docs/INTEGRATION.md` (a server snippet only under `#other-mcp-clients`). Each
# site's checker is first seen to catch its planted case, then run on the real site. A guard
# that reads source text, on R4's stated rule.

_REPO = Path(__file__).resolve().parents[1]
_TEMPLATES = _REPO / "src" / "refmatrix" / "templates"
_RMX_MCP = re.compile(r"\brmx\s+mcp\b")
# a server entry: the `.mcp.json` / settings shape, or the CLI that registers one
_MCP_SNIPPET = re.compile(r'"mcpServers"|"args"\s*:\s*\[\s*"mcp"\s*\]|\bclaude\s+mcp\s+add\b')
# the settings keys that switch a project's `.mcp.json` servers on
_SETTINGS_MCP_KEYS = ("mcpServers", "enabledMcpjsonServers", "enableAllProjectMcpServers")
# an instruction to configure the MCP server in Claude Code (`mcp_cmd`'s help and `mcp.py`'s
# docstring at base: "Configure in Claude Code as an MCP server")
_CONFIGURE_IN_CC = re.compile(
    r"(?i)\b(?:configure|add|register|set up)\b[^.;:—]*?\bclaude code\b[^.;:—]*?"
    r"\bmcp server\b")
_MCP_JSON_RUNS = re.compile(r"(?i)\.mcp\.json`?\s+(?:carries|holds|runs|starts|configures)\b")


def _configure_problems(where: str, text: str) -> "list[str]":
    flat = " ".join(text.split())
    return [f"{where} tells Claude Code to configure it: {m.group(0)!r}"
            for m in _CONFIGURE_IN_CC.finditer(flat)]


def _line_of(text: str, at: int) -> int:
    return text.count("\n", 0, at) + 1


def _r4_install_sh(text: str) -> "list[str]":
    out = []
    for n, ln in enumerate(text.splitlines(), 1):
        if ".mcp.json" in ln:
            out.append(f"install.sh:{n} names .mcp.json")
        if _RMX_MCP.search(ln) or _MCP_SNIPPET.search(ln):
            out.append(f"install.sh:{n} writes an rmx mcp server entry")
    return out


def _r4_repo_root(root: Path) -> "list[str]":
    return (["a .mcp.json at the repo root (install.sh copies the root into a new project)"]
            if (root / ".mcp.json").exists() else [])


def _r4_help(help_text: str, doc: str) -> "list[str]":
    out = _configure_problems("rmx mcp --help", help_text)
    out += _configure_problems("mcp.py's docstring", doc)
    if "other than claude code" not in " ".join(help_text.split()).lower():
        out.append("rmx mcp --help does not say it is for MCP clients other than Claude Code")
    return out


def _fences(text: str) -> "list[tuple[int, str]]":
    return [(m.start(), m.group(0)) for m in re.finditer(r"(?ms)^```.*?^```", text)]


def _md_sections(text: str) -> "list[tuple[str | None, int, int]]":
    """(anchor, start, end) of each heading's section: up to the next heading of its level or
    higher; a `#` line inside a fenced block is not a heading. Text before the first heading
    is (None, 0, ...)."""
    fenced = [(at, at + len(f)) for at, f in _fences(text)]
    heads = []
    for m in re.finditer(r"(?m)^(#{1,6}) .*$", text):
        if any(s <= m.start() < e for s, e in fenced):
            continue
        a = re.search(r"\{#([\w-]+)\}", m.group(0))
        heads.append((m.start(), len(m.group(1)), a.group(1) if a else None))
    out = [(None, 0, heads[0][0] if heads else len(text))]
    for i, (at, level, anchor) in enumerate(heads):
        end = next((a for a, lv, _ in heads[i + 1:] if lv <= level), len(text))
        out.append((anchor, at, end))
    return out


def _r4_docs(docs: "dict[str, str]") -> "list[str]":
    out = []
    integ = docs.get("docs/INTEGRATION.md", "")
    other = [(s, e) for a, s, e in _md_sections(integ) if a == "other-mcp-clients"]
    if not other:
        out.append("no #other-mcp-clients section in docs/INTEGRATION.md")
    elif not any(_MCP_SNIPPET.search(f) and (_RMX_MCP.search(f) or '"rmx"' in f)
                 for at, f in _fences(integ) if other[0][0] <= at < other[0][1]):
        out.append("docs/INTEGRATION.md #other-mcp-clients holds no rmx mcp server snippet")
    for name, text in docs.items():
        inside = other if name == "docs/INTEGRATION.md" else []
        def outside(at: int) -> bool:
            return not any(s <= at < e for s, e in inside)
        for at, f in _fences(text):
            if outside(at) and _MCP_SNIPPET.search(f):
                out.append(f"{name}:{_line_of(text, at)}: an rmx mcp server snippet outside "
                           "docs/INTEGRATION.md #other-mcp-clients")
        for m in _MCP_JSON_RUNS.finditer(text):
            if outside(m.start()):
                out.append(f"{name}:{_line_of(text, m.start())}: says a .mcp.json runs a server "
                           f"for Claude Code: {m.group(0)!r}")
        for p in _configure_problems(name, "\n".join(
                text[s:e] for a, s, e in _md_sections(text)
                if not (name == "docs/INTEGRATION.md" and a == "other-mcp-clients"))):
            out.append(p)
    return out


def _r4_render(block: dict, briefing: str) -> "list[str]":
    out = [f"the hook render sets {k}" for k in _SETTINGS_MCP_KEYS if k in block]
    for ev, entries in block.get("hooks", {}).items():
        for e in entries:
            for hk in e.get("hooks", []):
                c = hk.get("command", "")
                if _RMX_MCP.search(c) or ".mcp.json" in c:
                    out.append(f"the {ev} entry runs {c[:120]!r}")
    out += _configure_problems("the briefing", briefing)
    if ".mcp.json" in briefing or _MCP_SNIPPET.search(briefing):
        out.append("the briefing names a .mcp.json or an MCP server entry")
    return out


def _template_files(root: Path = _TEMPLATES) -> "dict[str, str]":
    return {str(p.relative_to(_REPO)): p.read_text(encoding="utf-8", errors="replace")
            for p in sorted(root.rglob("*"))
            if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"}


def _r4_templates(files: "dict[str, str]") -> "list[str]":
    out = []
    for rel, text in files.items():
        for n, ln in enumerate(text.splitlines(), 1):
            if ".mcp.json" in ln or _RMX_MCP.search(ln) or _MCP_SNIPPET.search(ln):
                out.append(f"{rel}:{n} names .mcp.json or an rmx mcp server: {ln.strip()[:100]!r}")
        out += _configure_problems(rel, text)
    return out


_MCP_ENTRY = '{"mcpServers": {"refmatrix": {"command": "rmx", "args": ["mcp"]}}}'


def _r4_site(site: str, tmp_path: Path) -> "tuple[list[str], list[str], str]":
    """(the real site's problems, the planted case's problems, the needle the plant's problem
    names)."""
    if site == "install-sh":
        text = (_REPO / "install.sh").read_text(encoding="utf-8")
        planted = text + '\ncp "$TEMPLATE_ROOT/.mcp.json" "$PROJECT_ROOT/"\n'
        return (_r4_install_sh(text), _r4_install_sh(planted),
                f"install.sh:{len(planted.splitlines())} names .mcp.json")
    if site == "repo-root":
        fake = tmp_path / "root"
        fake.mkdir()
        (fake / ".mcp.json").write_text(_MCP_ENTRY, encoding="utf-8")
        return _r4_repo_root(_REPO), _r4_repo_root(fake), "a .mcp.json at the repo root"
    if site == "mcp-help":
        import refmatrix.mcp as mcp_mod
        root, _proj = _iu.sandbox()
        r = _iu.rmx(root, "mcp", "--help")
        assert r.returncode == 0, f"fixture: rmx mcp --help: {_iu.out_of(r)[-800:]}"
        clean = "Run the refmatrix MCP server over stdio, for MCP clients other than Claude Code."
        planted = clean + " Configure in Claude Code as an MCP server with command `rmx mcp`."
        return (_r4_help(r.stdout, mcp_mod.__doc__ or ""), _r4_help(planted, ""),
                "rmx mcp --help tells Claude Code to configure it")
    if site == "docs":
        names = ("CLAUDE.md", "README.md", "docs/INTEGRATION.md")
        docs = {n: (_REPO / n).read_text(encoding="utf-8") for n in names}
        planted = dict(docs)
        planted["README.md"] = docs["README.md"] + f"\n```json\n{_MCP_ENTRY}\n```\n"
        return (_r4_docs(docs), _r4_docs(planted),
                "README.md:{}: an rmx mcp server snippet outside".format(
                    len(docs["README.md"].splitlines()) + 2))
    if site == "render":
        from refmatrix.hooks import CLAUDE_BRIEFING
        block = _claude_hook_block(tmp_path / ".refmatrix")
        planted = json.loads(json.dumps(block))
        planted["hooks"].setdefault("SessionStart", []).append(
            {"hooks": [{"type": "command", "command": "rmx mcp"}]})
        return (_r4_render(block, CLAUDE_BRIEFING), _r4_render(planted, CLAUDE_BRIEFING),
                "the SessionStart entry runs 'rmx mcp'")
    if site == "templates":
        files = _template_files()
        assert len(files) > 20, f"fixture: the template walk read {len(files)} files"
        planted = {**files, "src/refmatrix/templates/agents/planted.md":
                   "---\nname: planted\n---\nAdd the server to `.mcp.json` first.\n"}
        return (_r4_templates(files), _r4_templates(planted),
                "src/refmatrix/templates/agents/planted.md:4 names .mcp.json")
    raise AssertionError(site)


@pytest.mark.repo_guard("code", "process")
@pytest.mark.parametrize("site", ["install-sh", "repo-root", "mcp-help", "docs", "render",
                                  "templates"])
def test_no_claude_code_caller_of_rmx_mcp(site, tmp_path):
    """Task 24.8 R4 (AC-2, AC-3; red-list rows 1 to 5): no site Claude Code reads writes a
    `.mcp.json`, runs an `rmx mcp` server entry or tells Claude Code to configure `rmx mcp`; the
    one `rmx mcp` server snippet is under `docs/INTEGRATION.md` `#other-mcp-clients` (24.8 d1:
    the command stays for other MCP clients). Each site's planted case is caught first. HEAD:
    `install.sh:89` lists `.mcp.json`, the root holds `.mcp.json` (bug-560), `rmx mcp --help`
    says "Configure in Claude Code as an MCP server", INTEGRATION.md has no
    `#other-mcp-clients`; `render` and `templates` are pins, green at HEAD."""
    real, planted, needle = _r4_site(site, tmp_path)
    assert any(needle in p for p in planted), (
        f"the {site} checker missed its planted case ({needle!r}): {planted}")
    assert not real, "; ".join(real)


# ---- task 24.8 R7 (AC-4): no template, unit or hook entry names the old tool prefix ------------
#
# L364: `mcp__refmatrix__rmx_<v>` becomes the mod's `mcp__rmx__<v>`, the capture matcher's
# `mcp__refmatrix__.*` becomes `mcp__rmx__.*`. Packaged units live under the templates
# (`instructions.packaged_files`), so the template walk reads every unit, skill, check, trigger,
# command and agent core. The positive half (every agent's `mcp__` tool is a mod tool, q4) is
# `tests/test_composition.py::test_every_mcp_tool_an_agent_names_is_a_mod_tool`.

_OLD_PREFIX = "mcp__refmatrix__"


def _r7_templates(files: "dict[str, str]") -> "list[str]":
    return [f"{rel}:{n} names {_OLD_PREFIX}"
            for rel, text in files.items()
            for n, ln in enumerate(text.splitlines(), 1) if _OLD_PREFIX in ln]


def _entry_label(entry: dict) -> str:
    cmds = " ".join(hk.get("command", "") for hk in entry.get("hooks", []))
    return "focus" if "focus hook" in cmds else (cmds.split("rmx ", 1)[-1].split()[:1] or ["?"])[0]


def _r7_render(block: dict) -> "list[str]":
    out = []
    for ev, entries in block.get("hooks", {}).items():
        for e in entries:
            alts = [a for a in str(e.get("matcher") or "").split("|") if _OLD_PREFIX in a]
            out += [f"the {ev} {_entry_label(e)} entry's matcher names {a}" for a in alts]
            out += [f"the {ev} {_entry_label(e)} entry's command names {_OLD_PREFIX}"
                    for hk in e.get("hooks", []) if _OLD_PREFIX in hk.get("command", "")]
    return out


def _r7_site(site: str, tmp_path: Path) -> "tuple[list[str], list[str], str]":
    if site == "templates":
        files = _template_files()
        assert len(files) > 20, f"fixture: the template walk read {len(files)} files"
        planted = {**files, "src/refmatrix/templates/checks/planted.md":
                   "---\nunit:\n  bind:\n    - tool: mcp__refmatrix__rmx_where\n---\nbody\n"}
        return (_r7_templates(files), _r7_templates(planted),
                f"src/refmatrix/templates/checks/planted.md:4 names {_OLD_PREFIX}")
    if site == "render":
        block = _claude_hook_block(tmp_path / ".refmatrix")
        planted = json.loads(json.dumps(block))
        planted["hooks"].setdefault("PreToolUse", []).append(
            {"matcher": "Read|mcp__refmatrix__rmx_where",
             "hooks": [{"type": "command", "command": "rmx planted"}]})
        return (_r7_render(block), _r7_render(planted),
                "the PreToolUse planted entry's matcher names mcp__refmatrix__rmx_where")
    raise AssertionError(site)


@pytest.mark.repo_guard("code", "process")
@pytest.mark.parametrize("site", ["templates", "render"])
def test_no_template_unit_or_hook_entry_names_the_old_tool_prefix(site, tmp_path):
    """Task 24.8 R7 (AC-4; red-list rows 6, 7): after the sweep no file under
    `src/refmatrix/templates/` (agent cores, commands, skills, units) and no generated hook
    entry (matcher or command) names `mcp__refmatrix__`. Each checker is first seen to catch a
    planted case. HEAD: the eleven agent cores' `tools:` lines and `FOCUS_CAPTURE_MATCHER`."""
    real, planted, needle = _r7_site(site, tmp_path)
    assert any(needle in p for p in planted), (
        f"the {site} checker missed its planted case ({needle!r}): {planted}")
    shown = "; ".join(real[:3]) + (f" (+{len(real) - 3} more)" if len(real) > 3 else "")
    assert not real, shown
