"""task-H1.c1 (plan-32): composition. `rmx init` and `rmx install-hooks --apply` compose a
project's agents from the recorded roster, the detected stacks and the overlays
(task-H1.c #d1 to #d6; ADR-0007 #composition #stack-detection #roster #composition-rules).

Everything enters through the dev `rmx` as a child process, in the sandbox project of the
per-test store (`tests/instruction_units_support.py`), with real files and real `git`. The child
runs an overlay copy of this checkout's package that also ships the composition fixtures under
`tests/fixtures/instruction_units/packaged/` (`SHIPS`): a fixture role `fixrole`, a stack pack
`fixlang` (a manifest, an extension and `supplies:`), a framework pack `fixlang-web` on it, a cell
of each for `fixrole` and one for `ch-builder`, a template skill bound to `fixrole` and a
fixture practice with a skill bound to it. Nothing in `src/` is patched. The one fake is a `git`
PATH shim that holds `ls-files` (AC-4), registered in `workflow/test_mock_registry.md`.

Contracts these tests fix that the spec leaves open (RED's traps, for the lead's ruling) are in
`workflow/review-output/task-H1.c1-red-notes.md` #traps: the two knob names, the `--roster
<names>` form, the `vendor` segment and the wording needles.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

from tests import instruction_units_support as iu

FLAGS = Path(".claude") / "rmx-hooks.json"
SHIPS = ("agents/fixrole.md", "rules/stack-fixlang.md", "rules/stack-fixlang-web.md",
         "skills/fixrole-fixlang/SKILL.md", "skills/fixrole-fixlang-web/SKILL.md",
         "skills/ch-builder-fixlang/SKILL.md", "skills/guide-for-fixrole/SKILL.md",
         "practices/fixture-practice/skills/practice-fixrole-skill/SKILL.md",
         # task-H1.c3 (#d9): the fixture practice's manifest and stance
         "practices/fixture-practice/practice.md", "practices/fixture-practice/stance.md")
# install-hooks with no user-level writes; never `--force` (a fresh sandbox has nothing to force)
BASE = ("install-hooks", "--no-git", "--no-briefing", "--no-agent-env", "--no-search")
# task-H1.c #d2 `LS_FILES_TIMEOUT_S` (10 s) and #d5 `PRELOAD_BUDGET_BYTES` (50,000): "a test knob"
# names no variable. RED's names (trap T2), read by the child.
LS_FILES_TIMEOUT_ENV = "RMX_LS_FILES_TIMEOUT_S"
PRELOAD_BUDGET_ENV = "RMX_PRELOAD_BUDGET_BYTES"
PRELOAD_BUDGET_BYTES = 50_000
CELL_MAX_BYTES = 6_000
GIT_ID = ("-c", "user.name=rmx-test", "-c", "user.email=rmx-test@example.invalid",
          "-c", "commit.gpgsign=false", "-c", "init.defaultBranch=main")
# D3's order for fixrole in AC-6's project: practice, template skill, cells (base stack first),
# local skill, overlay
FIXROLE_LIST = ["practice-fixrole-skill", "guide-for-fixrole", "fixrole-fixlang",
                "fixrole-fixlang-web", "my-fixrole-notes", "fixrole-local"]


# ---- the overlay package and the sandbox -----------------------------------------------------

@pytest.fixture(scope="module")
def site(tmp_path_factory) -> str:
    """The child PYTHONPATH of a refmatrix that also ships `SHIPS`."""
    return iu.overlay_pythonpath(
        iu.build_overlay_site(tmp_path_factory.mktemp("compose-site"), ships=SHIPS))


def site_templates(site: str) -> Path:
    return Path(site.split(os.pathsep)[0]) / "refmatrix" / "templates"


def run(root: Path, site: str, *args, timeout: float = 120, **extra):
    return iu.rmx(root, *args, timeout=timeout, PYTHONPATH=site, **extra)


def apply(root: Path, site: str, *more, **extra):
    return run(root, site, *BASE, "--apply", *more, **extra)


_MOD_CONFIG: "list[str]" = []


def mod_config_dir() -> str:
    """CF2 (task-cf2 `#risks`, "existing --check tests"): a Claude config dir whose user
    settings load a mod serving this release's tools (`modgen.render()`'s schema), as a session
    with the mod enabled has it. A composed project's agents list `mcp__rmx__` tools, and since
    CF2 `--check`'s runtime leg fails a project whose sessions would not serve them (mod-off);
    the projects here are checked for their composition, so their sessions have the mod. Built
    once per run under the sandbox's short root; the HOME stays the sandbox's."""
    if not _MOD_CONFIG:
        base = iu.short_home("compmod")
        mod = base / "mod"
        (mod / ".claude-plugin").mkdir(parents=True)
        (mod / ".claude-plugin" / "plugin.json").write_text(
            json.dumps({"name": "rmx", "version": "9.8.7"}) + "\n", encoding="utf-8")
        (mod / "src" / "generated").mkdir(parents=True)
        (mod / "src" / "generated" / "verb-schema.json").write_text(
            json.dumps(iu.real_verb_schema()) + "\n", encoding="utf-8")
        (base / "claude").mkdir()
        (base / "claude" / "settings.json").write_text(
            json.dumps({"env": {"CLAUDE_CODE_PLUGIN_DIRS": str(mod)}}) + "\n", encoding="utf-8")
        _MOD_CONFIG.append(str(base / "claude"))
    return _MOD_CONFIG[0]


def check(root: Path, site: str, **extra):
    extra.setdefault("CLAUDE_CONFIG_DIR", mod_config_dir())
    return run(root, site, "install-hooks", "--check", **extra)


def ok(r, what: str = "the command") -> str:
    out = iu.out_of(r)
    assert r.returncode == 0, f"{what} exited {r.returncode}:\n{out}"
    return out


def git(proj: Path, *args: str) -> str:
    r = subprocess.run(["git", *GIT_ID, "-C", str(proj), *args], capture_output=True,
                       text=True, timeout=20)
    assert r.returncode == 0, f"git {' '.join(args)}: {r.stderr}"
    return r.stdout


def write(proj: Path, files: "dict[str, str]") -> None:
    for rel, text in files.items():
        p = proj / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")


def repo(proj: Path, files: "dict[str, str] | None" = None) -> None:
    """`git init` the project; write, track and commit `files` (none: no tracked file)."""
    git(proj, "init", "-q")
    if files:
        write(proj, files)
        git(proj, "add", "--", *files)
        git(proj, "commit", "-q", "-m", "fixture")


def fxl(n: int, d: str = "src") -> "dict[str, str]":
    return {f"{d}/m{i}.fxl": f"// fixlang file {i}\n" for i in range(n)}


MANIFEST = {"fixlang.toml": "name = 'app'\n"}
WITH_FIXWEB = {"package.json": json.dumps({"dependencies": {"fixweb": "^1.0.0"}}) + "\n"}


def flags_of(proj: Path) -> dict:
    return json.loads((proj / FLAGS).read_text(encoding="utf-8"))


def edit_flags(proj: Path, fn) -> None:
    d = flags_of(proj)
    fn(d)
    (proj / FLAGS).write_text(json.dumps(d, indent=2) + "\n", encoding="utf-8")


def stacks_of(proj: Path) -> dict:
    return flags_of(proj).get("stacks") or {}


def detected(proj: Path) -> dict:
    return stacks_of(proj).get("detected") or {}


def tree(proj: Path) -> "dict[str, bytes]":
    """Every file of the project outside `.git/` and `.refmatrix/`, by relative path."""
    out = {}
    for p in sorted(proj.rglob("*")):
        rel = p.relative_to(proj)
        if rel.parts[0] in (".git", ".refmatrix") or not p.is_file():
            continue
        out[rel.as_posix()] = p.read_bytes()
    return out


def tree_diff(before: dict, after: dict) -> "list[str]":
    return sorted(f"{'+' if k not in before else '-' if k not in after else '~'} {k}"
                  for k in set(before) | set(after) if before.get(k) != after.get(k))


def has_line(out: str, *needles: str, ci: bool = False) -> bool:
    for ln in out.splitlines():
        hay = ln.lower() if ci else ln
        if all((n.lower() if ci else n) in hay for n in needles):
            return True
    return False


def skills_of(text: str) -> "list[str] | None":
    """The `skills:` list of an agent file: ONE frontmatter line (D3 "one `skills:` line"), or
    None when it has none."""
    lines = text.splitlines()
    assert lines and lines[0] == "---", "no frontmatter"
    close = lines.index("---", 1)
    hits = [ln for ln in lines[1:close] if ln.startswith("skills:")]
    if not hits:
        assert not any(ln.lstrip().startswith("skills:") for ln in lines[1:close]), text
        return None
    assert len(hits) == 1, f"{len(hits)} `skills:` lines: {hits}"
    value = yaml.safe_load(hits[0].split(":", 1)[1])
    assert isinstance(value, list), f"`skills:` is not a one-line list: {hits[0]!r}"
    return [str(v) for v in value]


def unmatched_exts(value) -> "list[str] | None":
    """L332 M1: `stacks.unmatched` as a sorted list of extensions; None when it carries a count
    (a dict of numbers) or is of no recognised form."""
    if isinstance(value, list) and all(isinstance(x, str) for x in value):
        return sorted(value)
    return None


def without_stamp(text: str) -> str:
    """`text` without its `metadata.installed_from` stamp line (task-H1.c D7)."""
    return "".join(ln for ln in text.splitlines(keepends=True)
                   if not ln.lstrip().startswith("installed_from:"))


def without_stance(text: str) -> str:
    """`text` with its generated stance region reduced to the core's marker (task-H1.c3 D11)."""
    import re as _re
    return _re.sub(_re.escape(iu.STANCE_BEGIN) + r".*?" + _re.escape(iu.STANCE_END),
                   iu.STANCE_MARKER, text, flags=_re.S)


# bug-642: the render writes, between this pair at the core's marker, one line naming each skill
# of the agent's `skills:` line (a named teammate gets none of the preloaded bodies)
PRELOADS_BEGIN = "<!-- rmx:preloads:begin -->"
PRELOADS_END = "<!-- rmx:preloads:end -->"
PRELOADS_MARKER = "<!-- rmx:preloads -->"
PRELOADS_ASK = ("If the body of any of these skills is not in your context, read "
                "`.claude/skills/<name>/SKILL.md` for each before your first other action: ")


def without_preloads(text: str) -> str:
    """`text` with its generated preload fallback reduced to the core's marker (bug-642)."""
    import re as _re
    return _re.sub(_re.escape(PRELOADS_BEGIN) + r".*?" + _re.escape(PRELOADS_END),
                   PRELOADS_MARKER, text, flags=_re.S)


def preload_fallback_problems(text: str) -> "list[str]":
    """What is wrong with an installed agent's preload fallback (bug-642): an agent with a
    `skills:` line carries ONE fallback region whose line asks for each of those skills, in the
    line's order, and names no other; an agent with none carries no region."""
    import re as _re
    names = skills_of(text)
    regions = _re.findall(_re.escape(PRELOADS_BEGIN) + r"\n(.*?)\n" + _re.escape(PRELOADS_END),
                          text, flags=_re.S)
    if not names:
        return [f"{len(regions)} preload fallback region(s) with no `skills:` line"] if (
            regions) else []
    if len(regions) != 1:
        return [f"{len(regions)} preload fallback region(s); want exactly one"]
    line = regions[0]
    if not line.startswith(PRELOADS_ASK):
        return [f"the fallback does not ask for each skill's file: {line!r}"]
    named = _re.findall(r"`([^`]+)`", line[len(PRELOADS_ASK):])
    if named != names:
        return [f"the fallback names {named}; the `skills:` line is {names}"]
    return []


def without_skills_line(text: str) -> str:
    return "".join(ln for ln in text.splitlines(keepends=True) if not ln.startswith("skills:"))


def agent(proj: Path, role: str) -> str:
    return (proj / ".claude" / "agents" / f"{role}.md").read_text(encoding="utf-8")


def skill_file(proj: Path, name: str) -> Path:
    return proj / ".claude" / "skills" / name / "SKILL.md"


def local_skill(role: str, sid: str, token: str) -> str:
    """A LOCAL skill unit bound to `role` by SubagentStart (AC-6's fourth source)."""
    return f'''---
gmd: "0.1"
id: {sid}
title: "A project's own skill for {role}"
tags: [skill, local]
name: {sid}
description: "This project's notes for {role}."
unit:
  kind: skill
  bind:
    - event: SubagentStart
      who: agent:{role}
  priority: 5
  fixtures:
    fire:
      - envelope:
          hook_event_name: SubagentStart
          session_id: fixture-session
          agent_id: fixture-agent
          agent_type: {role}
    pass:
      - envelope:
          hook_event_name: SubagentStart
          session_id: fixture-session
          agent_id: fixture-agent
          agent_type: ch-bsd
---

# Local notes {{#root}}

{token}: the project's own skill.
'''


# ---- AC-2: the roster and the project's lines are kept ---------------------------------------

_ROSTER_CASES = ["keeps", "unknown-agent", "unknown-pin", "unknown-practice", "not-json",
                 # L332 (4) M3, M4 (bsd-h1c1 r1): a roster is a project's, never user scope's
                 "scope-user", "no-project-root",
                 # L334 c-M2 (bsd-h1c1 confirm): `rmx init` at the home directory
                 "init-at-home"]


@pytest.mark.parametrize("case", _ROSTER_CASES)
def test_roster_and_choices(case, site):
    """AC-2 (#d1). `--apply --roster all` writes `roster`, `stacks` and `practices` beside
    `flags`; a second `--apply` writes identical bytes; the project's own lines (`roster`,
    `include`, `exclude`, `practices`) survive a hand edit, `detected` is rewritten. An unknown
    agent, an unknown pin, an unknown practice and a file that is not JSON each exit non-zero,
    name the fault, and write nothing. (M2)

    L332 (4): `--roster` with `--scope user` is refused (M3, it was accepted and ignored), and
    `--roster` with no project root is refused and writes nothing under `~/.claude` (M4: the
    global-root fallback composed 13 agents and 19 commands into the user's home)."""
    root, proj = iu.sandbox()
    repo(proj, MANIFEST)
    if case == "scope-user":
        before = tree(proj)
        r = apply(root, site, "--roster", "all", "--scope", "user")
        out = iu.out_of(r)
        assert r.returncode != 0, f"--roster with --scope user was accepted:\n{out}"
        assert has_line(out, "--roster", "--scope") or has_line(out, "--roster", "user"), out
        assert not tree_diff(before, tree(proj)), tree_diff(before, tree(proj))
        return
    if case == "no-project-root":
        _roster_without_a_project(site, proj.parent)
        return
    if case == "init-at-home":
        _init_at_home(site, proj.parent)
        return
    ok(apply(root, site, "--roster", "all"), "--apply --roster all")
    first = flags_of(proj)
    assert {"flags", "roster", "stacks", "practices"} <= set(first), (
        f"the flags file lacks D1's keys: {sorted(first)}")
    assert "fixlang" in detected(proj), f"the tracked manifest was not detected: {first}"
    if case == "keeps":
        before = (proj / FLAGS).read_bytes()
        ok(apply(root, site), "a second --apply")
        assert (proj / FLAGS).read_bytes() == before, (
            "a second --apply changed the flags file:\n"
            f"{before.decode()}\n---\n{(proj / FLAGS).read_text()}")

        def hand(d):
            d["roster"] = {"agents": ["fixrole", "ch-builder"], "commands": ["ch-plan"]}
            d["practices"] = ["fixture-practice"]
            d["stacks"]["include"] = ["fixlang-web"]
            d["stacks"]["exclude"] = ["docker"]
            d["stacks"]["detected"]["bogus-stack"] = {"by": "hand", "files": 1}
        edit_flags(proj, hand)
        handset = flags_of(proj)
        ok(apply(root, site), "--apply after a hand edit")
        after = flags_of(proj)
        for key in ("roster", "practices"):
            assert after.get(key) == handset[key], (
                f"the project's `{key}` line was not kept: {handset[key]} -> {after.get(key)}")
        for key in ("include", "exclude"):
            assert after["stacks"].get(key) == handset["stacks"][key], (
                f"the project's `stacks.{key}` was not kept: {after['stacks']}")
        assert "bogus-stack" not in detected(proj), (
            f"`detected` was not rewritten by --apply: {detected(proj)}")
        return
    if case == "unknown-agent":
        before = tree(proj)
        r = apply(root, site, "--roster", "ch-no-such-agent")
        fault = "ch-no-such-agent"
    elif case == "unknown-pin":
        edit_flags(proj, lambda d: d["stacks"].__setitem__("include", ["no-such-stack"]))
        before = tree(proj)
        r = apply(root, site)
        fault = "no-such-stack"
    elif case == "unknown-practice":
        edit_flags(proj, lambda d: d.__setitem__("practices", ["no-such-practice"]))
        before = tree(proj)
        r = apply(root, site)
        fault = "no-such-practice"
    elif case == "not-json":
        (proj / FLAGS).write_text('{"flags": {not json\n', encoding="utf-8")
        before = tree(proj)
        r = apply(root, site, "--roster", "all")
        fault = "rmx-hooks.json"
    else:
        raise AssertionError(case)
    out = iu.out_of(r)
    assert r.returncode != 0, f"{case} was accepted:\n{out}"
    assert fault in out, f"the refusal does not name {fault!r}:\n{out}"
    changed = tree_diff(before, tree(proj))
    assert not changed, f"a refused --apply wrote files: {changed}\n{out}"


def _roster_without_a_project(site: str, base: Path) -> None:
    """M4: cwd with no `.refmatrix` above it and no `REFMATRIX_ROOT`, so `_root()` falls back to
    the global store; HOME and RMX_HOME are this case's own, so `~/.claude` is a sandbox path."""
    from tests import task21_1_support as h
    home = base / "m4home"
    nowhere = base / "m4cwd"
    (home / ".refmatrix").mkdir(parents=True)
    nowhere.mkdir()
    assert not any((d / ".refmatrix").is_dir() for d in [nowhere, *nowhere.parents]), (
        "fixture: a .refmatrix above the cwd; the case would not reach the global fallback")
    env = h.clean_env(HOME=str(home), RMX_HOME=str(home / ".refmatrix"), REFMATRIX_ROOT=None,
                      PYTHONPATH=site)
    r = subprocess.run([h.rmx_bin(), *BASE, "--apply", "--roster", "all"], env=env,
                       cwd=str(nowhere), capture_output=True, text=True, timeout=120)
    out = (r.stdout or "") + (r.stderr or "")
    assert r.returncode != 0, f"--roster with no project root was accepted:\n{out}"
    assert "--roster" in out, f"the refusal does not name --roster:\n{out}"
    wrote = sorted(p.relative_to(home).as_posix() for p in (home / ".claude").rglob("*")
                   if p.is_file()) if (home / ".claude").exists() else []
    assert not wrote, f"a refused --roster wrote under ~/.claude: {wrote}"


def _init_at_home(site: str, base: Path) -> None:
    """L334 c-M2: `rmx init` in the home directory is refused (M4 refuses any composition at
    home), naming `rmx init`, which the user typed, and saying that `--scope user` installs
    user-level hooks; never `--roster`, which the user did not type. Nothing reaches
    `~/.claude`. HOME and RMX_HOME are this case's own."""
    from tests import task21_1_support as h
    home = base / "m2home"
    home.mkdir()
    env = h.clean_env(HOME=str(home), RMX_HOME=str(home / ".refmatrix"), REFMATRIX_ROOT=None,
                      PYTHONPATH=site)
    r = subprocess.run([h.rmx_bin(), "init"], env=env, cwd=str(home), capture_output=True,
                       text=True, timeout=180)
    out = (r.stdout or "") + (r.stderr or "")
    assert r.returncode == 1, f"`rmx init` at the home directory exited {r.returncode}:\n{out}"
    assert "Traceback" not in out, out
    assert "rmx init" in out and "--scope user" in out, (
        f"the refusal does not name `rmx init` and `--scope user`:\n{out}")
    assert "--roster" not in out, f"the refusal names --roster, which was not typed:\n{out}"
    wrote = sorted(p.relative_to(home).as_posix() for p in (home / ".claude").rglob("*")
                   if p.is_file()) if (home / ".claude").exists() else []
    agents = [w for w in wrote if w.startswith(".claude/agents/")]
    assert not agents, f"a refused `rmx init` at home installed agents: {agents}"


# ---- AC-3: detection, branch by branch -------------------------------------------------------

_DETECT_CASES = ["manifest", "five-files", "four-files", "untracked-ignored", "vendored",
                 "framework-with-dep", "framework-without-dep", "framework-without-base",
                 "include",
                 "exclude-over-detection", "unmatched", "unmatched-python",
                 "no-tracked-file", "no-git"]


@pytest.mark.parametrize("case", _DETECT_CASES)
def test_detection(case, site):
    """AC-3 (#d2; ADR-0007 #stack-detection). Each branch asserts the recorded `stacks` key and
    the printed lines of `--apply --roster all`. (M3 MIN_FILES 5 -> 4, M4 untracked counted, M5
    a detection overriding `exclude`)"""
    root, proj = iu.sandbox()
    rule = proj / ".claude" / "rules" / "stack-fixlang.md"
    if case == "manifest":
        repo(proj, {"sub/fixlang.toml": "name = 'app'\n"})
        out = ok(apply(root, site, "--roster", "all"))
        det = detected(proj)
        assert "fixlang" in det and "fixlang.toml" in str(det["fixlang"].get("by")), det
        assert has_line(out, "fixlang", "fixlang.toml"), out
        assert rule.is_file(), f"a detected stack's rule was not installed:\n{out}"
    elif case == "five-files":
        repo(proj, fxl(5))
        out = ok(apply(root, site, "--roster", "all"))
        det = detected(proj)
        assert "fixlang" in det, f"5 tracked .fxl files did not detect fixlang: {det}\n{out}"
        assert ".fxl" in str(det["fixlang"].get("by")), det
        assert det["fixlang"].get("files") == 5, det
        assert has_line(out, "fixlang", ".fxl"), out
    elif case == "four-files":
        repo(proj, fxl(4))
        out = ok(apply(root, site, "--roster", "all"))
        assert "fixlang" not in detected(proj), f"4 files detected a stack:\n{out}"
        assert not rule.exists()
        assert "stacks" in flags_of(proj), "no `stacks` key recorded"
    elif case == "untracked-ignored":
        repo(proj, {**fxl(3), ".gitignore": "ignored/\n"})
        write(proj, {**fxl(2, "loose"), **fxl(2, "ignored")})
        out = ok(apply(root, site, "--roster", "all"))
        assert "fixlang" not in detected(proj), (
            f"untracked or ignored files were counted (3 tracked + 2 untracked + 2 ignored):\n"
            f"{detected(proj)}\n{out}")
        assert not rule.exists()
    elif case == "vendored":
        repo(proj, fxl(5, "vendor/lib"))
        out = ok(apply(root, site, "--roster", "all"))
        assert "fixlang" not in detected(proj), f"vendored files were counted:\n{out}"
        assert has_line(out, "vendor", "5"), f"the dropped vendored files are not counted:\n{out}"
    elif case == "framework-with-dep":
        repo(proj, {**fxl(5), **WITH_FIXWEB})
        out = ok(apply(root, site, "--roster", "all"))
        det = detected(proj)
        assert {"fixlang", "fixlang-web"} <= set(det), det
        assert "fixweb" in str(det["fixlang-web"].get("by")), det
        assert has_line(out, "fixlang-web", "fixweb"), out
        assert (proj / ".claude" / "rules" / "stack-fixlang-web.md").is_file()
    elif case == "framework-without-dep":
        repo(proj, {**fxl(5),
                    "package.json": json.dumps({"dependencies": {"other": "1"}}) + "\n",
                    "README.md": "This app could use fixweb one day.\n"})
        out = ok(apply(root, site, "--roster", "all"))
        det = detected(proj)
        assert "fixlang" in det and "fixlang-web" not in det, (
            f"a framework was detected without its dependency in a manifest's list: {det}")
        assert not (proj / ".claude" / "rules" / "stack-fixlang-web.md").exists()
    elif case == "framework-without-base":
        # L281 (T11): `requires` means the base stack is SELECTED (detected or included). With
        # the dependency in a manifest but fixlang neither detected nor chosen, fixlang-web is
        # not selected, and the run says so; once fixlang is included, it is.
        web_rule = proj / ".claude" / "rules" / "stack-fixlang-web.md"
        repo(proj, {**fxl(2), **WITH_FIXWEB})
        out = ok(apply(root, site, "--roster", "all"))
        assert "fixlang" not in detected(proj), detected(proj)
        assert not web_rule.exists() and not skill_file(proj, "fixrole-fixlang-web").exists(), (
            f"a framework was selected without its base stack:\n{out}")
        assert "fixrole-fixlang-web" not in (skills_of(agent(proj, "fixrole")) or [])
        said = [ln for ln in out.splitlines() if "fixlang-web" in ln
                and ("not selected" in ln or "requires" in ln)]
        assert said, f"no line says fixlang-web is not selected for want of fixlang:\n{out}"
        edit_flags(proj, lambda d: d["stacks"].__setitem__("include", ["fixlang"]))
        out = ok(apply(root, site))
        assert web_rule.is_file(), (
            f"the framework is not selected once its base stack is included:\n{out}")
    elif case == "include":
        repo(proj, {"README.md": "nothing of fixlang here\n"})
        ok(apply(root, site, "--roster", "all"))
        assert not rule.exists()
        edit_flags(proj, lambda d: d["stacks"].__setitem__("include", ["fixlang"]))
        out = ok(apply(root, site))
        assert stacks_of(proj).get("include") == ["fixlang"]
        assert "fixlang" not in detected(proj)
        assert rule.is_file(), f"an included stack's rule was not installed:\n{out}"
        assert has_line(out, "fixlang", "include"), out
    elif case == "exclude-over-detection":
        repo(proj, fxl(5))
        ok(apply(root, site, "--roster", "all"))
        assert rule.is_file()
        edit_flags(proj, lambda d: d["stacks"].__setitem__("exclude", ["fixlang"]))
        out = ok(apply(root, site))
        assert "fixlang" in detected(proj), "an excluded stack is still detected and recorded"
        assert stacks_of(proj).get("exclude") == ["fixlang"]
        assert not rule.exists(), f"a detection overrode the project's exclude:\n{out}"
        assert not skill_file(proj, "fixrole-fixlang").exists()
        assert has_line(out, "fixlang", "exclude"), out
    elif case == "unmatched":
        repo(proj, {**{f"z/f{i}.zzq": "z\n" for i in range(6)},
                    **{f"y/f{i}.yyq": "y\n" for i in range(4)}})
        out = ok(apply(root, site, "--roster", "all"))
        # L332 (4) M1: the tracked flags file records the unmatched extensions WITHOUT counts
        # (a count moves on every commit, so the file churned on every --apply); the printed
        # line keeps the count.
        assert unmatched_exts(stacks_of(proj).get("unmatched")) == [".zzq"], stacks_of(proj)
        assert has_line(out, ".zzq", "6"), f"the unmatched group is not printed:\n{out}"
        before = (proj / FLAGS).read_bytes()
        # only a count moves: .zzq 6 -> 7 (one more .yyq would cross MIN_FILES and rightly
        # add .yyq to `unmatched`, green-h1c1's catch on 0a6c0819)
        write(proj, {"z/f6.zzq": "z\n"})
        git(proj, "add", "--", "z/f6.zzq")
        git(proj, "commit", "-q", "-m", "one more .zzq")
        out = ok(apply(root, site))
        assert (proj / FLAGS).read_bytes() == before, (
            "the flags file changed on a commit that only moved counts:\n"
            f"{before.decode()}\n---\n{(proj / FLAGS).read_text()}")
        assert has_line(out, ".zzq", "7"), out
    elif case == "unmatched-python":
        # L332 (4) M1: a python pack exists with cells only (no rule half with `detect:`), so
        # "N tracked .py file(s) match no pack" misled; the line says the pack has cells only.
        repo(proj, {f"pkg/m{i}.py": "x = 1\n" for i in range(6)})
        out = ok(apply(root, site, "--roster", "all"))
        assert has_line(out, ".py", "python", "cells only", ci=True), (
            f"no line says the python pack has cells only:\n{out}")
    elif case == "no-tracked-file":
        repo(proj)
        write(proj, fxl(6))                  # on disk, never tracked
        out = ok(apply(root, site, "--roster", "all"))
        assert detected(proj) == {}, detected(proj)
        assert has_line(out, "no tracked file", ci=True), out
    elif case == "no-git":
        write(proj, {"sub/fixlang.toml": "name = 'x'\n", **fxl(6, ".")})
        out = ok(apply(root, site, "--roster", "all"))
        assert "fixlang" not in detected(proj), (
            f"outside git, a nested manifest or extension files detected a stack:\n{out}")
        assert has_line(out, "no .git", ci=True) or has_line(out, "not a git", ci=True), out
        write(proj, MANIFEST)
        out = ok(apply(root, site))
        assert "fixlang.toml" in str(detected(proj).get("fixlang", {}).get("by")), (
            f"a manifest at the root of a project with no .git was not read:\n{out}")
    else:
        raise AssertionError(case)


# ---- AC-4: a detection that cannot run is loud -----------------------------------------------

@pytest.fixture
def slow_git(tmp_path) -> Path:
    """A `git` PATH shim: `ls-files` is held (`exec sleep 30`); every other call is the real
    git. Registered in workflow/test_mock_registry.md."""
    real = shutil.which("git")
    assert real
    d = tmp_path / "shim"
    d.mkdir()
    g = d / "git"
    g.write_text("#!/bin/bash\n"
                 'for a in "$@"; do [ "$a" = ls-files ] && exec sleep 30; done\n'
                 f'exec "{real}" "$@"\n')
    g.chmod(0o755)
    return d


@pytest.mark.parametrize("case", ["index-unreadable", "git-held"])
def test_detection_failures(case, site, request):
    """AC-4 (#d2). An index `git` cannot read, and `ls-files` held past the knob: `--apply`
    exits non-zero and writes nothing; `--check` exits 1 and names it. (M6: a failed git read
    as "no stack")"""
    root, proj = iu.sandbox()
    repo(proj, fxl(5))
    ok(apply(root, site, "--roster", "all"))
    assert "fixlang" in detected(proj)
    env: dict = {}
    if case == "index-unreadable":
        (proj / ".git" / "index").write_bytes(b"this is not a git index\n")
        probe = subprocess.run(["git", "-C", str(proj), "ls-files"], capture_output=True)
        assert probe.returncode != 0, "the broken index is still readable"
    else:
        shim = request.getfixturevalue("slow_git")
        env = {"PATH": f"{shim}{os.pathsep}{os.environ['PATH']}", LS_FILES_TIMEOUT_ENV: "0.5"}
    before = tree(proj)
    r = apply(root, site, timeout=60, **env)
    out = iu.out_of(r)
    assert r.returncode != 0, f"--apply went on after detection failed ({case}):\n{out}"
    assert not tree_diff(before, tree(proj)), (
        f"--apply wrote after detection failed: {tree_diff(before, tree(proj))}\n{out}")
    named = has_line(out, "git", "ls-files") or has_line(out, "git", "detect", ci=True)
    assert named, f"the failure does not name git's detection read:\n{out}"
    if case == "git-held":
        # The budget is honoured by its mechanism, not by a wall clock (29.4 #r3-rule; CLAUDE.md
        # test discipline rule 6): the refusal names the knob and the test-sized value it read.
        # A child that ignored the knob would name the 10 s default (O9).
        assert has_line(out, LS_FILES_TIMEOUT_ENV, "0.5 s"), (
            f"the refusal does not name {LS_FILES_TIMEOUT_ENV} and its 0.5 s value:\n{out}")
    c = check(root, site, timeout=60, **env)
    cout = iu.out_of(c)
    assert c.returncode == 1, f"--check passed after detection failed ({case}):\n{cout}"
    assert has_line(cout, "git", "ls-files") or has_line(cout, "git", "detect", ci=True), cout


# ---- AC-5: packs follow the selection --------------------------------------------------------

@pytest.mark.parametrize("case", ["manifest-removed", "selected-not-installed",
                                  "one-more-file", "roster-limits-cells"])
def test_packs_follow_selection(case, site):
    """AC-5 (#d2 #d3). With the manifest tracked the pack's rule and the rostered roles' cells
    are installed; the manifest removed and committed: `--check` exits 1 naming `--apply`, and
    `--apply` removes them. One more file of the extension: `--check` exits 0 (names and what
    detected each are compared, never counts). No daemon is up; one check runs beside a held
    writer. (M7 counts compared, M8 an unselected pack left installed)"""
    root, proj = iu.sandbox()
    rule = proj / ".claude" / "rules" / "stack-fixlang.md"
    cells = [skill_file(proj, "fixrole-fixlang"), skill_file(proj, "ch-builder-fixlang")]
    if case == "manifest-removed":
        repo(proj, MANIFEST)
        out = ok(apply(root, site, "--roster", "all"))
        assert rule.is_file() and "STACK-FIXLANG-RULE-TEXT" in rule.read_text(), out
        assert all(c.is_file() for c in cells), f"cells not installed:\n{out}"
        ok(check(root, site), "--check after a composed --apply")
        git(proj, "rm", "-q", "fixlang.toml")
        git(proj, "commit", "-q", "-m", "drop the manifest")
        c = check(root, site)
        cout = iu.out_of(c)
        assert c.returncode == 1, f"a pack of a stack no longer detected passed --check:\n{cout}"
        assert has_line(cout, "fixlang", "--apply"), cout
        out = ok(apply(root, site))
        left = [p for p in [rule, *cells] if p.exists()]
        assert not left, f"--apply left the unselected pack installed: {left}\n{out}"
        assert "fixrole-fixlang" not in (skills_of(agent(proj, "fixrole")) or [])
        ok(check(root, site), "--check after the pack was removed")
    elif case == "selected-not-installed":
        repo(proj, {"README.md": "no stack yet\n"})
        ok(apply(root, site, "--roster", "all"))
        assert not rule.exists()
        write(proj, MANIFEST)
        git(proj, "add", "fixlang.toml")
        git(proj, "commit", "-q", "-m", "add the manifest")
        c = check(root, site)
        cout = iu.out_of(c)
        assert c.returncode == 1, f"a detected stack whose pack is not installed passed:\n{cout}"
        assert has_line(cout, "fixlang", "--apply"), cout
        ok(apply(root, site))
        assert rule.is_file() and all(c.is_file() for c in cells)
        ok(check(root, site))
    elif case == "one-more-file":
        repo(proj, fxl(5))
        ok(apply(root, site, "--roster", "all"))
        assert rule.is_file()
        ok(check(root, site))
        repo_files = fxl(6)
        write(proj, repo_files)
        git(proj, "add", "--", *repo_files)
        git(proj, "commit", "-q", "-m", "one more")
        before = (proj / FLAGS).read_bytes()
        held = iu.held_writer(root)
        try:
            c = check(root, site, timeout=60)
        finally:
            held.close()
        assert c.returncode == 0, (
            f"--check failed on a changed file count (counts compared):\n{iu.out_of(c)}")
        assert (proj / FLAGS).read_bytes() == before, "--check wrote the flags file"
    elif case == "roster-limits-cells":
        repo(proj, MANIFEST)
        out = ok(apply(root, site, "--roster", "fixrole"))
        assert rule.is_file(), "the rule half binds every role; it was not installed"
        assert cells[0].is_file(), f"the rostered role's cell is missing:\n{out}"
        assert not cells[1].exists(), "a cell of a role not in the roster was installed"
        assert not (proj / ".claude" / "agents" / "ch-builder.md").exists()
    else:
        raise AssertionError(case)


# ---- AC-6: the composed agent ----------------------------------------------------------------

def _composed_project(root: Path, proj: Path, site: str) -> None:
    """fixlang and fixlang-web detected, the fixture practice active, a local skill bound to
    fixrole and fixrole's overlay: one skill of each D3 source."""
    repo(proj, {**fxl(5), **WITH_FIXWEB})
    write(proj, {".claude/skills/my-fixrole-notes/SKILL.md":
                 local_skill("fixrole", "my-fixrole-notes", "MY-FIXROLE-NOTES-TEXT"),
                 ".claude/agents/fixrole.local.md":
                 "# fixrole overlay\n\nFIXROLE-OVERLAY-TEXT: this project's facts.\n"})
    ok(apply(root, site, "--roster", "all"))
    edit_flags(proj, lambda d: d.__setitem__("practices", ["fixture-practice"]))
    ok(apply(root, site))


@pytest.mark.parametrize("case", ["each-source", "no-skills", "hand-edited-list",
                                  # L332 (4) M2, M5 (bsd-h1c1 r1)
                                  "unreadable-target", "core-with-skills",
                                  # bug-642: a core with skills to preload and no marker
                                  "core-without-preloads-marker",
                                  # L334 c-S1, c-M1 (bsd-h1c1 confirm)
                                  "unreadable-target-uncomposed-init",
                                  "read-only-edited-composed", "read-only-edited-uncomposed",
                                  # bug-387 (bsd-pass-r4, 2026-11-29)
                                  "force-keeps-project-id"])
def test_agent_render(case, site, tmp_path, monkeypatch):
    """AC-6 (#d3). The installed agent is its core plus ONE `skills:` line in D3's order:
    practice, template skills bound by SubagentStart, cells of selected stacks, local skills,
    `<role>-local`. A role with none has no line. A hand-edited list is out of sync. (M9)

    Not tested here: I1.d's `test_preload_lists_match_skill_binds` (I1.d has not merged).

    L332 (4): M2, an unreadable agent target makes `--apply` exit 1 naming it, with no
    traceback and before any write (settings.json, removed first, is not rewritten); M5, a core
    that already has `skills:` is refused (it rendered two `skills:` keys)."""
    root, proj = iu.sandbox()
    if case == "unreadable-target-uncomposed-init":
        _uncomposed_init_unreadable(root, proj, tmp_path, monkeypatch)
        return
    if case == "read-only-edited-uncomposed":
        _read_only_edited_uncomposed(root, proj, site)
        return
    if case in ("core-with-skills", "core-without-preloads-marker"):
        own = iu.overlay_pythonpath(iu.build_overlay_site(tmp_path / "site", ships=SHIPS))
        core = site_templates(own) / "agents" / "fixrole.md"
        if case == "core-with-skills":
            lines = core.read_text(encoding="utf-8").splitlines(keepends=True)
            lines.insert(lines.index("---\n", 1), "skills: [guide-for-fixrole]\n")
            core.write_text("".join(lines), encoding="utf-8")
        else:
            # bug-642: without the marker the render could not name the preloads for a
            # teammate, so the core is refused, not rendered with a list nobody can read
            core.write_text(core.read_text(encoding="utf-8").replace(PRELOADS_MARKER, ""),
                            encoding="utf-8")
        repo(proj, fxl(5))
        before = tree(proj)
        r = apply(root, own, "--roster", "all")
        out = iu.out_of(r)
        assert r.returncode != 0, f"a {case} core was rendered:\n{out}"
        word = "skills" if case == "core-with-skills" else "rmx:preloads"
        assert has_line(out, "fixrole", word), f"the refusal does not name the core:\n{out}"
        assert "Traceback" not in out, out
        assert not tree_diff(before, tree(proj)), tree_diff(before, tree(proj))
        return
    if case == "force-keeps-project-id":
        _force_keeps_project_id(root, proj, tmp_path)
        return
    _composed_project(root, proj, site)
    core = (site_templates(site) / "agents" / "fixrole.md").read_text(encoding="utf-8")
    if case == "each-source":
        text = agent(proj, "fixrole")
        assert skills_of(text) == FIXROLE_LIST, (
            f"fixrole's list is {skills_of(text)}; D3's order is {FIXROLE_LIST}")
        assert without_skills_line(without_stamp(without_stance(without_preloads(text)))) == (
            core), ("the installed agent is not its core plus the one `skills:` line, its preload "
                    "fallback (bug-642), the stance and the stamp")
        assert "installed_from:" in text, "task-H1.c D7: the installed agent carries no stamp"
        missing = [s for s in FIXROLE_LIST if not skill_file(proj, s).is_file()]
        assert not missing, f"listed skills not installed: {missing}"
        assert skills_of(agent(proj, "ch-builder")) is not None
        assert "ch-builder-fixlang" in skills_of(agent(proj, "ch-builder"))
        assert not set(FIXROLE_LIST) & set(skills_of(agent(proj, "ch-builder"))), (
            "a skill bound to fixrole reached another role's list")
        ok(check(root, site))
    elif case == "no-skills":
        text = agent(proj, "ch-alignment")
        assert skills_of(text) is None, f"a role with no skill got a list: {skills_of(text)}"
        want = (site_templates(site) / "agents" / "ch-alignment.md").read_text(encoding="utf-8")
        assert without_stamp(without_stance(text)) == want and "installed_from:" in text, (
            "a role with no skill is not its core, byte for byte, plus its stamp (H1.c D7)")
    elif case == "hand-edited-list":
        p = proj / ".claude" / "agents" / "fixrole.md"
        text = p.read_text(encoding="utf-8")
        swapped = FIXROLE_LIST[:]
        swapped[1], swapped[2] = swapped[2], swapped[1]
        edited = "".join(f"skills: [{', '.join(swapped)}]\n" if ln.startswith("skills:")
                         else ln for ln in text.splitlines(keepends=True))
        assert edited != text
        p.write_text(edited, encoding="utf-8")
        c = check(root, site)
        cout = iu.out_of(c)
        assert c.returncode == 1, f"a hand-edited `skills:` list passed --check:\n{cout}"
        assert has_line(cout, "fixrole.md", "--apply"), cout
        assert has_line(cout, "fixrole.md", "out of sync"), cout
    elif case == "unreadable-target":
        target = proj / ".claude" / "agents" / "ch-alignment.md"
        settings = proj / ".claude" / "settings.json"
        settings.unlink()
        os.chmod(target, 0o000)
        try:
            r = apply(root, site)
            out = iu.out_of(r)
        finally:
            os.chmod(target, 0o644)
        assert r.returncode == 1, f"--apply over an unreadable agent exited {r.returncode}:\n{out}"
        assert "Traceback" not in out, f"an unreadable target is a traceback:\n{out}"
        assert has_line(out, "ch-alignment.md"), f"the refusal does not name the file:\n{out}"
        assert not settings.exists(), (
            f"--apply wrote settings.json before refusing the unreadable target:\n{out}")
    elif case == "read-only-edited-composed":
        # L334 c-M1: the preflight checks writability only where the writer will write; an
        # edited agent with no --force is skipped by the writer, so a read-only one is skipped
        # too (exit 0, the skip names --force); with --force it is refused, before any write.
        target = proj / ".claude" / "agents" / "ch-bsd.md"
        edited = target.read_bytes() + b"\nHAND-EDIT-cm1: a project line.\n"
        target.write_bytes(edited)
        os.chmod(target, 0o444)
        settings = proj / ".claude" / "settings.json"
        try:
            r = apply(root, site)
            out = iu.out_of(r)
            assert r.returncode == 0, (
                f"a read-only edited agent the writer skips refused --apply:\n{out}")
            assert has_line(out, "ch-bsd.md", "--force"), f"no skip line names --force:\n{out}"
            assert target.read_bytes() == edited
            settings.unlink()
            r = apply(root, site, "--force")
            out = iu.out_of(r)
        finally:
            os.chmod(target, 0o644)
        assert r.returncode == 1, f"--force over a read-only agent exited {r.returncode}:\n{out}"
        assert "Traceback" not in out, out
        assert has_line(out, "ch-bsd.md", "cannot write"), out
        assert target.read_bytes() == edited and not settings.exists(), (
            f"--apply --force wrote before refusing the read-only target:\n{out}")
    else:
        raise AssertionError(case)


def test_builder_preloads_the_tdd_practice_skills(site):
    """Row 1l, bug-456 (L392). Through `rmx install-hooks --apply` on a throwaway project with
    the real tdd practice selected, ch-builder's `skills:` line names `dispatch-red-green` and
    `mutation-loop` (their SubagentStart binds name ch-builder, the one build agent), and no
    other role's line names either: the binds named ch-test-engineer and ch-implementer, which
    no roster holds, so the builder preloaded neither."""
    root, proj = iu.sandbox()
    repo(proj, fxl(5))
    ok(apply(root, site, "--roster", "all"))
    edit_flags(proj, lambda d: d.__setitem__("practices", ["tdd"]))
    ok(apply(root, site))
    got = skills_of(agent(proj, "ch-builder"))
    assert got is not None and {"dispatch-red-green", "mutation-loop"} <= set(got), got
    others = {r: skills_of(agent(proj, r)) or [] for r in ("ch-architect", "ch-bsd", "ch-runner")}
    leaked = {r: sorted({"dispatch-red-green", "mutation-loop"} & set(v))
              for r, v in others.items() if {"dispatch-red-green", "mutation-loop"} & set(v)}
    assert not leaked, leaked



# ---- task 24.8 R7, q4 (AC-4): every MCP tool an agent names is a mod tool ---------------------
#
# L364: the mod registers each model verb `rmx_<t>` as `mcp__rmx__<t>`; `mcp__refmatrix__rmx_<v>`
# was `rmx mcp`'s name, which leaves Claude Code at 24.8. An agent's `tools:` that names a tool
# nobody serves loses it silently, so absence of the old prefix is not enough (a typo or a later
# verb rename passes it): each `mcp__` tool must be `mcp__rmx__<t>` with `rmx_<t>` a model verb.

def _agent_tools(text: str) -> "list[str]":
    """The `tools:` of an agent file's frontmatter, either form (`[A, B]` or `A, B`)."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return []
    for ln in lines[1:]:
        if ln.strip() == "---":
            break
        if ln.startswith("tools:"):
            raw = ln[len("tools:"):].strip().strip("[]")
            return [t.strip().strip("'\"") for t in raw.split(",") if t.strip()]
    return []


def _mod_tool_problems(role: str, text: str, model_verbs: "set[str]") -> "list[str]":
    out = []
    for t in _agent_tools(text):
        if not t.startswith("mcp__"):
            continue
        if not (t.startswith("mcp__rmx__") and f"rmx_{t[len('mcp__rmx__'):]}" in model_verbs):
            out.append(f"{role} names {t}, not mcp__rmx__<a model verb>")
    return out


def test_every_mcp_tool_an_agent_names_is_a_mod_tool(site):
    """Task 24.8 R7, q4 (AC-4; red-list row 8): through `rmx install-hooks --apply --roster all`
    in a throwaway project, every `mcp__` tool each rendered agent's `tools:` names is
    `mcp__rmx__<t>` with `rmx_<t>` a model-surface verb (`verbs.VERBS`, the set `modgen` registers
    and `mcp.TOOLS` serves). The checker is first seen to flag a planted `mcp__rmx__nope` and to
    pass the seven read tools as the mod names them; the walk must read every packaged core that
    names an MCP tool. HEAD: the cores name `mcp__refmatrix__rmx_<v>`."""
    from refmatrix.verbs import VERBS
    model = {n for n, v in VERBS.items() if v.surface == "model"}
    seven = ("context", "query", "search", "memory_recall", "graph", "locate", "where")
    good = "---\nname: x\ntools: [Read, " + ", ".join(f"mcp__rmx__{t}" for t in seven) + "]\n---\n"
    assert _mod_tool_problems("planted", good, model) == [], "the checker refuses the mod's seven"
    bad = good.replace("mcp__rmx__where", "mcp__rmx__nope")
    assert _mod_tool_problems("planted", bad, model) == [
        "planted names mcp__rmx__nope, not mcp__rmx__<a model verb>"], "the plant is not caught"

    root, proj = iu.sandbox()
    repo(proj, fxl(5))
    ok(apply(root, site, "--roster", "all"))
    cores = {p.stem for p in (site_templates(site) / "agents").glob("*.md")
             if any(t.startswith("mcp__") for t in _agent_tools(p.read_text(encoding="utf-8")))}
    rendered = {p.stem: p.read_text(encoding="utf-8")
                for p in sorted((proj / ".claude" / "agents").glob("*.md"))
                if not p.stem.endswith(".local")}
    assert cores and cores <= set(rendered), (
        f"fixture: the render lacks cores that name MCP tools: {sorted(cores - set(rendered))}")
    problems = [pr for role, text in rendered.items()
                for pr in _mod_tool_problems(role, text, model)]
    shown = "; ".join(problems[:3]) + (f" (+{len(problems) - 3} more)" if len(problems) > 3 else "")
    assert not problems, shown

def _force_keeps_project_id(root: Path, proj: Path, tmp_path: Path) -> None:
    """bug-387: a project's agent carries its own GMD `id:` (`<project>/ch-bsd`, task-H1.a
    AC-2), and other docs link to it. When the packaged core changes (a release edits
    `ch-bsd.md`), `install-hooks --apply --force` rewrites the copy with the new core and must
    keep that id; at aa2eae1d it wrote the core's own `id: ch-bsd`, so every
    `[[<project>/ch-bsd#...]]` link dangled."""
    own = iu.overlay_pythonpath(iu.build_overlay_site(tmp_path / "site", ships=SHIPS))
    _composed_project(root, proj, own)
    target = proj / ".claude" / "agents" / "ch-bsd.md"
    text = target.read_text(encoding="utf-8")
    assert "\nid: ch-bsd\n" in text, (
        f"the installed ch-bsd has no `id: ch-bsd` line:\n{text[:400]}")
    target.write_text(text.replace("\nid: ch-bsd\n", "\nid: myproj/ch-bsd\n", 1), encoding="utf-8")
    ok(check(root, own), "--check over a copy that differs only by its own id")
    core = site_templates(own) / "agents" / "ch-bsd.md"
    core.write_text(core.read_text(encoding="utf-8") + "\nNEW-CORE-LINE-387: a release edit.\n",
                    encoding="utf-8")
    out = ok(apply(root, own, "--force"), "--apply --force over a stale core")
    after = target.read_text(encoding="utf-8")
    assert "NEW-CORE-LINE-387" in after, f"--force did not write the new core:\n{out}"
    ids = [ln for ln in after.split("\n---\n", 1)[0].splitlines() if ln.startswith("id:")]
    assert ids == ["id: myproj/ch-bsd"], f"--apply --force reset the project's own id: {ids}"
    ok(check(root, own), "--check after --apply --force")


def _uncomposed_init_unreadable(root: Path, proj: Path, tmp_path: Path, monkeypatch) -> None:
    """L334 c-S1, bsd's sandbox G: an uncomposed project (a flags file, no roster) whose
    settings.json and `.git/hooks/post-commit` are deleted and one agent is chmod 000. `rmx init`
    exits 1 naming the agent, and its "nothing was written" is true: neither file is rewritten
    (at caf94e7c both were, because install() ran before the agents' preflight)."""
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))     # the child's HOME (`run_rmx` passes it)
    env: dict = {}
    repo(proj, {"README.md": "an uncomposed project\n"})
    ok(iu.rmx(root, "install-hooks", "--no-briefing", "--no-agent-env", "--no-search", "--apply",
              **env), "--apply with no roster (git hooks on)")
    assert "roster" not in flags_of(proj), flags_of(proj)
    ok(iu.rmx(root, "init", timeout=180, **env), "a first rmx init")
    target = proj / ".claude" / "agents" / "ch-alignment.md"
    settings = proj / ".claude" / "settings.json"
    hook = proj / ".git" / "hooks" / "post-commit"
    assert target.is_file() and settings.is_file() and hook.is_file(), "fixture: not installed"
    settings.unlink()
    hook.unlink()
    os.chmod(target, 0o000)
    try:
        r = iu.rmx(root, "init", timeout=180, **env)
        out = iu.out_of(r)
    finally:
        os.chmod(target, 0o644)
    assert r.returncode == 1, f"rmx init over an unreadable agent exited {r.returncode}:\n{out}"
    assert "Traceback" not in out, out
    assert has_line(out, "ch-alignment.md"), f"the refusal does not name the agent:\n{out}"
    left = [p.relative_to(proj).as_posix() for p in (settings, hook) if p.exists()]
    assert not left, f"rmx init wrote {left} before refusing the unreadable agent:\n{out}"


def _read_only_edited_uncomposed(root: Path, proj: Path, site: str) -> None:
    """L334 c-M1 on the uncomposed path: an edited, read-only packaged skill is skipped by a
    plain --apply (exit 0, the skip names --force), not refused."""
    repo(proj, {"README.md": "an uncomposed project\n"})
    ok(apply(root, site), "--apply with no roster")
    target = skill_file(proj, "guide-for-fixrole")
    assert target.is_file(), "fixture: the packaged skill is not installed"
    edited = target.read_bytes() + b"\nHAND-EDIT-cm1u\n"
    target.write_bytes(edited)
    os.chmod(target, 0o444)
    try:
        r = apply(root, site)
        out = iu.out_of(r)
    finally:
        os.chmod(target, 0o644)
    assert r.returncode == 0, f"a read-only edited skill the writer skips refused --apply:\n{out}"
    assert has_line(out, "guide-for-fixrole", "--force"), f"no skip line names --force:\n{out}"
    assert target.read_bytes() == edited


# ---- AC-7: the overlay by preload ------------------------------------------------------------

OVERLAY = ".claude/agents/ch-builder.local.md"
OVERLAY_BODY = ("# ch-builder: this project's overlay\n\n"
                "OVERLAY-TOKEN-71: run the verify set on a lane slot.\n")


def expected_preloads(role: str, cells: "list[str]", *, overlay: bool) -> "list[str]":
    """`role`'s `skills:` list in a sandbox project, derived from D3's order (practice skills,
    template skills, cells of selected stacks, local skills, `<role>-local`) and I1.d's spec
    table (`tests/test_instruction_units.py` `_SKILLS`, `_PRACTICE_SKILLS`), not retyped (L336
    item 2). A sandbox project has no local skill: `L`-layer skills live in this checkout's
    `.claude/`. Practice skills keep the table's order; template skills are sorted."""
    from tests import test_instruction_units as tiu
    practice = [s for s in tiu._PRACTICE_SKILLS if role in tiu._SKILLS[s][1]]
    template = sorted(s for s, spec in tiu._SKILLS.items()
                      if spec[0] == "T" and role in spec[1] and s not in practice)
    return practice + template + list(cells) + ([f"{role}-local"] if overlay else [])


def overlay_line(role: str) -> str:
    """L332 (1): the canonical overlay line every core carries until H1.f."""
    return (f"If your preloaded skills do not include `{role}-local` and "
            f"`.claude/agents/{role}.local.md` exists, read it first.")


def _uncomposed_init_force(root: Path, proj: Path, tmp_path: Path, monkeypatch) -> None:
    """bsd-h1c1 r1 B1 probe 1 (sandbox C), through the real package: a flags file with no
    roster, a stale ch-bsd agent and `ch-bsd.local.md`; `rmx init --force` refreshes the core."""
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    repo(proj, {"README.md": "an uncomposed project\n"})
    ok(iu.rmx(root, *BASE, "--apply"), "--apply with no roster")
    assert "roster" not in flags_of(proj), flags_of(proj)
    write(proj, {".claude/agents/ch-bsd.md": "---\nname: ch-bsd\n---\n\nAn old core.\n",
                 ".claude/agents/ch-bsd.local.md": "# ch-bsd overlay\n\nRULE: never touch the "
                 "live store.\n"})
    out = ok(iu.rmx(root, "init", "--force", timeout=180), "rmx init --force")
    text = (proj / ".claude" / "agents" / "ch-bsd.md").read_text(encoding="utf-8")
    assert "An old core." not in text, f"rmx init --force did not refresh the core:\n{out}"
    assert overlay_line("ch-bsd") in text, (
        f"the refreshed ch-bsd core does not point at its overlay ({overlay_line('ch-bsd')!r})")
    assert "roster" not in flags_of(proj), "rmx init --force composed an uncomposed project"
    assert not (proj / ".claude" / "skills" / "ch-bsd-local").exists(), (
        "an uncomposed project got an overlay skill")


@pytest.mark.parametrize("case", ["renders-last", "edited-without-apply", "deleted",
                                  # L332 (1), bsd-h1c1 r1 B1: the overlay reaches its agent in
                                  # both modes
                                  "uncomposed-init-force", "composed-core-line",
                                  # bug-642: a teammate gets no preloaded body; each skill is
                                  # named in the rendered fallback, and a planted one fails
                                  "preload-fallback", "preload-planted-skill",
                                  # L336 item 2: a wrong order fails
                                  "planted-wrong-order"])
def test_overlay_skill(case, site, tmp_path, monkeypatch):
    """AC-7 (#d4). `.claude/agents/<role>.local.md` renders `.claude/skills/<role>-local/SKILL.md`
    (generated frontmatter: a description of at most 120 characters and "edit the overlay, not
    this file"; the overlay's body), last in the list. Edited without `--apply`: exit 1 naming
    `--apply`. Deleted: `--apply` removes the skill and the entry. (M9)

    L332 (1): until H1.f composes the last consumer, every core carries one canonical line
    pointing at its overlay. `uncomposed-init-force`: a project with no roster and a
    `ch-bsd.local.md`; `rmx init --force` writes a ch-bsd core that names the overlay, renders
    no skill and records no roster. `composed-core-line`: a composed agent is its core (the
    canonical line unchanged) plus the `skills:` line that preloads `<role>-local`."""
    root, proj = iu.sandbox()
    if case == "uncomposed-init-force":
        _uncomposed_init_force(root, proj, tmp_path, monkeypatch)
        return
    repo(proj, fxl(5))
    write(proj, {OVERLAY: OVERLAY_BODY})
    ok(apply(root, site, "--roster", "all"))
    sk = skill_file(proj, "ch-builder-local")
    if case == "renders-last":
        assert sk.is_file(), "the overlay was not rendered as a skill"
        text = sk.read_text(encoding="utf-8")
        assert text.startswith("---\n"), text[:200]
        head, _, body = text[4:].partition("\n---\n")
        fm = yaml.safe_load(head) or {}
        assert fm.get("name") == "ch-builder-local", fm
        desc = fm.get("description")
        assert isinstance(desc, str) and 0 < len(desc) <= 120, f"description: {desc!r}"
        assert "edit the overlay" in head.lower(), f"no 'edit the overlay' in:\n{head}"
        assert OVERLAY_BODY.strip() in body, f"the overlay's body is not the skill's:\n{body}"
        want = expected_preloads("ch-builder", ["ch-builder-fixlang"], overlay=True)
        assert skills_of(agent(proj, "ch-builder")) == want, (
            skills_of(agent(proj, "ch-builder")), want)
        ok(check(root, site))
    elif case == "edited-without-apply":
        (proj / OVERLAY).write_text(OVERLAY_BODY + "OVERLAY-EDIT-2: one more fact.\n")
        c = check(root, site)
        cout = iu.out_of(c)
        assert c.returncode == 1, f"an overlay edited without --apply passed --check:\n{cout}"
        assert (has_line(cout, "ch-builder-local", "--apply")
                or has_line(cout, "ch-builder.local.md", "--apply")), cout
        ok(apply(root, site))
        assert "OVERLAY-EDIT-2" in sk.read_text(encoding="utf-8")
        ok(check(root, site))
    elif case == "composed-core-line":
        text = agent(proj, "ch-builder")
        core = (site_templates(site) / "agents" / "ch-builder.md").read_text(
            encoding="utf-8")
        line = overlay_line("ch-builder")
        assert line in core, f"the ch-builder core lacks the canonical line {line!r}"
        assert without_skills_line(without_stamp(without_stance(without_preloads(text)))) == (
            core), ("the composed agent is not its core (canonical line unchanged) plus one "
                    "`skills:` line, its preload fallback and its stamp (H1.c D7, bug-642)")
        assert skills_of(text)[-1] == "ch-builder-local", skills_of(text)
    elif case == "preload-fallback":
        # bug-642: every rendered definition with a `skills:` line names each of its skills in
        # the fallback a named teammate reads
        agents = sorted(p for p in (proj / ".claude" / "agents").glob("*.md")
                        if not p.name.endswith(".local.md"))
        listed = [p.name for p in agents if skills_of(p.read_text(encoding="utf-8"))]
        assert "ch-builder.md" in listed, f"no rendered agent carries a `skills:` line: {listed}"
        bad = {p.name: preload_fallback_problems(p.read_text(encoding="utf-8")) for p in agents}
        bad = {k: v for k, v in bad.items() if v}
        assert not bad, f"rendered agents whose fallback misses a preloaded skill: {bad}"
    elif case == "preload-planted-skill":
        # the guard can fire: a skill added to the `skills:` line without a render is named by
        # neither the fallback nor --check's current class, until --apply renders it again
        p = proj / ".claude" / "agents" / "ch-builder.md"
        text = p.read_text(encoding="utf-8")
        want = skills_of(text)
        planted = "".join(f"skills: [{', '.join(want + ['planted-642'])}]\n"
                          if ln.startswith("skills:") else ln
                          for ln in text.splitlines(keepends=True))
        p.write_text(planted, encoding="utf-8")
        problems = preload_fallback_problems(planted)
        assert problems and "planted-642" in problems[0], problems
        c = check(root, site)
        assert c.returncode == 1, f"a planted preload passed --check:\n{iu.out_of(c)}"
        ok(apply(root, site))
        text = p.read_text(encoding="utf-8")
        assert skills_of(text) == want and preload_fallback_problems(text) == [], (
            skills_of(text), preload_fallback_problems(text))
    elif case == "deleted":
        (proj / OVERLAY).unlink()
        out = ok(apply(root, site))
        assert not sk.parent.exists(), f"--apply left the overlay skill of a deleted overlay:\n{out}"
        want = expected_preloads("ch-builder", ["ch-builder-fixlang"], overlay=False)
        assert skills_of(agent(proj, "ch-builder")) == want, (
            skills_of(agent(proj, "ch-builder")), want)
        ok(check(root, site))
    elif case == "planted-wrong-order":
        # the expectation can fail: the derived list with the overlay moved first is not it, and
        # --check fails on the installed file carrying it
        want = expected_preloads("ch-builder", ["ch-builder-fixlang"], overlay=True)
        wrong = [want[-1]] + want[:-1]
        f = proj / ".claude" / "agents" / "ch-builder.md"
        f.write_text("".join(f"skills: [{', '.join(wrong)}]\n" if ln.startswith("skills:")
                             else ln for ln in f.read_text(encoding="utf-8")
                             .splitlines(keepends=True)), encoding="utf-8")
        assert skills_of(agent(proj, "ch-builder")) == wrong != want
        c = check(root, site)
        cout = iu.out_of(c)
        assert c.returncode == 1, f"a wrong preload order passed --check:\n{cout}"
        assert has_line(cout, "ch-builder.md", "--apply"), cout
    else:
        raise AssertionError(case)


# ---- AC-8: the preload budget ----------------------------------------------------------------

def _sized(line_hits: "list[str]", n: int) -> bool:
    return any(f"{n:,}" in ln or str(n) in ln for ln in line_hits)


@pytest.mark.parametrize("case", ["over-budget", "cell-over-6000", "long-body-printed"])
def test_preload_budget(case, site, tmp_path):
    """AC-8 (#d5). Over a knob-sized budget `--apply` refuses, names each skill and its bytes,
    and writes nothing; the same project applies at the real default. A 6,001 B cell is
    refused, a 6,000 B one is not. A body over 10,000 B is printed. (M10)"""
    root, proj = iu.sandbox()
    repo(proj, MANIFEST)
    if case == "over-budget":
        # task-H1.c D7: what is preloaded is the installed copy, the template plus its stamp
        from refmatrix import instructions
        sizes = {s: len(instructions.stamp_bytes(
                     (site_templates(site) / "skills" / s / "SKILL.md").read_bytes()))
                 for s in ("guide-for-fixrole", "fixrole-fixlang")}
        budget = sum(sizes.values()) - 100
        assert len((site_templates(site) / "skills" / "ch-builder-fixlang" / "SKILL.md")
                   .read_bytes()) < budget
        before = tree(proj)
        r = apply(root, site, "--roster", "all", **{PRELOAD_BUDGET_ENV: str(budget)})
        out = iu.out_of(r)
        assert r.returncode != 0, f"a list over the {budget} B budget was accepted:\n{out}"
        for s, n in sizes.items():
            hits = [ln for ln in out.splitlines() if s in ln]
            assert hits and _sized(hits, n), f"the refusal does not name {s} with {n} B:\n{out}"
        assert not tree_diff(before, tree(proj)), tree_diff(before, tree(proj))
        ok(apply(root, site, "--roster", "all"), "the same project at the real default")
    elif case == "cell-over-6000":
        own = iu.overlay_pythonpath(iu.build_overlay_site(tmp_path / "site", ships=SHIPS))
        cell = site_templates(own) / "skills" / "fixrole-fixlang" / "SKILL.md"
        base = cell.read_text(encoding="utf-8").rstrip("\n") + "\n\n"

        def pad(total: int) -> None:
            cell.write_text(base + "x" * (total - len(base.encode()) - 1) + "\n",
                            encoding="utf-8")
            assert len(cell.read_bytes()) == total
        pad(CELL_MAX_BYTES + 1)
        before = tree(proj)
        r = apply(root, own, "--roster", "all")
        out = iu.out_of(r)
        assert r.returncode != 0, f"a 6,001 B cell was accepted:\n{out}"
        hits = [ln for ln in out.splitlines() if "fixrole-fixlang" in ln]
        assert hits and _sized(hits, CELL_MAX_BYTES + 1), out
        assert not tree_diff(before, tree(proj)), tree_diff(before, tree(proj))
        pad(CELL_MAX_BYTES)
        ok(apply(root, own, "--roster", "all"), "a 6,000 B cell")
    elif case == "long-body-printed":
        long_body = "# overlay\n\n" + "".join(f"LONG-OVERLAY line {i:05d}: a fact.\n"
                                             for i in range(380))
        assert len(long_body.encode()) > 10_000
        write(proj, {OVERLAY: long_body})
        out = ok(apply(root, site, "--roster", "all"))
        hits = [ln for ln in out.splitlines() if "ch-builder-local" in ln]
        assert any("10,000" in ln or "10000" in ln or "compaction" in ln.lower()
                   for ln in hits), f"a body over 10,000 B is not printed:\n{out}"
    else:
        raise AssertionError(case)


# ---- task-H1.c3: practice selection (#d10, AC-17) and the stance (#d11, AC-18) -------------

FIXTURE_STANCE = "FIXTURE-PRACTICE-STANCE"
STANCE_ROLES = ("fixrole", "ch-builder")
_TDD_UNITS = ("test-output-to-file", "no-skipped-groups", "commit-before-mutation")


def compiled_doc(proj: Path) -> dict:
    p = proj / iu.COMPILED
    assert p.is_file(), f"no compiled file at {p}"
    return json.loads(p.read_text(encoding="utf-8"))


def compiled_ids(proj: Path) -> "set[str]":
    return {u["id"] for u in compiled_doc(proj)["units"]}


def compose_roles(proj: Path, practices, roles=STANCE_ROLES) -> None:
    iu.compose_flags(proj, practices=practices,
                     roster={"agents": list(roles), "commands": []})


@pytest.mark.parametrize("case", ["fixture", "none", "local"])
def test_practice_selection(case, site):
    """AC-17 (#d10, #d14). `fixture`: the fixture practice selected, its units are compiled
    (and tdd's are not), the compiled file records it with its source, `--check` prints it
    with `packaged`. `none` (`practices: []`): no practice unit in the compiled file, no
    stance in any file, `--check` prints `practice: none`. `local`: a local pack
    (`.claude/practices/fixp/`) selected is compiled, printed as `local`, and `--check` runs
    its fixtures (a planted failing fixture fails it, named). M17 (`[]` still compiling the
    pack) fails `none`."""
    root, proj = iu.sandbox()
    repo(proj, MANIFEST)
    practices = {"fixture": ["fixture-practice"], "none": [], "local": [iu.FIXP]}[case]
    if case == "local":
        iu.write_local_pack(proj)
    compose_roles(proj, practices)
    ok(apply(root, site), f"--apply with practices {practices}")
    ids = compiled_ids(proj)
    recorded = compiled_doc(proj).get("practices")
    c = check(root, site)
    out = iu.out_of(c)
    assert c.returncode == 0, f"--check is not clean after --apply:\n{out}"
    tdd_in = sorted(set(_TDD_UNITS) & ids)
    if case == "fixture":
        assert "practice-fixrole-skill" in ids, f"D10: fixture-practice is not compiled: {ids}"
        assert not tdd_in, f"D10: tdd is compiled, not selected: {tdd_in}"
        assert recorded == [{"name": "fixture-practice", "source": "packaged"}], (
            f"D10: the compiled file does not record the active pack and its source: "
            f"{recorded!r}")
        assert iu.lines_with(out, "practice", "fixture-practice", "packaged"), (
            f"D14: --check does not print the active practice with its source:\n{out}")
        # AC-35 (bsd-h1c3-early S8): one line per empty slot, with its reason
        for slot in ("test-run", "test-authoring", "proof", "completion"):
            hit = iu.lines_with(out, "fixture-practice", f"slot {slot}", "a fixture practice")
            assert len(hit) == 1, f"D14: no one empty-slot line for {slot}:\n{out}"
    elif case == "none":
        assert not tdd_in and "practice-fixrole-skill" not in ids, (
            f"M17: `practices: []` still compiles practice units: {tdd_in}")
        assert recorded == [], f"D10: the compiled file records {recorded!r} for []"
        for rel, data in tree(proj).items():
            text = data.decode("utf-8", errors="replace")
            assert FIXTURE_STANCE not in text, f"D10: a stance in {rel} with practices []"
            assert all(not (r or "").strip() for r in iu.stance_regions(text)), (
                f"D10: a stance region with text in {rel} with practices []")
        assert iu.lines_with(out, iu.PRACTICE_NONE), (
            f"D14: --check does not print `{iu.PRACTICE_NONE}`:\n{out}")
    else:
        assert {"fixp-deny", "fixp-gate"} <= ids, f"D10: the local pack is not compiled: {ids}"
        assert not tdd_in, f"D10: tdd is compiled, not selected: {tdd_in}"
        assert recorded == [{"name": iu.FIXP, "source": "local"}], recorded
        assert iu.lines_with(out, "practice", iu.FIXP, "local"), (
            f"D14: --check does not print the local practice as local:\n{out}")
        assert iu.lines_with(out, "fixp-deny", "fixtures"), (
            f"D10: --check does not run the local pack's fixtures:\n{out}")
        deny = proj / iu.LOCAL_PRACTICES / iu.FIXP / "triggers" / "fixp-deny.md"
        deny.write_text(iu.unit_md("fixp-deny", iu.zap_deny(passes=("zapme --quiet",)),
                                   iu.FIXP_DENY_TEXT), encoding="utf-8")
        c = check(root, site)
        out = iu.out_of(c)
        assert c.returncode == 1, f"D10: a failing fixture of the local pack passed:\n{out}"
        assert iu.lines_with(out, "FAILED", "fixp-deny"), (
            f"D10: the failing fixture of fixp-deny is not named:\n{out}")


_STANCE_CASES = ["pair", "no-pair", "no-file", "agent-edited", "claude-md-edited",
                 # bsd-h1c3-early M3, S10 (AC-37), S1 (AC-28)
                 "to-none", "backup-fails", "uncomposed-no-pair", "uncomposed-pair",
                 "uncomposed-no-file"]
_CLAUDE_HEAD = "# Fixture project {#root}\n\nThe project's own words.\n"
_CLAUDE_TAIL = "\n## Later {#later}\n\nMore of the project's own words.\n"


@pytest.mark.parametrize("case", _STANCE_CASES)
def test_stance(case, site, tmp_path):
    """AC-18 (#d11). The active practice's stance is rendered twice, as the same bytes: in
    every rostered agent at its core's marker, and in `CLAUDE.md` between the marker pair.
    `pair`: only the region changes. `no-pair`: the pair is inserted under the first heading,
    after a backup of the old file. `no-file`: a `CLAUDE.md` is written. `agent-edited`,
    `claude-md-edited`: either copy edited by hand fails `--check` (exit 1), naming the file;
    an edit outside the region does not. M18 (the stance in the agents only) fails every
    case."""
    root, proj = iu.sandbox()
    repo(proj, MANIFEST)
    rmx_home = tmp_path / "rmxhome"
    env = {"RMX_HOME": str(rmx_home)}
    claude = proj / "CLAUDE.md"
    if case.startswith("uncomposed-"):
        return _stance_uncomposed(case, root, proj, site, env, rmx_home)
    old = None
    if case in ("no-pair", "backup-fails"):
        old = _CLAUDE_HEAD + _CLAUDE_TAIL
    elif case != "no-file":
        old = (_CLAUDE_HEAD + "\n" + iu.STANCE_BEGIN + "\nan old stance\n" + iu.STANCE_END
               + "\n" + _CLAUDE_TAIL)
    if old is not None:
        claude.write_text(old, encoding="utf-8")
    compose_roles(proj, ["fixture-practice"])
    if case == "backup-fails":
        # AC-37 (S10): with `<RMX_HOME>/backups` a file the backup before the insert fails:
        # --apply exits non-zero and CLAUDE.md is unchanged
        rmx_home.mkdir(parents=True, exist_ok=True)
        (rmx_home / "backups").write_text("not a directory\n")
        r = apply(root, site, **env)
        assert r.returncode != 0, f"AC-37: a failed backup was ignored:\n{iu.out_of(r)}"
        assert claude.read_text(encoding="utf-8") == old, "AC-37: CLAUDE.md changed"
        return
    ok(apply(root, site, **env), "--apply with the fixture practice")
    regions = {}
    for role in STANCE_ROLES:
        rel = f".claude/agents/{role}.md"
        got = iu.stance_regions((proj / rel).read_text(encoding="utf-8"))
        assert len(got) == 1 and got[0] and FIXTURE_STANCE in got[0], (
            f"D11: {rel} does not hold the stance at its marker: {got!r}")
        regions[rel] = got[0]
    assert claude.is_file(), f"D11: no CLAUDE.md written ({case})"
    text = claude.read_text(encoding="utf-8")
    got = iu.stance_regions(text)
    assert len(got) == 1 and got[0] and FIXTURE_STANCE in got[0], (
        f"M18: CLAUDE.md does not hold the stance between its markers: {got!r}\n{text}")
    regions["CLAUDE.md"] = got[0]
    assert len(set(regions.values())) == 1, f"D11: the copies differ: {regions!r}"
    if case == "pair":
        b, e = old.index(iu.STANCE_BEGIN), old.index(iu.STANCE_END) + len(iu.STANCE_END)
        nb, ne = text.index(iu.STANCE_BEGIN), text.index(iu.STANCE_END) + len(iu.STANCE_END)
        assert (text[:nb], text[ne:]) == (old[:b], old[e:]), (
            f"D11: --apply changed CLAUDE.md outside the region:\n{text}")
    if case == "no-pair":
        first = old.splitlines(keepends=True)[0]
        assert text.startswith(first), f"D11: the first heading moved:\n{text}"
        assert text.index(iu.STANCE_BEGIN) < text.index("The project's own words."), (
            f"D11: the pair is not under the first heading:\n{text}")
        assert "More of the project's own words." in text, text
        saved = [p for p in (rmx_home / "backups" / "instructions").rglob("CLAUDE.md")]
        assert saved and saved[0].read_text(encoding="utf-8") == old, (
            f"D11: no backup of the old CLAUDE.md before the pair was inserted: {saved}")
    c = check(root, site, **env)
    assert c.returncode == 0, f"--check is not clean after --apply:\n{iu.out_of(c)}"
    if case == "agent-edited":
        p = proj / ".claude" / "agents" / "fixrole.md"
        p.write_text(p.read_text(encoding="utf-8").replace(FIXTURE_STANCE, "MY-OWN-STANCE"),
                     encoding="utf-8")
        c = check(root, site, **env)
        out = iu.out_of(c)
        assert c.returncode == 1, f"D11: a hand-edited stance in an agent passed:\n{out}"
        assert iu.lines_with(out, ".claude/agents/fixrole.md"), out
    elif case == "to-none":
        # M3: an active practice deselected (`[]`) empties both copies' regions
        compose_roles(proj, [])
        ok(apply(root, site, **env), "--apply with practices []")
        assert all(not r.strip() for r in iu.stance_regions(claude.read_text())), (
            f"M3: CLAUDE.md keeps the stance after `practices: []`:\n{claude.read_text()}")
        for role in STANCE_ROLES:
            text = (proj / ".claude" / "agents" / f"{role}.md").read_text()
            assert FIXTURE_STANCE not in text, f"M3: {role} keeps the stance"
        c = check(root, site, **env)
        assert c.returncode == 0, iu.out_of(c)
    elif case == "claude-md-edited":
        claude.write_text(text.replace("More of the project's own words.", "Mine, edited."),
                          encoding="utf-8")
        c = check(root, site, **env)
        assert c.returncode == 0, (
            f"D11: an edit outside the region failed --check:\n{iu.out_of(c)}")
        claude.write_text(claude.read_text(encoding="utf-8").replace(FIXTURE_STANCE,
                                                                     "MY-OWN-STANCE"),
                          encoding="utf-8")
        c = check(root, site, **env)
        out = iu.out_of(c)
        assert c.returncode == 1, f"D11: a hand-edited stance in CLAUDE.md passed:\n{out}"
        assert iu.lines_with(out, "CLAUDE.md"), out


def _stance_uncomposed(case, root, proj, site, env, rmx_home) -> None:
    """AC-28 (bsd-h1c3-early S1): an uncomposed project's CLAUDE.md is never touched. `--apply`
    and `--apply --force` leave it byte-identical (no pair; a pair holding text; no file stays
    absent), write no `backups/instructions/**/CLAUDE.md`, and `--check` prints no stance line;
    the compiled file records the active packs (every packaged one) with `source: packaged`."""
    claude = proj / "CLAUDE.md"
    old = {"uncomposed-no-pair": _CLAUDE_HEAD + _CLAUDE_TAIL,
           "uncomposed-pair": (_CLAUDE_HEAD + "\n" + iu.STANCE_BEGIN + "\nthe project's own "
                               "words here\n" + iu.STANCE_END + "\n" + _CLAUDE_TAIL),
           "uncomposed-no-file": None}[case]
    if old is not None:
        claude.write_text(old, encoding="utf-8")
    for more in ((), ("--force",)):
        ok(apply(root, site, *more, **env), f"uncomposed --apply {' '.join(more)}")
        if old is None:
            assert not claude.exists(), "AC-28: an uncomposed --apply wrote a CLAUDE.md"
        else:
            assert claude.read_text(encoding="utf-8") == old, (
                f"AC-28: an uncomposed --apply {' '.join(more)} changed CLAUDE.md")
    saved = list((rmx_home / "backups" / "instructions").rglob("CLAUDE.md"))
    assert not saved, f"AC-28: an uncomposed --apply backed up CLAUDE.md: {saved}"
    c = check(root, site, **env)
    out = iu.out_of(c)
    assert not [ln for ln in out.splitlines() if "CLAUDE.md" in ln and "stance" in ln], (
        f"AC-28: an uncomposed --check prints a stance line:\n{out}")
    recorded = compiled_doc(proj).get("practices")
    assert recorded and all(x.get("source") == "packaged" for x in recorded), (
        f"AC-28: the uncomposed compiled file does not record its packs as packaged: "
        f"{recorded!r}")


# ---- task-H1.c3 AC-38 (S11): every c3 line that names a command, followed ------------------
#
# The c3 lines are `practices.PRACTICE_LINES` (the class table, like B2's GIT_HOOK_LINES); each
# class names the project kinds it prints in. A class whose line names `rmx ...` is planted in
# each of those kinds and its command run literally; the line must turn current
# (`stance-current`). In a kind it does not print in, the plant prints no line of the class.

def _practice_line_re(template: str):
    import re as _re
    parts = _re.split(r"\{(\w+)\}", template)
    return _re.compile("^" + "".join(_re.escape(x) if i % 2 == 0 else ".+?"
                                     for i, x in enumerate(parts)) + "$")


def _practice_classes_of(line: str) -> "list[str]":
    from refmatrix import practices
    return [c for c, (t, _k) in practices.PRACTICE_LINES.items()
            if _practice_line_re(t).match(line)]


def _routed_classes() -> "list[str]":
    from refmatrix import practices
    return [c for c, (t, _k) in practices.PRACTICE_LINES.items() if "`rmx " in t]


def _plant_stance(cls: str, proj: Path) -> None:
    claude = proj / "CLAUDE.md"
    if cls == "stance-missing-file":
        if claude.exists():
            claude.unlink()
    elif cls == "stance-no-pair":
        claude.write_text(_CLAUDE_HEAD + _CLAUDE_TAIL, encoding="utf-8")
    elif cls == "stance-differs":
        assert claude.is_file(), "D11: --apply wrote no CLAUDE.md to plant an edit of its region"
        text = claude.read_text(encoding="utf-8")
        assert iu.STANCE_BEGIN in text, f"fixture: no stance pair to edit:\n{text}"
        claude.write_text(text.replace(FIXTURE_STANCE, "MY-OWN-STANCE"), encoding="utf-8")
    else:
        pytest.fail(f"no plant for the practice line class {cls!r}: add one, so its hint is "
                    "followed")


def _practice_cases():
    from refmatrix import practices
    return [pytest.param(kind, cls, id=f"{kind}-{cls}")
            for cls in _routed_classes() for kind in ("uncomposed", "composed")
            if kind in practices.PRACTICE_LINES[cls][1] or kind == "uncomposed"]


@pytest.mark.parametrize("kind,cls", _practice_cases())
def test_every_practice_hint_works(kind, cls, site, tmp_path):
    """AC-38 (bsd-h1c3-early S11; PATTERN hint-route-not-followed #class-fix-per-function).
    Each class of `practices.PRACTICE_LINES` whose line names `rmx ...`, planted in each kind
    the table names: `--check` prints exactly that class, every command it names is run
    literally, and the line turns `stance-current`. In a kind the class does not print in
    (uncomposed: CLAUDE.md is never touched, AC-28) the plant prints no line of the class."""
    from refmatrix import practices
    root, proj = iu.sandbox()
    repo(proj, MANIFEST)
    env = {"RMX_HOME": str(tmp_path / "rmxhome")}
    if kind == "composed":
        compose_roles(proj, ["fixture-practice"])
    else:
        write(proj, {"CLAUDE.md": _CLAUDE_HEAD + "\n" + iu.STANCE_BEGIN + "\n" + FIXTURE_STANCE
                     + "\n" + iu.STANCE_END + "\n" + _CLAUDE_TAIL})
    ok(apply(root, site, **env), f"the first --apply ({kind})")
    _plant_stance(cls, proj)
    c = check(root, site, **env)
    out = iu.out_of(c)
    hits = [ln for ln in out.splitlines() if cls in _practice_classes_of(ln)]
    if kind not in practices.PRACTICE_LINES[cls][1]:
        assert not hits, f"AC-28: the {cls} line prints in an {kind} project:\n{out}"
        return
    assert len(hits) == 1 and _practice_classes_of(hits[0]) == [cls], (
        f"the {cls} plant did not print one {cls} line:\n{out}")
    import re as _re
    for cmd in _re.findall(r"`(rmx [^`]+)`", hits[0]):
        args = cmd.split()[1:]
        r = run(root, site, *args, timeout=180, **env)
        assert r.returncode == 0, f"`{cmd}` failed:\n{iu.out_of(r)}"
        after = iu.out_of(check(root, site, **env))
        now = [ln for ln in after.splitlines() if _practice_classes_of(ln)
               and _practice_classes_of(ln)[0].startswith("stance-")]
        assert now and _practice_classes_of(now[0]) == ["stance-current"], (
            f"AC-38: `{cmd}`, which the {cls} line names, left it:\n{hits[0]}\n---\n{now}")


_PRACTICE_BYPASS = """
def check(project_root, comp):
    lines.append(practice_line("stance-current"))
    lines.append("  out of sync CLAUDE.md: the practice stance region differs; run "
                 "`rmx install-hooks --apply`")
"""


def _practice_bypasses(src: str) -> "list[str]":
    """String literals outside `PRACTICE_LINES` (docstrings aside) that print a c3 line naming
    a command: a literal naming `rmx ...` and the practice stance or a practice line."""
    import ast as _ast
    tree = _ast.parse(src)
    inside: "set[int]" = set()
    for n in _ast.walk(tree):
        if isinstance(n, (_ast.Module, _ast.FunctionDef, _ast.AsyncFunctionDef, _ast.ClassDef)):
            if n.body and isinstance(n.body[0], _ast.Expr) and isinstance(
                    n.body[0].value, _ast.Constant):
                inside.add(id(n.body[0].value))
    for n in _ast.walk(tree):
        if isinstance(n, _ast.Assign) and any(getattr(t, "id", None) == "PRACTICE_LINES"
                                              for t in n.targets):
            inside.update(id(x) for x in _ast.walk(n))
        if isinstance(n, _ast.AnnAssign) and getattr(n.target, "id", None) == "PRACTICE_LINES":
            inside.update(id(x) for x in _ast.walk(n))
    bad = []
    for n in _ast.walk(tree):
        if id(n) in inside or not isinstance(n, _ast.Constant) or not isinstance(n.value, str):
            continue
        v = n.value
        if "`rmx " in v and any(w in v for w in ("practice stance", "practice:", "practice  ")):
            bad.append(f"line {n.lineno}: {v[:80]!r}")
    return bad


@pytest.mark.parametrize("case", ["source", "plant-bypass", "plant-class-without-plant"])
def test_practice_hint_guard(case, tmp_path):
    """AC-38's guard: no c3 line naming `rmx ...` is printed around `PRACTICE_LINES`
    (compose.py, hooks.py, practices.py); the planted must-fail cases (a literal around the
    table; a routed class with no plant) each fail."""
    if case == "source":
        bad = []
        for m in ("compose.py", "hooks.py", "practices.py"):
            bad += [f"{m}:{b}" for b in _practice_bypasses(
                (iu.SRC / "refmatrix" / m).read_text())]
        assert not bad, f"AC-38: a c3 line names a command around PRACTICE_LINES: {bad}"
        return
    if case == "plant-bypass":
        assert _practice_bypasses(_PRACTICE_BYPASS), "the guard missed a line around the table"
        return
    with pytest.raises(pytest.fail.Exception):
        _plant_stance("stance-no-such-class", tmp_path)


# ---- H1.c3 AC-40 (bug-414): every install-path hint, followed ---------------------------------
#
# The install path's lines that name a command are `compose.INSTALL_LINES` (the class table, like
# GIT_HOOK_LINES and PRACTICE_LINES), and the census ratchet
# (`tests/test_hooks_reproducible.py::test_hint_census_ratchet`) fails a hint printed around it.
# Each class is planted in each project kind the table names; `--check` (`--apply` for
# `roster-none`, its own line) prints it for the planted file; every command it names is run
# literally, and the file then prints no routed line. A route that names `--force` must need it
# (the same command without it leaves the line); a route without it leaves the project's other
# local edit as it was; a line that promises a backup or a removal is checked for it. The
# `user-level` classes are followed by `test_every_user_level_hint_works`.

_PKG = ".claude/skills/brief/SKILL.md"           # a packaged skill both kinds install
_OTHER = ".claude/skills/self-audit/SKILL.md"    # the project's other local edit
_OVERLAY_SKILL = ".claude/skills/ch-builder-local/SKILL.md"
_PRACTICE_SKILL = ".claude/skills/practice-fixrole-skill/SKILL.md"
_APPLY_PRINTED = ("roster-none",)
# the user-level classes and the USER_LEVEL_CLASSES entry whose case follows each
_USER_LEVEL_OF = {"user-not-installed": "not installed", "user-out-of-sync": "out of sync",
                  "user-stale": "stale", "user-local-edit": "local edit"}


def _install_line_re(template: str):
    import re as _re
    parts = _re.split(r"\{(\w+)\}", template)
    return _re.compile("^" + "".join(_re.escape(x) if i % 2 == 0 else ".*?"
                                     for i, x in enumerate(parts)) + "$")


def _install_classes_of(line: str) -> "list[str]":
    from refmatrix import compose
    return [c for c, (t, _k) in compose.INSTALL_LINES.items()
            if _install_line_re(t).match(line)]


def _install_hits(out: str, cls: "str | None", rel: "str | None") -> "list[str]":
    """The lines of `out` of class `cls` (any routed class when None) about `rel` (any file when
    None); a diff line is not a class line."""
    hits = []
    for ln in out.splitlines():
        if ln.lstrip().startswith(("---", "+++", "@@")) or ln.startswith("      "):
            continue
        classes = _install_classes_of(ln)
        if (classes and (cls is None or cls in classes)
                and (rel is None or rel in ln)):
            hits.append(ln)
    return hits


def _install_backups(env: dict) -> "list[Path]":
    d = Path(env["RMX_HOME"]) / "backups" / "instructions"
    return sorted(p for p in d.rglob("*") if p.is_file()) if d.is_dir() else []


@pytest.fixture(scope="module")
def no_units_site(tmp_path_factory) -> str:
    """A release that ships no unit (so no tool-event unit): the sidecar's render is none."""
    return iu.overlay_pythonpath(iu.build_overlay_site(
        tmp_path_factory.mktemp("compose-site-nounits"), ships=(), strip_packaged=True))


def _install_project(kind: str, cls: str, site: str, env: dict):
    """(root, project) of `kind`, applied on `site`: the fixture stack detected; a composed one
    rosters fixrole and ch-builder (with an overlay) and the fixture practice, except on
    the release with no unit (`sidecar-stale`), which ships neither fixrole nor the practice."""
    root, proj = iu.sandbox()
    repo(proj, MANIFEST)
    if kind == "composed":
        bare = cls == "sidecar-stale"
        compose_roles(proj, [] if bare else ["fixture-practice"],
                      roles=("ch-builder",) if bare else STANCE_ROLES)
        write(proj, {OVERLAY: OVERLAY_BODY})
    ok(apply(root, site, **env), f"the first --apply ({kind}, {cls})")
    return root, proj


def _plant_install(cls: str, kind: str, proj: Path, site: str, tmp_path: Path):
    """(the planted file's rel or None, its planted bytes or None, the site to check and follow
    on) for one class of `compose.INSTALL_LINES`."""
    def edit(rel: str, line: str) -> "tuple[str, bytes]":
        f = proj / rel
        assert f.is_file(), f"fixture: {rel} is not installed ({kind})"
        f.write_text(f.read_text(encoding="utf-8").rstrip("\n") + f"\n{line}\n",
                     encoding="utf-8")
        return rel, f.read_bytes()
    compiled = str(iu.COMPILED)
    if cls == "generated-missing":
        (proj / compiled).unlink()
        return compiled, None, site
    if cls == "generated-drift":
        return (*edit(compiled, ""), site)
    if cls == "sidecar-stale":
        rel = ".claude/rmx-instructions.prefilter"
        assert not (proj / rel).exists(), "fixture: the release with no unit wrote a sidecar"
        (proj / rel).write_text("a stale pattern\n", encoding="utf-8")
        return rel, None, site
    if cls == "out-of-sync":
        f = proj / _PKG
        text = f.read_text(encoding="utf-8")
        import re as _re
        assert _re.search(r'(?m)^  installed_from: "[^"]+"$', text), f"fixture: no stamp:\n{text}"
        f.write_text(_re.sub(r'(?m)^  installed_from: "[^"]+"$',
                             '  installed_from: "0.0.1+000000000000"', text, count=1),
                     encoding="utf-8")
        return _PKG, None, site
    if cls == "stale":
        newer = iu.build_newer_site(tmp_path / "newer", "minor", rels=("skills/brief/SKILL.md",),
                                    ships=SHIPS)
        return _PKG, None, newer
    if cls == "local-edit":
        return (*edit(_PKG, "MY OWN LINE: a project's edit of a packaged skill."), site)
    if cls == "detected-out-of-sync":
        edit_flags(proj, lambda d: d["stacks"].__setitem__("detected", {}))
        return "stacks.detected", None, site
    if cls == "file-missing":
        (proj / ".claude" / "agents" / "fixrole.md").unlink()
        return ".claude/agents/fixrole.md", None, site
    if cls == "overlay-out-of-sync":
        (proj / OVERLAY).write_text(OVERLAY_BODY + "OVERLAY-EDIT-40: one more fact.\n",
                                    encoding="utf-8")
        return _OVERLAY_SKILL, None, site
    if cls == "overlay-local-edit":
        (proj / _OVERLAY_SKILL).write_text("my own notes, not the overlay's render\n",
                                           encoding="utf-8")
        return _OVERLAY_SKILL, (proj / _OVERLAY_SKILL).read_bytes(), site
    if cls in ("orphan-stale", "orphan-edited"):
        assert (proj / _PRACTICE_SKILL).is_file(), "fixture: the practice skill is not installed"
        edit_flags(proj, lambda d: d.__setitem__("practices", []))
        if cls == "orphan-edited":
            return (*edit(_PRACTICE_SKILL, "MY OWN LINE in an orphan."), site)
        return _PRACTICE_SKILL, None, site
    if cls in ("roster-none", "roster-none-check"):
        return None, None, site
    if cls == "packaged-missing":
        (proj / _PKG).unlink()
        return _PKG, None, site
    if cls == "core-drift":
        rel = ".claude/agents/ch-bsd.md"
        core = (site_templates(site) / "agents" / "ch-bsd.md").read_text(encoding="utf-8")
        write(proj, {rel: core + "\nMY OWN LINE in a core.\n"})
        return rel, (proj / rel).read_bytes(), site
    if cls == "no-flags":
        (proj / FLAGS).unlink()
        # the settings leg's line, not the artifact leg's roster line, which names it too
        return f"{FLAGS} —", None, site
    pytest.fail(f"no plant for the install line class {cls!r}: add one, so its hint is "
                "followed")


def _observe(cls: str, root: Path, site: str, env: dict) -> str:
    if cls in _APPLY_PRINTED:
        return ok(apply(root, site, **env), "--apply (the observation)")
    return iu.out_of(check(root, site, **env))


def _follow_install(cls: str, root: Path, proj: Path, site: str, env: dict,
                    rel: "str | None", planted: "bytes | None", line: str) -> None:
    """Run every command `line` names, literally; then `rel` prints no routed line."""
    import re as _re
    hints = [h.split()[1:] for h in _re.findall(r"`(rmx [^`]+)`", line)]
    assert hints, f"{cls}: the line names no command: {line}"
    for args in hints:
        shown = "rmx " + " ".join(args)
        other = proj / _OTHER
        if other.is_file():
            other.write_text(other.read_text(encoding="utf-8").rstrip("\n")
                             + "\nThe project's own line.\n", encoding="utf-8")
        edited = other.read_bytes() if other.is_file() else None
        if "--force" in args:
            plain = [a for a in args if a != "--force"]
            ok(run(root, site, *plain, timeout=180, **env), f"`rmx {' '.join(plain)}`")
            still = _install_hits(_observe(cls, root, site, env), cls, rel)
            assert still, (f"the {cls} line names `{shown}`, but `rmx {' '.join(plain)}` "
                           f"already fixes it, and --force also replaces every other local "
                           f"edit of the project:\n{line}")
        before = _install_backups(env)
        ok(run(root, site, *args, timeout=180, **env), f"`{shown}`")
        after = _observe(cls, root, site, env)
        left = _install_hits(after, cls if rel is None else None, rel)
        assert not left, (f"AC-40: `{shown}`, which the {cls} line names, left it:\n{line}\n"
                          f"---\n{left}")
        if "removes it" in line:
            assert not (proj / rel).exists(), f"`{shown}` did not remove {rel}"
        if "backs it up" in line and planted is not None:
            saved = [p for p in _install_backups(env) if p not in before
                     and p.read_bytes() == planted]
            assert saved, f"`{shown}` promised a backup of {rel}; none holds its bytes"
        if "--force" not in args and edited is not None:
            assert other.read_bytes() == edited, (
                f"`{shown}` replaced the project's other local edit {_OTHER}")


def _install_cases():
    from refmatrix import compose
    return [pytest.param(kind, cls, id=f"{kind}-{cls}")
            for cls, (_t, kinds) in compose.INSTALL_LINES.items()
            for kind in kinds if kind != "user-level"]


def _home(site: str, base: Path):
    """(home, env, run) of a home directory that is no project: `rmx` runs there with HOME and
    RMX_HOME its own (as `_init_at_home`)."""
    from tests import task21_1_support as h
    home = base / "h1c3home"
    home.mkdir()
    env = h.clean_env(HOME=str(home), RMX_HOME=str(home / ".refmatrix"), REFMATRIX_ROOT=None,
                      PYTHONPATH=site)

    def run_home(*args):
        return subprocess.run([h.rmx_bin(), *args], env=env, cwd=str(home),
                              capture_output=True, text=True, timeout=180)
    return home, run_home


def _user_hooks(home: Path) -> "list[str]":
    """The rmx hook commands in the user-level `~/.claude/settings.json`."""
    p = home / ".claude" / "settings.json"
    if not p.is_file():
        return []
    hooks = json.loads(p.read_text(encoding="utf-8")).get("hooks") or {}
    return [hk.get("command", "") for entries in hooks.values() for e in entries
            for hk in e.get("hooks", []) if "rmx " in hk.get("command", "")]


def _home_hint_works(cls: str, site: str, tmp_path: Path) -> None:
    """A `home` class: `rmx init` in a home directory that is no project is refused with the
    line, and the route it names, run there literally, does what the line says: it installs
    the user-level hooks (H1.c3 AC-40, after 29.5)."""
    import re as _re
    assert cls == "init-at-home", f"no plant for the home class {cls!r}: add one"
    home, run_home = _home(site, tmp_path)
    r = run_home("init")
    out = (r.stdout or "") + (r.stderr or "")
    assert r.returncode == 1, f"`rmx init` at home exited {r.returncode}:\n{out}"
    hits = [ln.removeprefix("Error: ") for ln in out.splitlines()
            if cls in _install_classes_of(ln.removeprefix("Error: "))]
    assert len(hits) == 1, f"`rmx init` at home printed no {cls} line:\n{out}"
    hints = [x.split()[1:] for x in _re.findall(r"`(rmx [^`]+)`", hits[0])]
    assert hints, f"{cls}: the line names no command: {hits[0]}"
    for args in hints:
        r = run_home(*args)
        ran = (r.stdout or "") + (r.stderr or "")
        assert r.returncode == 0, f"`rmx {' '.join(args)}` failed:\n{ran}"
        # the line's claim, checked as it is worded (user scope never merges into the
        # user's settings by itself: `hooks._install_claude_hooks` prints the block)
        if "installs the user-level hooks" in hits[0]:
            assert _user_hooks(home), (
                f"AC-40: `rmx {' '.join(args)}`, which the {cls} line names, installed no "
                f"user-level hook:\n{hits[0]}\n---\n{ran}")
        elif "prints the user-level hook block" in hits[0]:
            assert "merge into ~/.claude/settings.json" in ran and "rmx " in ran, (
                f"AC-40: `rmx {' '.join(args)}`, which the {cls} line names, printed no "
                f"user-level hook block:\n{hits[0]}\n---\n{ran}")
        else:
            pytest.fail(f"the {cls} line makes no claim this test checks: {hits[0]}")


@pytest.mark.parametrize("kind,cls", _install_cases())
def test_every_install_hint_works(kind, cls, site, no_units_site, tmp_path):
    """AC-40 (bug-414; PATTERN hint-route-not-followed #class-fix-per-function). Each class of
    `compose.INSTALL_LINES`, planted in each project kind the table names: the plant prints
    one line of the class about the planted file, and every command it names, run literally,
    leaves the file with no routed line (`_follow_install`)."""
    if kind == "home":
        _home_hint_works(cls, site, tmp_path)
        return
    env = {"RMX_HOME": str(tmp_path / "rmxhome")}
    first = no_units_site if cls == "sidecar-stale" else site
    root, proj = _install_project(kind, cls, first, env)
    rel, planted, follow = _plant_install(cls, kind, proj, first, tmp_path)
    out = _observe(cls, root, follow, env)
    hits = _install_hits(out, cls, rel)
    assert len(hits) == 1, (f"the {cls} plant did not print one {cls} line about {rel} "
                            f"({kind}):\n{out}")
    assert cls in _install_classes_of(hits[0]), hits[0]
    _follow_install(cls, root, proj, follow, env, rel, planted, hits[0])


@pytest.mark.parametrize("case", ["user-level-delegated", "plant-class-without-plant",
                                  "plant-unfollowed-route"])
def test_install_hint_guard(case, site, tmp_path):
    """AC-40's guard (the source side is the census ratchet). `user-level-delegated`: every
    `user-level` class is one `test_every_user_level_hint_works` follows (USER_LEVEL_CLASSES),
    and no other class is skipped. Planted must-fail cases: a class with no plant fails; a line
    whose route does not fix its file (a hand-written overlay skill, plain `--apply` named)
    fails `_follow_install`."""
    from refmatrix import compose
    if case == "user-level-delegated":
        user = {c for c, (_t, k) in compose.INSTALL_LINES.items() if "user-level" in k}
        assert user == set(_USER_LEVEL_OF), (user, set(_USER_LEVEL_OF))
        assert {_USER_LEVEL_OF[c] for c in user} <= set(compose.USER_LEVEL_CLASSES)
        assert all(k == ("user-level",) or "user-level" not in k
                   for _t, k in compose.INSTALL_LINES.values())
        return
    if case == "plant-class-without-plant":
        with pytest.raises(pytest.fail.Exception):
            _plant_install("no-such-class", "composed", tmp_path, site, tmp_path)
        return
    env = {"RMX_HOME": str(tmp_path / "rmxhome")}
    root, proj = _install_project("composed", "overlay-local-edit", site, env)
    rel, planted, follow = _plant_install("overlay-local-edit", "composed", proj, site, tmp_path)
    fake = (f"  out of sync {rel}: not the render of {OVERLAY} (edit the overlay, then run "
            "`rmx install-hooks --apply`)")
    with pytest.raises(AssertionError):
        _follow_install("overlay-out-of-sync", root, proj, follow, env, rel, planted, fake)

